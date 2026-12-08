import { Bookmark, Check, ExternalLink, MapPin, Briefcase, Clock, Layers } from "lucide-react";
import type { JobDetail, JobSummary } from "../types/api";

function formatSalary(job: JobSummary): string {
  if (job.salary_min == null && job.salary_max == null) {
    return "Compensation not disclosed";
  }
  const cur = job.salary_currency || "INR";
  const fmt = (n: number) =>
    cur === "INR" && n >= 100000
      ? `₹${(n / 100000).toFixed(1)}L`
      : `${cur} ${n.toLocaleString()}`;
  if (job.salary_min != null && job.salary_max != null) {
    return `${fmt(job.salary_min)} – ${fmt(job.salary_max)}`;
  }
  return fmt((job.salary_max ?? job.salary_min) as number);
}

export function JobDetailPanel({
  job,
  loading,
  onToggleSave,
  onTrackApplication,
  onSelectJob,
}: {
  job: JobDetail | null;
  loading: boolean;
  onToggleSave: (jobId: number, currentlySaved: boolean) => void;
  onTrackApplication: (jobId: number, status: string) => void;
  onSelectJob: (jobId: number) => void;
}) {
  if (loading) {
    return (
      <div className="rounded-lg border border-[#E3E6E8] bg-white p-6 text-sm text-[#687078]">
        Loading job details...
      </div>
    );
  }

  if (!job) {
    return (
      <div className="rounded-lg border border-[#E3E6E8] bg-white p-6 text-sm text-[#687078]">
        Select a job listing from the list to inspect skill coverage, match breakdown, and requirements.
      </div>
    );
  }

  const bd = job.score_breakdown;

  return (
    <article className="rounded-lg border border-[#E3E6E8] bg-white">
      {/* Header */}
      <div className="border-b border-[#E3E6E8] p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-xs text-[#687078]">
              <span className="font-medium text-[#202124]">{job.company.name}</span>
              {job.company.company_stage && (
                <span className="rounded border border-[#E3E6E8] bg-[#F8F9FA] px-1.5 py-0.5 text-[11px]">
                  {job.company.company_stage}
                </span>
              )}
              {job.is_demo_data && (
                <span className="rounded border border-[#E3E6E8] bg-[#F8F9FA] px-1.5 py-0.5 text-[11px] text-[#687078]">
                  Demo dataset
                </span>
              )}
              <span className="font-mono text-[11px] text-[#687078]">#{job.id}</span>
            </div>
            <h2 className="mt-1 text-lg font-semibold leading-snug text-[#202124]">
              {job.title}
            </h2>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={() => onToggleSave(job.id, job.is_saved)}
              aria-pressed={job.is_saved}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                job.is_saved
                  ? "border-[#285C48] bg-[#285C48]/10 text-[#285C48]"
                  : "border-[#E3E6E8] bg-white text-[#202124] hover:bg-[#F5F6F7]"
              }`}
            >
              <Bookmark className="h-3.5 w-3.5" aria-hidden="true" />
              {job.is_saved ? "Saved" : "Save"}
            </button>
            <button
              type="button"
              onClick={() => onTrackApplication(job.id, job.application_status ? "applied" : "saved")}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#285C48] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#204A3B]"
            >
              {job.application_status ? (
                <>
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  Tracked ({job.application_status})
                </>
              ) : (
                "Track application"
              )}
            </button>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-[#687078]">
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
            {job.location} ({job.work_mode})
          </span>
          <span className="inline-flex items-center gap-1">
            <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
            {job.employment_type}
          </span>
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            {job.experience_required === 0 ? "0+ yrs (Fresher)" : `${job.experience_required}+ yrs`}
          </span>
          <span className="inline-flex items-center gap-1 font-medium text-[#202124]">
            {formatSalary(job)}
          </span>
        </div>
      </div>

      {/* Match Explanation & Breakdown */}
      {bd && (
        <div className="border-b border-[#E3E6E8] bg-[#F8F9FA] px-5 py-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#687078]">
              Profile Alignment Breakdown
            </h3>
            <span className="rounded bg-[#285C48]/10 px-2 py-0.5 font-mono text-xs font-semibold text-[#285C48]">
              Alignment {bd.final_score.toFixed(1)} / 100
            </span>
          </div>
          {job.explanation && (
            <p className="mt-1.5 text-xs leading-relaxed text-[#202124]">{job.explanation}</p>
          )}
          <div className="mt-3 grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-5">
            <div className="rounded border border-[#E3E6E8] bg-white px-2.5 py-1.5">
              <div className="text-[#687078]">Retrieval (40%)</div>
              <div className="font-mono font-semibold text-[#202124]">
                {(bd.retrieval_score * 100).toFixed(0)}%
              </div>
            </div>
            <div className="rounded border border-[#E3E6E8] bg-white px-2.5 py-1.5">
              <div className="text-[#687078]">Skills (30%)</div>
              <div className="font-mono font-semibold text-[#202124]">
                {(bd.skill_coverage * 100).toFixed(0)}%
              </div>
            </div>
            <div className="rounded border border-[#E3E6E8] bg-white px-2.5 py-1.5">
              <div className="text-[#687078]">Experience (15%)</div>
              <div className="font-mono font-semibold text-[#202124]">
                {(bd.experience_compatibility * 100).toFixed(0)}%
              </div>
            </div>
            <div className="rounded border border-[#E3E6E8] bg-white px-2.5 py-1.5">
              <div className="text-[#687078]">Preferences (10%)</div>
              <div className="font-mono font-semibold text-[#202124]">
                {(bd.preference_alignment * 100).toFixed(0)}%
              </div>
            </div>
            <div className="rounded border border-[#E3E6E8] bg-white px-2.5 py-1.5">
              <div className="text-[#687078]">Freshness (5%)</div>
              <div className="font-mono font-semibold text-[#202124]">
                {(bd.freshness_score * 100).toFixed(0)}%
              </div>
            </div>
          </div>
          <p className="mt-2 text-[11px] text-[#687078]">
            Score reflects query relevance and profile overlap, not hiring probability.
          </p>
        </div>
      )}

      {/* Skills Match vs Missing */}
      <div className="border-b border-[#E3E6E8] px-5 py-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <h3 className="text-xs font-semibold text-[#202124]">
              Matched skills ({job.matched_skills.length})
            </h3>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {job.matched_skills.length === 0 ? (
                <span className="text-xs text-[#687078]">None matched yet</span>
              ) : (
                job.matched_skills.map((s) => (
                  <span
                    key={s}
                    className="rounded border border-[#285C48]/25 bg-[#285C48]/10 px-2 py-0.5 text-xs font-medium text-[#204A3B]"
                  >
                    {s}
                  </span>
                ))
              )}
            </div>
          </div>
          <div>
            <h3 className="text-xs font-semibold text-[#202124]">
              Missing skills ({job.missing_skills.length})
            </h3>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {job.missing_skills.length === 0 ? (
                <span className="text-xs text-[#285C48]">All listed skills covered</span>
              ) : (
                job.missing_skills.map((s) => (
                  <span
                    key={s}
                    className="rounded border border-[#E3E6E8] bg-[#F8F9FA] px-2 py-0.5 text-xs text-[#687078]"
                  >
                    {s}
                  </span>
                ))
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Overview, Responsibilities, Requirements */}
      <div className="space-y-4 p-5 text-sm leading-relaxed text-[#202124]">
        <section>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#687078]">
            Role Overview
          </h3>
          <p className="mt-1.5 text-[13px] text-[#202124]">{job.description}</p>
        </section>

        {job.responsibilities.length > 0 && (
          <section>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#687078]">
              Responsibilities
            </h3>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[13px] text-[#202124]">
              {job.responsibilities.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          </section>
        )}

        {job.requirements.length > 0 && (
          <section>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#687078]">
              Requirements
            </h3>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[13px] text-[#202124]">
              {job.requirements.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          </section>
        )}

        {job.original_url && (
          <div className="pt-1">
            <a
              href={job.original_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-[#285C48] hover:underline"
            >
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              Source reference ({job.source}: {job.external_id})
            </a>
          </div>
        )}
      </div>

      {/* Similar Jobs */}
      {job.similar_jobs.length > 0 && (
        <div className="border-t border-[#E3E6E8] bg-[#F8F9FA] px-5 py-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#687078]">
            <Layers className="h-3.5 w-3.5" aria-hidden="true" />
            Similar Opportunities
          </div>
          <ul className="mt-2 space-y-1.5">
            {job.similar_jobs.map((sim) => (
              <li key={sim.id}>
                <button
                  type="button"
                  onClick={() => onSelectJob(sim.id)}
                  className="flex w-full items-center justify-between rounded border border-[#E3E6E8] bg-white px-3 py-2 text-left text-xs hover:border-[#285C48]"
                >
                  <span className="truncate font-medium text-[#202124]">
                    {sim.title} · <span className="font-normal text-[#687078]">{sim.company.name}</span>
                  </span>
                  <span className="ml-2 shrink-0 font-mono text-[11px] text-[#285C48]">
                    {sim.match_score?.toFixed(0) ?? "--"}%
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </article>
  );
}
