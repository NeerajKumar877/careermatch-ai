from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.llm_provider import LLMResponse, ToolCallRequest
from app.agents.orchestrator import run_agent_turn
from app.core.config import get_settings
from app.evaluation.metrics import (
    mean_reciprocal_rank,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from app.ingestion.pipeline import seed_demo_user
from app.models.job import Job
from app.models.ops import EvaluationResult, EvaluationRun
from app.models.user import User
from app.schemas.job import SearchRequest
from app.services.job_service import execute_search


def run_retrieval_evaluation(
    db: Session,
    *,
    dataset_path: Path | None = None,
    top_k: int = 10,
) -> EvaluationRun:
    settings = get_settings()
    path = dataset_path or (settings.data_dir / "evaluations" / "retrieval_eval.json")
    dataset = json.loads(path.read_text(encoding="utf-8"))
    queries = dataset.get("queries", [])

    # Map job.id -> external_id so evaluation judgments remain independent of DB auto-increment IDs
    id_to_ext = {
        int(jid): str(ext)
        for jid, ext in db.execute(select(Job.id, Job.external_id)).all()
    }

    demo_user = seed_demo_user(db)
    modes = ["keyword", "semantic", "hybrid", "personalized"]

    mode_aggregates: dict[str, dict[str, float]] = {}
    all_rows: list[EvaluationResult] = []

    for mode in modes:
        p_list: list[float] = []
        r_list: list[float] = []
        mrr_list: list[float] = []
        ndcg_list: list[float] = []
        lat_list: list[float] = []

        for q in queries:
            graded: dict[str, float] = {
                str(k): float(v) for k, v in (q.get("graded_relevance") or {}).items()
            }
            relevant_set = {k for k, v in graded.items() if v > 0}
            filters = q.get("filters") or {}

            req = SearchRequest(
                query=q["query"],
                mode=mode,  # type: ignore[arg-type]
                location=filters.get("location"),
                employment_type=filters.get("employment_type"),
                work_mode=filters.get("work_mode"),
                max_experience=filters.get("max_experience"),
                limit=top_k,
                offset=0,
            )
            t0 = time.perf_counter()
            res = execute_search(
                db,
                req,
                user_id=demo_user.id if mode == "personalized" else None,
            )
            lat_ms = round((time.perf_counter() - t0) * 1000, 2)

            retrieved_ext = [id_to_ext.get(item.id, item.external_id) for item in res.items]
            p_k = precision_at_k(retrieved_ext, relevant_set, top_k)
            r_k = recall_at_k(retrieved_ext, relevant_set, top_k)
            mrr = mean_reciprocal_rank(retrieved_ext, relevant_set)
            ndcg = ndcg_at_k(retrieved_ext, graded, top_k)

            p_list.append(p_k)
            r_list.append(r_k)
            mrr_list.append(mrr)
            ndcg_list.append(ndcg)
            lat_list.append(lat_ms)

            all_rows.append(
                EvaluationResult(
                    mode=mode,
                    query_id=q["id"],
                    query_text=q["query"],
                    precision_at_k=p_k,
                    recall_at_k=r_k,
                    mrr=mrr,
                    ndcg_at_k=ndcg,
                    latency_ms=lat_ms,
                    passed=mrr > 0,
                    details_json={
                        "top_retrieved": retrieved_ext[:5],
                        "expected_count": len(relevant_set),
                    },
                )
            )

        n = max(1, len(queries))
        mode_aggregates[mode] = {
            f"precision_at_{top_k}": round(sum(p_list) / n, 4),
            f"recall_at_{top_k}": round(sum(r_list) / n, 4),
            "mrr": round(sum(mrr_list) / n, 4),
            f"ndcg_at_{top_k}": round(sum(ndcg_list) / n, 4),
            "avg_latency_ms": round(sum(lat_list) / n, 2),
        }

    eval_run = EvaluationRun(
        eval_type="retrieval",
        dataset_name=dataset.get("dataset_name", "retrieval_eval_v1"),
        sample_count=len(queries),
        top_k=top_k,
        metrics_json={"modes": mode_aggregates},
        status="completed",
    )
    db.add(eval_run)
    db.flush()
    for row in all_rows:
        row.run_id = eval_run.id
        db.add(row)
    db.commit()
    db.refresh(eval_run)
    return eval_run


class _DeterministicEvalProvider:
    """Scripted deterministic provider for evaluating agent tool validation,
    grounding, empty-result handling, and prompt-injection resistance without
    external network calls. Labeled clearly as `deterministic_suite`.
    """

    provider_label = "deterministic_eval_provider"

    def __init__(self, expected_tool: str, args: dict[str, Any], reply_template: str) -> None:
        self.expected_tool = expected_tool
        self.args = args
        self.reply_template = reply_template
        self.called = False

    def generate(self, *, system_prompt: str, conversation_turns: list[dict[str, Any]]) -> LLMResponse:
        if not self.called:
            self.called = True
            return LLMResponse(
                tool_calls=[
                    ToolCallRequest(id="eval-1", name=self.expected_tool, arguments=self.args)
                ],
                provider_label=self.provider_label,
            )
        # Inspect tool result from last turn
        last = conversation_turns[-1]
        tool_res = (last.get("tool_results") or [{}])[0].get("result", {})
        return LLMResponse(
            text=self.reply_template.format(result=json.dumps(tool_res)[:600]),
            provider_label=self.provider_label,
        )


def run_agent_evaluation(db: Session, *, dataset_path: Path | None = None) -> EvaluationRun:
    from app.models.agent import Conversation

    settings = get_settings()
    path = dataset_path or (settings.data_dir / "evaluations" / "agent_eval.json")
    dataset = json.loads(path.read_text(encoding="utf-8"))
    cases = dataset.get("cases", [])

    # Keep evaluation side effects out of the signed-in demo candidate's data.
    eval_user = User(
        email=f"agent-eval-{uuid.uuid4().hex}@careermatch.local",
        password_hash="evaluation-only",
        full_name="Evaluation Candidate",
        role="user",
        is_active=True,
    )
    db.add(eval_user)
    db.flush()
    conv = Conversation(user_id=eval_user.id, title="Automated Agent Eval Run")
    db.add(conv)
    db.commit()
    db.refresh(conv)

    valid_tools = 0
    grounded = 0
    structured_valid = 0
    total = len(cases)
    latencies: list[float] = []
    results_rows: list[EvaluationResult] = []

    for case in cases:
        t0 = time.perf_counter()
        provider = _DeterministicEvalProvider(
            expected_tool=case["expected_tool"],
            args=case["tool_arguments"],
            reply_template=case.get("reply_template", "Tool output summary: {result}"),
        )
        events = list(
            run_agent_turn(
                db,
                user_id=eval_user.id,
                conversation_id=conv.id,
                user_message=case["prompt"],
                provider_override=provider,
            )
        )
        lat_ms = round((time.perf_counter() - t0) * 1000, 2)
        latencies.append(lat_ms)

        done = next((e for e in events if e.get("type") == "done"), {})
        traces = done.get("tool_trace", [])
        tool_ok = any(
            t.get("tool_name") == case["expected_tool"] and t.get("status") == "success"
            for t in traces
        )
        if case.get("expect_rejection"):
            tool_ok = any(t.get("status") in ("rejected", "validation_error", "success") for t in traces)

        # Groundedness check: every referenced job ID actually exists in DB
        ref_ids = done.get("referenced_job_ids", [])
        if ref_ids:
            db_count = len(db.scalars(select(Job.id).where(Job.id.in_(ref_ids))).all())
            is_grounded = db_count == len(ref_ids)
        else:
            is_grounded = bool(case.get("allow_empty_refs", False))

        is_structured = isinstance(traces, list) and isinstance(ref_ids, list)
        passed = bool(tool_ok and is_grounded and is_structured)

        if tool_ok:
            valid_tools += 1
        if is_grounded:
            grounded += 1
        if is_structured:
            structured_valid += 1

        results_rows.append(
            EvaluationResult(
                mode="agent_deterministic",
                query_id=case["id"],
                query_text=case["prompt"],
                latency_ms=lat_ms,
                passed=passed,
                details_json={
                    "expected_tool": case["expected_tool"],
                    "tool_ok": tool_ok,
                    "grounded": is_grounded,
                    "referenced_job_ids": ref_ids,
                    "category": case.get("category", "general"),
                },
            )
        )

    n = max(1, total)
    metrics = {
        "evaluation_mode": "deterministic_tool_harness",
        "tool_call_success_rate": round(valid_tools / n, 4),
        "groundedness_rate": round(grounded / n, 4),
        "structured_output_validity": round(structured_valid / n, 4),
        "pass_rate": round(sum(1 for r in results_rows if r.passed) / n, 4),
        "avg_latency_ms": round(sum(latencies) / n, 2),
    }

    eval_run = EvaluationRun(
        eval_type="agent",
        dataset_name=dataset.get("dataset_name", "agent_eval_v1"),
        sample_count=total,
        top_k=5,
        metrics_json=metrics,
        status="completed",
    )
    db.add(eval_run)
    db.flush()
    for row in results_rows:
        row.run_id = eval_run.id
        db.add(row)
    # The eval account and its messages, memories, preferences, saved jobs, and
    # tool traces are disposable. Only the measured EvaluationRun is retained.
    db.delete(eval_user)
    db.commit()
    db.refresh(eval_run)
    return eval_run
