from __future__ import annotations

import argparse
import json

from app.core.database import SessionLocal
from app.evaluation.runner import run_agent_evaluation, run_retrieval_evaluation


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerMatch AI Evaluation CLI")
    parser.add_argument(
        "--type",
        choices=["retrieval", "agent", "all"],
        default="retrieval",
        help="Which evaluation suite to execute",
    )
    parser.add_argument("--top-k", type=int, default=10, help="Cutoff K for retrieval metrics")
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.type in ("retrieval", "all"):
            ret_run = run_retrieval_evaluation(db, top_k=args.top_k)
            print("Retrieval Evaluation:", json.dumps(ret_run.metrics_json, indent=2))
        if args.type in ("agent", "all"):
            ag_run = run_agent_evaluation(db)
            print("Agent Evaluation:", json.dumps(ag_run.metrics_json, indent=2))


if __name__ == "__main__":
    main()
