import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { api } from "../services/api";
import type { SearchResponse } from "../types/api";

export function SearchPlaygroundPage() {
  const [query, setQuery] = useState("Python SQL backend internship for ECE fresher");
  const [mode, setMode] = useState<"keyword" | "semantic" | "hybrid" | "personalized">("hybrid");
  const [useCrossEncoder, setUseCrossEncoder] = useState(false);

  const searchMutation = useMutation({
    mutationFn: () =>
      api.search({
        query,
        mode,
        use_cross_encoder: useCrossEncoder,
        limit: 15,
        offset: 0,
      }),
  });

  const data: SearchResponse | undefined = searchMutation.data;

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-4 lg:p-6">
      <div>
        <h1 className="text-lg font-semibold text-[#202124]">Retrieval & Ranking Playground</h1>
        <p className="text-xs text-[#687078]">
          Inspect real BM25 scores, 384-d cosine similarity, RRF fusion scores, personalized score breakdowns, and pipeline stage latency.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          searchMutation.mutate();
        }}
        className="space-y-3 rounded-lg border border-[#E3E6E8] bg-white p-4"
      >
        <div className="flex flex-col gap-2 sm:flex-row">
          <div className="flex-1">
            <label htmlFor="pg-query" className="mb-1 block text-xs font-medium text-[#202124]">
              Query
            </label>
            <input
              id="pg-query"
              type="text"
              required
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="pg-mode" className="mb-1 block text-xs font-medium text-[#202124]">
              Pipeline Mode
            </label>
            <select
              id="pg-mode"
              value={mode}
              onChange={(e) => setMode(e.target.value as typeof mode)}
              className="w-full rounded-md border border-[#E3E6E8] bg-white px-3 py-2 text-sm"
            >
              <option value="keyword">Keyword (BM25Okapi)</option>
              <option value="semantic">Semantic (384-d Vector)</option>
              <option value="hybrid">Hybrid (RRF k=60)</option>
              <option value="personalized">Hybrid + Personalized Reranking</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="flex items-center gap-2 text-xs text-[#687078]">
            <input
              type="checkbox"
              checked={useCrossEncoder}
              onChange={(e) => setUseCrossEncoder(e.target.checked)}
              className="accent-[#285C48]"
            />
            Enable Cross-Encoder reranking over top 25 candidates (downloads model on first run)
          </label>
          <button
            type="submit"
            disabled={searchMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#285C48] px-4 py-2 text-xs font-medium text-white hover:bg-[#204A3B] disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {searchMutation.isPending ? "Running..." : "Execute Pipeline"}
          </button>
        </div>
      </form>

      {data && (
        <>
          <div className="rounded-lg border border-[#E3E6E8] bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-[#202124]">Pipeline Execution</h2>
              <span className="font-mono text-xs text-[#285C48]">
                Total Latency: {data.latency_ms.toFixed(2)} ms · {data.total} matches
              </span>
            </div>
            <p className="mt-1 text-xs text-[#687078]">{data.retrieval_explanation}</p>

            <details open className="mt-3 rounded border border-[#E3E6E8] bg-[#F8F9FA] p-3">
              <summary className="cursor-pointer text-xs font-semibold text-[#202124]">
                Stage Telemetry ({data.pipeline_stages.length} stages)
              </summary>
              <div className="mt-2 space-y-1.5 text-xs">
                {data.pipeline_stages.map((st, idx) => (
                  <div key={idx} className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E3E6E8] pt-1.5">
                    <div>
                      <code className="font-mono font-semibold text-[#285C48]">{st.stage}</code>
                      <span className="ml-2 text-[#687078]">{st.notes}</span>
                    </div>
                    <span className="font-mono text-[11px] text-[#202124]">
                      {st.candidate_count} docs · {st.latency_ms.toFixed(2)} ms
                    </span>
                  </div>
                ))}
              </div>
            </details>
          </div>

          <div
            tabIndex={0}
            role="region"
            aria-labelledby="playground-table-caption"
            className="table-scroll-region rounded-lg border border-[#E3E6E8] bg-white"
          >
            <table className="w-full border-collapse text-left text-xs">
              <caption id="playground-table-caption" className="visually-hidden">
                Retrieval and personalized ranking scores for query {data.query}
              </caption>
              <thead className="sticky top-0 border-b border-[#E3E6E8] bg-[#F5F6F7] text-[#687078]">
                <tr>
                  <th scope="col" className="px-3 py-2.5 font-semibold">Rank</th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">Job ID / Title</th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">BM25</th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">Cosine Sim</th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">RRF Score</th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">Skill Cov</th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">Final Match</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E3E6E8]">
                {data.items.map((item, idx) => {
                  const bd = item.score_breakdown;
                  return (
                    <tr key={item.id} className="hover:bg-[#F8F9FA]">
                      <td className="px-3 py-2 font-mono text-[#687078]">#{idx + 1}</td>
                      <th scope="row" className="px-3 py-2 font-medium text-[#202124]">
                        <span className="mr-1.5 font-mono text-[11px] text-[#687078]">
                          [{item.id}]
                        </span>
                        {item.title}
                        <div className="text-[11px] font-normal text-[#687078]">
                          {item.company.name} · {item.location} ({item.work_mode})
                        </div>
                      </th>
                      <td className="px-3 py-2 font-mono">
                        {bd?.bm25_score != null ? bd.bm25_score.toFixed(3) : "—"}
                      </td>
                      <td className="px-3 py-2 font-mono">
                        {bd?.semantic_similarity != null ? bd.semantic_similarity.toFixed(4) : "—"}
                      </td>
                      <td className="px-3 py-2 font-mono">
                        {bd?.rrf_score != null ? bd.rrf_score.toFixed(5) : "—"}
                      </td>
                      <td className="px-3 py-2 font-mono">
                        {bd ? `${(bd.skill_coverage * 100).toFixed(0)}%` : "—"}
                      </td>
                      <td className="px-3 py-2 font-mono font-semibold text-[#285C48]">
                        {bd ? `${bd.final_score.toFixed(1)}` : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
