import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { api } from "../services/api";

export function SystemStatusPage() {
  const qc = useQueryClient();
  const statusQuery = useQuery({ queryKey: ["system-status"], queryFn: api.getSystemStatus });

  const ingestMutation = useMutation({
    mutationFn: () => api.runIngestion({ source: "demo_seed" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["system-status"] });
      qc.invalidateQueries({ queryKey: ["discover-jobs"] });
    },
  });

  const st = statusQuery.data;

  return (
    <div className="mx-auto max-w-4xl space-y-5 p-4 lg:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-[#202124]">System Status</h1>
          <p className="text-xs text-[#687078]">
            Live infrastructure health without exposing credentials or connection URLs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => ingestMutation.mutate()}
          disabled={ingestMutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E3E6E8] bg-white px-3 py-1.5 text-xs font-medium text-[#202124] hover:bg-[#F5F6F7]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          {ingestMutation.isPending ? "Running Ingestion..." : "Re-run Seed Ingestion"}
        </button>
      </div>

      {statusQuery.isLoading ? (
        <p className="text-sm text-[#687078]">Checking backend services...</p>
      ) : st ? (
        <div className="divide-y divide-[#E3E6E8] rounded-lg border border-[#E3E6E8] bg-white text-xs">
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">FastAPI Backend</span>
            <span className="font-mono text-[#285C48]">{st.api_status}</span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">PostgreSQL Database</span>
            <span className={`font-mono ${st.postgres_connected ? "text-[#285C48]" : "text-red-700"}`}>
              {st.postgres_connected ? "connected" : "unavailable"}
            </span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">Vector Search Backend</span>
            <span className="font-mono text-[#202124]">{st.vector_backend}</span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">Redis Optional Cache / Queue</span>
            <span className="font-mono text-[#687078]">
              {!st.redis_enabled
                ? "disabled (not required for MVP)"
                : st.redis_connected
                ? "connected"
                : "unreachable"}
            </span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">Embedding Model</span>
            <span className="font-mono text-[#202124]">
              {st.embedding_model} ({st.embedding_dimension}-d) ·{" "}
              {st.embedding_model_loaded ? "loaded in memory" : "lazy (loads on query)"}
            </span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">LLM Provider Configuration</span>
            <span className="font-mono text-[#202124]">
              {st.llm_provider} ·{" "}
              {st.llm_configured ? `configured (${st.llm_model})` : "API key not configured"}
            </span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">Active Jobs & BM25 Corpus</span>
            <span className="font-mono text-[#202124]">
              {st.active_job_count} active / {st.total_job_count} total · BM25 docs: {st.bm25_corpus_size}
            </span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">Last Ingestion Run</span>
            <span className="font-mono text-[#687078]">
              {st.last_ingestion
                ? `${st.last_ingestion.source} (${st.last_ingestion.status}) · ${new Date(
                    st.last_ingestion.started_at
                  ).toLocaleString()}`
                : "None"}
            </span>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <span className="font-medium text-[#202124]">Last Evaluation Run</span>
            <span className="font-mono text-[#687078]">
              {st.last_evaluation
                ? `${st.last_evaluation.eval_type} (${st.last_evaluation.sample_count} samples) · ${new Date(
                    st.last_evaluation.created_at
                  ).toLocaleString()}`
                : "Not evaluated"}
            </span>
          </div>
        </div>
      ) : null}
    </div>
  );
}
