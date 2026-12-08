import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, ChevronLeft, ChevronRight, Search, SlidersHorizontal } from "lucide-react";
import { api } from "../services/api";
import { JobDetailPanel } from "../components/JobDetailPanel";
import type { JobSummary } from "../types/api";

export function DiscoverPage() {
  const qc = useQueryClient();
  const [queryInput, setQueryInput] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [mode, setMode] = useState<"hybrid" | "keyword" | "semantic" | "personalized">("hybrid");
  const [location, setLocation] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [employmentType, setEmploymentType] = useState("");
  const [maxExperience, setMaxExperience] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [skillsFilter, setSkillsFilter] = useState("");
  const [sortBy, setSortBy] = useState<"relevance" | "recent" | "salary_desc" | "match">("relevance");
  const [offset, setOffset] = useState(0);
  const limit = 15;
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [statusMsg, setStatusMsg] = useState("");

  const searchQuery = useQuery({
    queryKey: [
      "discover-jobs",
      submittedQuery,
      mode,
      location,
      workMode,
      employmentType,
      maxExperience,
      minSalary,
      skillsFilter,
      sortBy,
      offset,
    ],
    queryFn: () =>
      api.listJobs({
        query: submittedQuery,
        mode,
        location: location || undefined,
        work_mode: workMode || undefined,
        employment_type: employmentType || undefined,
        max_experience: maxExperience !== "" ? Number(maxExperience) : undefined,
        min_salary: minSalary !== "" ? Number(minSalary) : undefined,
        skills: skillsFilter || undefined,
        sort_by: sortBy,
        limit,
        offset,
      }),
  });

  const items = searchQuery.data?.items ?? [];

  useEffect(() => {
    if (items.length > 0 && (selectedJobId === null || !items.some((j) => j.id === selectedJobId))) {
      setSelectedJobId(items[0].id);
    }
  }, [items, selectedJobId]);

  const detailQuery = useQuery({
    queryKey: ["job-detail", selectedJobId],
    queryFn: () => api.getJob(selectedJobId as number),
    enabled: selectedJobId !== null,
  });

  const saveMutation = useMutation({
    mutationFn: async ({ jobId, saved }: { jobId: number; saved: boolean }): Promise<void> => {
      if (saved) {
        await api.unsaveJob(jobId);
      } else {
        await api.saveJob(jobId);
      }
    },
    onSuccess: (_data, vars) => {
      setStatusMsg(vars.saved ? "Removed from saved jobs." : "Job saved to bookmarks.");
      qc.invalidateQueries({ queryKey: ["discover-jobs"] });
      qc.invalidateQueries({ queryKey: ["job-detail", vars.jobId] });
      qc.invalidateQueries({ queryKey: ["saved-jobs"] });
    },
  });

  const trackMutation = useMutation({
    mutationFn: ({ jobId, status }: { jobId: number; status: string }) =>
      api.upsertApplication(jobId, status),
    onSuccess: (_data, vars) => {
      setStatusMsg("Added to application tracker.");
      qc.invalidateQueries({ queryKey: ["discover-jobs"] });
      qc.invalidateQueries({ queryKey: ["job-detail", vars.jobId] });
      qc.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setOffset(0);
    setSubmittedQuery(queryInput);
  };

  return (
    <div className="mx-auto max-w-[1440px] p-4 lg:p-6">
      <div className="sr-only" aria-live="polite">
        {statusMsg}
      </div>

      <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-[#202124]">
            Discover Opportunities
          </h1>
          <p className="text-xs text-[#687078]">
            Hybrid BM25 + semantic retrieval with transparent 5-factor profile alignment.
          </p>
        </div>
        {searchQuery.data && (
          <div className="flex items-center gap-3 font-mono text-xs text-[#687078]">
            <span>{searchQuery.data.total} results</span>
            <span>·</span>
            <span>{searchQuery.data.latency_ms.toFixed(1)} ms</span>
          </div>
        )}
      </div>

      {/* Search & Filters */}
      <search className="mb-4 rounded-lg border border-[#E3E6E8] bg-white p-3">
        <form onSubmit={handleSearchSubmit} className="space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <label htmlFor="discover-query" className="visually-hidden">
                Search jobs with natural language or keywords
              </label>
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#687078]"
                aria-hidden="true"
              />
              <input
                id="discover-query"
                type="search"
                value={queryInput}
                onChange={(e) => setQueryInput(e.target.value)}
                placeholder="e.g. Python backend internship, ECE graduate C++, remote AI LLM roles..."
                className="w-full rounded-md border border-[#E3E6E8] bg-[#F8F9FA] py-2 pl-9 pr-3 text-sm text-[#202124] placeholder:text-[#687078] focus:bg-white"
              />
            </div>

            <div className="flex items-center gap-2">
              <label htmlFor="discover-mode" className="visually-hidden">
                Retrieval mode
              </label>
              <select
                id="discover-mode"
                value={mode}
                onChange={(e) => {
                  setMode(e.target.value as typeof mode);
                  setOffset(0);
                }}
                className="rounded-md border border-[#E3E6E8] bg-white px-2.5 py-2 text-xs font-medium text-[#202124]"
              >
                <option value="hybrid">Hybrid (RRF)</option>
                <option value="personalized">Personalized</option>
                <option value="semantic">Semantic Vector</option>
                <option value="keyword">Keyword (BM25)</option>
              </select>

              <button
                type="submit"
                className="rounded-md bg-[#285C48] px-4 py-2 text-xs font-medium text-white hover:bg-[#204A3B]"
              >
                Search
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 border-t border-[#E3E6E8] pt-2.5 sm:grid-cols-3 lg:grid-cols-6">
            <div>
              <label htmlFor="filter-location" className="mb-1 block text-[11px] font-medium text-[#687078]">
                Location
              </label>
              <select
                id="filter-location"
                value={location}
                onChange={(e) => {
                  setLocation(e.target.value);
                  setOffset(0);
                }}
                className="w-full rounded border border-[#E3E6E8] bg-white px-2 py-1.5 text-xs"
              >
                <option value="">All locations</option>
                <option value="Bangalore">Bangalore</option>
                <option value="Delhi">Delhi</option>
                <option value="Gurgaon">Gurgaon</option>
                <option value="Noida">Noida</option>
                <option value="Hyderabad">Hyderabad</option>
                <option value="Pune">Pune</option>
                <option value="Mumbai">Mumbai</option>
                <option value="Chennai">Chennai</option>
                <option value="Remote">Remote</option>
              </select>
            </div>

            <div>
              <label htmlFor="filter-workmode" className="mb-1 block text-[11px] font-medium text-[#687078]">
                Work mode
              </label>
              <select
                id="filter-workmode"
                value={workMode}
                onChange={(e) => {
                  setWorkMode(e.target.value);
                  setOffset(0);
                }}
                className="w-full rounded border border-[#E3E6E8] bg-white px-2 py-1.5 text-xs"
              >
                <option value="">Any</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="on-site">On-site</option>
              </select>
            </div>

            <div>
              <label htmlFor="filter-emptype" className="mb-1 block text-[11px] font-medium text-[#687078]">
                Employment
              </label>
              <select
                id="filter-emptype"
                value={employmentType}
                onChange={(e) => {
                  setEmploymentType(e.target.value);
                  setOffset(0);
                }}
                className="w-full rounded border border-[#E3E6E8] bg-white px-2 py-1.5 text-xs"
              >
                <option value="">All types</option>
                <option value="internship">Internship</option>
                <option value="full-time">Full-time</option>
                <option value="contract">Contract</option>
              </select>
            </div>

            <div>
              <label htmlFor="filter-exp" className="mb-1 block text-[11px] font-medium text-[#687078]">
                Max experience (yrs)
              </label>
              <select
                id="filter-exp"
                value={maxExperience}
                onChange={(e) => {
                  setMaxExperience(e.target.value);
                  setOffset(0);
                }}
                className="w-full rounded border border-[#E3E6E8] bg-white px-2 py-1.5 text-xs"
              >
                <option value="">Any experience</option>
                <option value="0">0 yrs (Fresher / Intern)</option>
                <option value="1">Up to 1 yr</option>
                <option value="2">Up to 2 yrs</option>
                <option value="3">Up to 3 yrs</option>
              </select>
            </div>

            <div>
              <label htmlFor="filter-skills" className="mb-1 block text-[11px] font-medium text-[#687078]">
                Required skills
              </label>
              <input
                id="filter-skills"
                type="text"
                value={skillsFilter}
                onChange={(e) => {
                  setSkillsFilter(e.target.value);
                  setOffset(0);
                }}
                placeholder="e.g. Python, SQL"
                className="w-full rounded border border-[#E3E6E8] bg-white px-2 py-1.5 text-xs"
              />
            </div>

            <div>
              <label htmlFor="filter-sort" className="mb-1 block text-[11px] font-medium text-[#687078]">
                Sort & Min Salary
              </label>
              <div className="flex gap-1">
                <select
                  id="filter-sort"
                  aria-label="Sort results"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
                  className="w-full rounded border border-[#E3E6E8] bg-white px-2 py-1.5 text-xs"
                >
                  <option value="relevance">Relevance</option>
                  <option value="match">Profile Match</option>
                  <option value="recent">Most Recent</option>
                  <option value="salary_desc">Salary High-Low</option>
                </select>
                <input
                  type="number"
                  aria-label="Minimum salary"
                  placeholder="Min ₹"
                  value={minSalary}
                  onChange={(e) => {
                    setMinSalary(e.target.value);
                    setOffset(0);
                  }}
                  className="w-20 rounded border border-[#E3E6E8] bg-white px-2 py-1.5 text-xs"
                />
              </div>
            </div>
          </div>
        </form>
      </search>

      {/* Two-pane results + sticky detail */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Results column */}
        <section aria-label="Search results" className="space-y-2 lg:col-span-5">
          {searchQuery.isLoading ? (
            <div className="rounded-lg border border-[#E3E6E8] bg-white p-6 text-sm text-[#687078]">
              Searching PostgreSQL job index...
            </div>
          ) : searchQuery.isError ? (
            <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-red-700">
              Failed to load jobs: {(searchQuery.error as Error).message}
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-lg border border-[#E3E6E8] bg-white p-6 text-center">
              <SlidersHorizontal className="mx-auto h-5 w-5 text-[#687078]" aria-hidden="true" />
              <p className="mt-2 text-sm font-medium text-[#202124]">No matching opportunities</p>
              <p className="mt-1 text-xs text-[#687078]">
                Try broadening your location, work mode, or skills filters.
              </p>
            </div>
          ) : (
            <ul className="divide-y divide-[#E3E6E8] overflow-hidden rounded-lg border border-[#E3E6E8] bg-white">
              {items.map((job: JobSummary) => {
                const selected = job.id === selectedJobId;
                return (
                  <li key={job.id}>
                    <div
                      className={`flex items-start justify-between gap-2 p-3.5 transition-colors ${
                        selected ? "bg-[#285C48]/[0.06]" : "hover:bg-[#F8F9FA]"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => setSelectedJobId(job.id)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <div className="flex items-center gap-2 text-[11px] text-[#687078]">
                          <span className="font-medium text-[#202124]">{job.company.name}</span>
                          <span>·</span>
                          <span>{job.location}</span>
                          <span>·</span>
                          <span>{job.work_mode}</span>
                        </div>
                        <div className="mt-0.5 truncate text-sm font-semibold text-[#202124]">
                          {job.title}
                        </div>
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                          <span className="rounded border border-[#E3E6E8] bg-[#F8F9FA] px-1.5 py-0.5 text-[11px] text-[#687078]">
                            {job.employment_type}
                          </span>
                          <span className="rounded border border-[#E3E6E8] bg-[#F8F9FA] px-1.5 py-0.5 text-[11px] text-[#687078]">
                            {job.experience_required === 0 ? "Fresher" : `${job.experience_required}+ yrs`}
                          </span>
                          {job.skills.slice(0, 3).map((s) => (
                            <span
                              key={s}
                              className={`rounded px-1.5 py-0.5 text-[11px] ${
                                job.matched_skills.includes(s)
                                  ? "bg-[#285C48]/10 font-medium text-[#204A3B]"
                                  : "bg-[#F5F6F7] text-[#687078]"
                              }`}
                            >
                              {s}
                            </span>
                          ))}
                        </div>
                      </button>

                      <div className="flex shrink-0 flex-col items-end gap-2">
                        {job.match_score != null && (
                          <span className="rounded bg-[#285C48]/10 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#285C48]">
                            {job.match_score.toFixed(0)}%
                          </span>
                        )}
                        <button
                          type="button"
                          onClick={() => saveMutation.mutate({ jobId: job.id, saved: job.is_saved })}
                          aria-label={job.is_saved ? `Unsave ${job.title}` : `Save ${job.title}`}
                          aria-pressed={job.is_saved}
                          className={`rounded p-1.5 transition-colors ${
                            job.is_saved
                              ? "text-[#285C48] hover:bg-[#285C48]/10"
                              : "text-[#687078] hover:bg-[#EAECEF]"
                          }`}
                        >
                          <Bookmark
                            className="h-4 w-4"
                            fill={job.is_saved ? "currentColor" : "none"}
                            aria-hidden="true"
                          />
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          {/* Pagination */}
          {searchQuery.data && searchQuery.data.total > limit && (
            <div className="flex items-center justify-between rounded-lg border border-[#E3E6E8] bg-white px-3 py-2 text-xs text-[#687078]">
              <span>
                Showing {offset + 1}–{Math.min(offset + items.length, searchQuery.data.total)} of{" "}
                {searchQuery.data.total}
              </span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => setOffset((o) => Math.max(0, o - limit))}
                  className="inline-flex items-center gap-1 rounded border border-[#E3E6E8] px-2 py-1 text-xs disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  Prev
                </button>
                <button
                  type="button"
                  disabled={searchQuery.data.next_cursor == null}
                  onClick={() => {
                    if (searchQuery.data?.next_cursor != null) {
                      setOffset(searchQuery.data.next_cursor);
                    }
                  }}
                  className="inline-flex items-center gap-1 rounded border border-[#E3E6E8] px-2 py-1 text-xs disabled:opacity-40"
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>
          )}
        </section>

        {/* Detail panel */}
        <section aria-label="Selected job details" className="lg:col-span-7">
          <div className="lg:sticky lg:top-16">
            <JobDetailPanel
              job={detailQuery.data ?? null}
              loading={detailQuery.isLoading && selectedJobId !== null}
              onToggleSave={(jobId, saved) => saveMutation.mutate({ jobId, saved })}
              onTrackApplication={(jobId, status) => trackMutation.mutate({ jobId, status })}
              onSelectJob={(jobId) => setSelectedJobId(jobId)}
            />
          </div>
        </section>
      </div>
    </div>
  );
}
