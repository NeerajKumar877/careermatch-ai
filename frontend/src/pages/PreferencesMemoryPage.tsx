import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Brain, Plus, RotateCcw, Trash2 } from "lucide-react";
import { api } from "../services/api";
import type { MemoryItem, Preferences } from "../types/api";

export function PreferencesMemoryPage() {
  const qc = useQueryClient();
  const prefQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const memQuery = useQuery({ queryKey: ["memories"], queryFn: api.listMemory });

  const [prefs, setPrefs] = useState<Preferences>({
    preferred_roles: [],
    preferred_locations: [],
    work_modes: [],
    employment_types: [],
    preferred_company_stages: [],
    min_salary: null,
    salary_currency: "INR",
    remote_only: false,
  });
  const [rolesText, setRolesText] = useState("");
  const [locsText, setLocsText] = useState("");
  const [newMemory, setNewMemory] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (prefQuery.data) {
      setPrefs(prefQuery.data);
      setRolesText(prefQuery.data.preferred_roles.join(", "));
      setLocsText(prefQuery.data.preferred_locations.join(", "));
    }
  }, [prefQuery.data]);

  const savePrefMutation = useMutation({
    mutationFn: (payload: Partial<Preferences>) => api.updatePreferences(payload),
    onSuccess: () => {
      setNotice("Preferences persisted to PostgreSQL.");
      qc.invalidateQueries({ queryKey: ["preferences"] });
      qc.invalidateQueries({ queryKey: ["discover-jobs"] });
    },
  });

  const addMemMutation = useMutation({
    mutationFn: (content: string) => api.createMemory(content, "preference"),
    onSuccess: () => {
      setNewMemory("");
      qc.invalidateQueries({ queryKey: ["memories"] });
    },
  });

  const delMemMutation = useMutation({
    mutationFn: (id: number) => api.deleteMemory(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["memories"] }),
  });

  const resetMemMutation = useMutation({
    mutationFn: () => api.resetMemory(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["memories"] }),
  });

  const toggleItem = (list: string[], value: string) =>
    list.includes(value) ? list.filter((x) => x !== value) : [...list, value];

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-4 lg:p-6">
      <div>
        <h1 className="text-lg font-semibold text-[#202124]">Preferences & Persistent Memory</h1>
        <p className="text-xs text-[#687078]">
          Inspect, edit, and clear user-scoped preferences and facts remembered across sessions.
        </p>
      </div>

      {notice && (
        <div role="status" className="rounded-md border border-[#285C48]/30 bg-[#285C48]/10 px-3 py-2 text-xs font-medium text-[#204A3B]">
          {notice}
        </div>
      )}

      {/* Structured Preferences */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          savePrefMutation.mutate({
            ...prefs,
            preferred_roles: rolesText.split(",").map((s) => s.trim()).filter(Boolean),
            preferred_locations: locsText.split(",").map((s) => s.trim()).filter(Boolean),
          });
        }}
        className="space-y-4 rounded-lg border border-[#E3E6E8] bg-white p-5"
      >
        <h2 className="text-sm font-semibold text-[#202124]">Job Preferences</h2>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="pref-roles" className="mb-1 block text-xs font-medium text-[#202124]">
              Preferred roles (comma-separated)
            </label>
            <input
              id="pref-roles"
              type="text"
              value={rolesText}
              onChange={(e) => setRolesText(e.target.value)}
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="pref-locs" className="mb-1 block text-xs font-medium text-[#202124]">
              Preferred locations (comma-separated)
            </label>
            <input
              id="pref-locs"
              type="text"
              value={locsText}
              onChange={(e) => setLocsText(e.target.value)}
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <fieldset>
            <legend className="mb-1.5 text-xs font-medium text-[#202124]">Work modes</legend>
            <div className="space-y-1 text-xs">
              {["remote", "hybrid", "on-site"].map((wm) => (
                <label key={wm} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={prefs.work_modes.includes(wm)}
                    onChange={() =>
                      setPrefs((p) => ({ ...p, work_modes: toggleItem(p.work_modes, wm) }))
                    }
                    className="accent-[#285C48]"
                  />
                  <span className="capitalize">{wm}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset>
            <legend className="mb-1.5 text-xs font-medium text-[#202124]">Employment types</legend>
            <div className="space-y-1 text-xs">
              {["internship", "full-time", "contract"].map((et) => (
                <label key={et} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={prefs.employment_types.includes(et)}
                    onChange={() =>
                      setPrefs((p) => ({
                        ...p,
                        employment_types: toggleItem(p.employment_types, et),
                      }))
                    }
                    className="accent-[#285C48]"
                  />
                  <span className="capitalize">{et}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <div>
            <label htmlFor="pref-salary" className="mb-1 block text-xs font-medium text-[#202124]">
              Minimum salary (INR)
            </label>
            <input
              id="pref-salary"
              type="number"
              min="0"
              value={prefs.min_salary ?? ""}
              onChange={(e) =>
                setPrefs((p) => ({
                  ...p,
                  min_salary: e.target.value ? Number(e.target.value) : null,
                }))
              }
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-1.5 text-sm"
            />
            <label className="mt-2.5 flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={prefs.remote_only}
                onChange={(e) => setPrefs((p) => ({ ...p, remote_only: e.target.checked }))}
                className="accent-[#285C48]"
              />
              Remote-only preference
            </label>
          </div>
        </div>

        <div className="flex justify-end border-t border-[#E3E6E8] pt-3">
          <button
            type="submit"
            disabled={savePrefMutation.isPending}
            className="rounded-md bg-[#285C48] px-4 py-2 text-xs font-medium text-white hover:bg-[#204A3B]"
          >
            {savePrefMutation.isPending ? "Saving..." : "Save Preferences"}
          </button>
        </div>
      </form>

      {/* Long-Term Agent Memory */}
      <section className="rounded-lg border border-[#E3E6E8] bg-white p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Brain className="h-4 w-4 text-[#285C48]" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-[#202124]">
              Persistent Agent Memory ({(memQuery.data ?? []).length})
            </h2>
          </div>
          <button
            type="button"
            onClick={() => resetMemMutation.mutate()}
            className="inline-flex items-center gap-1 rounded border border-[#E3E6E8] px-2.5 py-1 text-xs text-[#687078] hover:bg-[#F5F6F7] hover:text-red-700"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Reset memory
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (newMemory.trim()) addMemMutation.mutate(newMemory.trim());
          }}
          className="mb-4 flex gap-2"
        >
          <label htmlFor="add-memory-input" className="visually-hidden">
            Add explicit memory fact
          </label>
          <input
            id="add-memory-input"
            type="text"
            value={newMemory}
            onChange={(e) => setNewMemory(e.target.value)}
            placeholder="Add explicit fact (e.g. Prefer early-stage AI infrastructure startups)"
            className="flex-1 rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-3 py-1.5 text-sm"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-md bg-[#285C48] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#204A3B]"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Remember
          </button>
        </form>

        {(memQuery.data ?? []).length === 0 ? (
          <p className="text-xs text-[#687078]">No persistent memories stored for this user.</p>
        ) : (
          <ul className="divide-y divide-[#E3E6E8] border-t border-[#E3E6E8]">
            {(memQuery.data ?? []).map((mem: MemoryItem) => (
              <li key={mem.id} className="flex items-center justify-between gap-3 py-2.5 text-xs">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="rounded border border-[#E3E6E8] bg-[#F8F9FA] px-1.5 py-0.5 text-[10px] font-medium uppercase text-[#687078]">
                      {mem.source_type}
                    </span>
                    <span className="text-[11px] text-[#687078]">{mem.category}</span>
                  </div>
                  <p className="mt-1 text-[#202124]">{mem.content}</p>
                </div>
                <button
                  type="button"
                  onClick={() => delMemMutation.mutate(mem.id)}
                  aria-label={`Delete memory: ${mem.content}`}
                  className="rounded p-1.5 text-[#687078] hover:bg-[#F5F6F7] hover:text-red-700"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
