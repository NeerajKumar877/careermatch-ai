import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, Briefcase, Trash2 } from "lucide-react";
import { api } from "../services/api";
import type { Application, SavedJob } from "../types/api";

const APP_STATUSES = ["saved", "applied", "interviewing", "offer", "rejected"] as const;

export function SavedJobsPage() {
  const qc = useQueryClient();
  const savedQuery = useQuery({ queryKey: ["saved-jobs"], queryFn: api.listSavedJobs });

  const unsaveMutation = useMutation({
    mutationFn: (jobId: number) => api.unsaveJob(jobId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["saved-jobs"] });
      qc.invalidateQueries({ queryKey: ["discover-jobs"] });
    },
  });

  const trackMutation = useMutation({
    mutationFn: (jobId: number) => api.upsertApplication(jobId, "applied"),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["saved-jobs"] });
    },
  });

  return (
    <div className="mx-auto max-w-5xl p-4 lg:p-6">
      <div className="mb-4">
        <h1 className="text-lg font-semibold text-[#202124]">Saved Jobs</h1>
        <p className="text-xs text-[#687078]">
          Persistent bookmarks backed by PostgreSQL.
        </p>
      </div>

      {savedQuery.isLoading ? (
        <p className="text-sm text-[#687078]">Loading saved jobs...</p>
      ) : (savedQuery.data ?? []).length === 0 ? (
        <div className="rounded-lg border border-[#E3E6E8] bg-white p-8 text-center">
          <Bookmark className="mx-auto h-5 w-5 text-[#687078]" aria-hidden="true" />
          <p className="mt-2 text-sm font-medium text-[#202124]">No saved jobs yet</p>
          <p className="mt-1 text-xs text-[#687078]">
            Save roles from Discover to compare skills and track applications.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-[#E3E6E8] rounded-lg border border-[#E3E6E8] bg-white">
          {(savedQuery.data ?? []).map((item: SavedJob) => (
            <li key={item.id} className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center">
              <div>
                <div className="text-xs text-[#687078]">
                  {item.job.company.name} · {item.job.location} ({item.job.work_mode})
                </div>
                <div className="text-sm font-semibold text-[#202124]">{item.job.title}</div>
                <div className="mt-1 flex flex-wrap gap-1.5 text-[11px] text-[#687078]">
                  <span>Alignment: {item.job.match_score?.toFixed(0) ?? "--"}%</span>
                  <span>·</span>
                  <span>Matched: {item.job.matched_skills.join(", ") || "None"}</span>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => trackMutation.mutate(item.job_id)}
                  className="rounded-md bg-[#285C48] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#204A3B]"
                >
                  Mark Applied
                </button>
                <button
                  type="button"
                  onClick={() => unsaveMutation.mutate(item.job_id)}
                  aria-label={`Remove ${item.job.title} from saved jobs`}
                  className="rounded-md border border-[#E3E6E8] p-1.5 text-[#687078] hover:bg-[#F5F6F7] hover:text-red-700"
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ApplicationsPage() {
  const qc = useQueryClient();
  const appsQuery = useQuery({ queryKey: ["applications"], queryFn: api.listApplications });
  const [notesDraft, setNotesDraft] = useState<Record<number, string>>({});

  const updateMutation = useMutation({
    mutationFn: ({ id, status, notes }: { id: number; status?: string; notes?: string }) =>
      api.updateApplication(id, { status, notes }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  return (
    <div className="mx-auto max-w-5xl p-4 lg:p-6">
      <div className="mb-4">
        <h1 className="text-lg font-semibold text-[#202124]">Applications Tracker</h1>
        <p className="text-xs text-[#687078]">
          Track your pipeline manually. CareerMatch AI never submits applications automatically.
        </p>
      </div>

      {appsQuery.isLoading ? (
        <p className="text-sm text-[#687078]">Loading applications...</p>
      ) : (appsQuery.data ?? []).length === 0 ? (
        <div className="rounded-lg border border-[#E3E6E8] bg-white p-8 text-center">
          <Briefcase className="mx-auto h-5 w-5 text-[#687078]" aria-hidden="true" />
          <p className="mt-2 text-sm font-medium text-[#202124]">No tracked applications yet</p>
          <p className="mt-1 text-xs text-[#687078]">
            Click "Track application" on any job in Discover to add it here.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {(appsQuery.data ?? []).map((app: Application) => {
            const currentNotes = notesDraft[app.id] ?? app.notes ?? "";
            return (
              <div key={app.id} className="rounded-lg border border-[#E3E6E8] bg-white p-4">
                <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
                  <div>
                    <div className="text-xs text-[#687078]">
                      {app.job.company.name} · {app.job.location} · {app.job.employment_type}
                    </div>
                    <h2 className="text-sm font-semibold text-[#202124]">{app.job.title}</h2>
                  </div>

                  <div className="flex items-center gap-2">
                    <label htmlFor={`status-${app.id}`} className="text-xs text-[#687078]">
                      Status
                    </label>
                    <select
                      id={`status-${app.id}`}
                      value={app.status}
                      onChange={(e) =>
                        updateMutation.mutate({ id: app.id, status: e.target.value })
                      }
                      className="rounded-md border border-[#E3E6E8] bg-white px-2.5 py-1.5 text-xs font-medium capitalize text-[#202124]"
                    >
                      {APP_STATUSES.map((st) => (
                        <option key={st} value={st}>
                          {st}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                  <label htmlFor={`notes-${app.id}`} className="visually-hidden">
                    Personal notes for {app.job.title}
                  </label>
                  <input
                    id={`notes-${app.id}`}
                    type="text"
                    value={currentNotes}
                    onChange={(e) =>
                      setNotesDraft((prev) => ({ ...prev, [app.id]: e.target.value }))
                    }
                    placeholder="Add personal notes (referral contact, interview dates, prep topics)..."
                    className="flex-1 rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-3 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => updateMutation.mutate({ id: app.id, notes: currentNotes })}
                    className="rounded-md border border-[#E3E6E8] bg-white px-3 py-1.5 text-xs font-medium text-[#202124] hover:bg-[#F5F6F7]"
                  >
                    Save note
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
