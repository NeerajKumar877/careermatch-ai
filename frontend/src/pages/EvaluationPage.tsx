import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Play } from "lucide-react";
import { api } from "../services/api";
import type { EvaluationRun } from "../types/api";

export function EvaluationPage() {
  const qc = useQueryClient();
  const evalsQuery = useQuery({ queryKey: ["evaluations"], queryFn: api.listEvaluations });

  const runMutation = useMutation({
    mutationFn: (evalType: "retrieval" | "agent" | "all") => api.runEvaluation(evalType, 10),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["evaluations"] }),
  });

  const runs = evalsQuery.data ?? [];
  const latestRetrieval: EvaluationRun | undefined = runs.find((r) => r.eval_type === "retrieval");
  const latestAgent: EvaluationRun | undefined = runs.find((r) => r.eval_type === "agent");

  const modeMetrics = (latestRetrieval?.metrics_json?.modes ?? {}) as Record<
    string,
    Record<string, number>
  >;
  const agentMetrics = (latestAgent?.metrics_json ?? {}) as Record<string, unknown>;

  const fmt = (val: unknown) => (typeof val === "number" ? val.toFixed(4) : "Not evaluated");

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 lg:p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-lg font-semibold text-[#202124]">Evaluation Dashboard</h1>
          <p className="text-xs text-[#687078]">
            Measured retrieval quality (Precision@K, Recall@K, MRR, NDCG@K) and deterministic agent checks persisted in PostgreSQL.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={runMutation.isPending}
            onClick={() => runMutation.mutate("all")}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#285C48] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#204A3B] disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {runMutation.isPending ? "Evaluating..." : "Run Evaluation Suite"}
          </button>
        </div>
      </div>

      {/* Retrieval Benchmark Table */}
      <section className="rounded-lg border border-[#E3E6E8] bg-white p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-[#285C48]" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[#202124]">Retrieval Benchmark</h2>
          </div>
          {latestRetrieval ? (
            <span className="font-mono text-xs text-[#687078]">
              {latestRetrieval.dataset_name} · {latestRetrieval.sample_count} queries ·{" "}
              {new Date(latestRetrieval.created_at).toLocaleString()}
            </span>
          ) : (
            <span className="text-xs text-[#687078]">Not evaluated</span>
          )}
        </div>

        <div tabIndex={0} role="region" aria-labelledby="retrieval-eval-caption" className="table-scroll-region">
          <table className="w-full border-collapse text-left text-xs">
            <caption id="retrieval-eval-caption" className="visually-hidden">
              Retrieval evaluation metrics across keyword, semantic, hybrid, and personalized modes
            </caption>
            <thead className="border-b border-[#E3E6E8] bg-[#F5F6F7] text-[#687078]">
              <tr>
                <th scope="col" className="px-3 py-2 font-semibold">Mode</th>
                <th scope="col" className="px-3 py-2 font-semibold">Precision@10</th>
                <th scope="col" className="px-3 py-2 font-semibold">Recall@10</th>
                <th scope="col" className="px-3 py-2 font-semibold">MRR</th>
                <th scope="col" className="px-3 py-2 font-semibold">NDCG@10</th>
                <th scope="col" className="px-3 py-2 font-semibold">Avg Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E3E6E8]">
              {["keyword", "semantic", "hybrid", "personalized"].map((mode) => {
                const m = modeMetrics[mode];
                return (
                  <tr key={mode}>
                    <th scope="row" className="px-3 py-2.5 font-medium capitalize text-[#202124]">
                      {mode}
                    </th>
                    <td className="px-3 py-2.5 font-mono">{fmt(m?.precision_at_10)}</td>
                    <td className="px-3 py-2.5 font-mono">{fmt(m?.recall_at_10)}</td>
                    <td className="px-3 py-2.5 font-mono">{fmt(m?.mrr)}</td>
                    <td className="px-3 py-2.5 font-mono">{fmt(m?.ndcg_at_10)}</td>
                    <td className="px-3 py-2.5 font-mono">
                      {typeof m?.avg_latency_ms === "number"
                        ? `${m.avg_latency_ms.toFixed(1)} ms`
                        : "Not evaluated"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Agent Evaluation Summary */}
      <section className="rounded-lg border border-[#E3E6E8] bg-white p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-[#202124]">
            Agent Tool-Calling & Grounding Suite
          </h2>
          {latestAgent ? (
            <span className="font-mono text-xs text-[#687078]">
              {latestAgent.dataset_name} · {latestAgent.sample_count} cases ·{" "}
              {String(agentMetrics.evaluation_mode ?? "deterministic_tool_harness")}
            </span>
          ) : (
            <span className="text-xs text-[#687078]">Not evaluated</span>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded border border-[#E3E6E8] bg-[#F8F9FA] p-3">
            <div className="text-[11px] text-[#687078]">Tool-Call Success</div>
            <div className="mt-1 font-mono text-base font-semibold text-[#202124]">
              {typeof agentMetrics.tool_call_success_rate === "number"
                ? `${(agentMetrics.tool_call_success_rate * 100).toFixed(1)}%`
                : "Not evaluated"}
            </div>
          </div>
          <div className="rounded border border-[#E3E6E8] bg-[#F8F9FA] p-3">
            <div className="text-[11px] text-[#687078]">Groundedness</div>
            <div className="mt-1 font-mono text-base font-semibold text-[#202124]">
              {typeof agentMetrics.groundedness_rate === "number"
                ? `${(agentMetrics.groundedness_rate * 100).toFixed(1)}%`
                : "Not evaluated"}
            </div>
          </div>
          <div className="rounded border border-[#E3E6E8] bg-[#F8F9FA] p-3">
            <div className="text-[11px] text-[#687078]">Structured Output</div>
            <div className="mt-1 font-mono text-base font-semibold text-[#202124]">
              {typeof agentMetrics.structured_output_validity === "number"
                ? `${(agentMetrics.structured_output_validity * 100).toFixed(1)}%`
                : "Not evaluated"}
            </div>
          </div>
          <div className="rounded border border-[#E3E6E8] bg-[#F8F9FA] p-3">
            <div className="text-[11px] text-[#687078]">Avg Case Latency</div>
            <div className="mt-1 font-mono text-base font-semibold text-[#202124]">
              {typeof agentMetrics.avg_latency_ms === "number"
                ? `${agentMetrics.avg_latency_ms.toFixed(1)} ms`
                : "Not evaluated"}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
