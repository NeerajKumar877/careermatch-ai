import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileUp, Plus, X } from "lucide-react";
import { api } from "../services/api";
import type { Profile, ResumeExtractionPreview } from "../types/api";

export function ProfilePage() {
  const qc = useQueryClient();
  const profileQuery = useQuery({ queryKey: ["profile"], queryFn: api.getProfile });

  const [form, setForm] = useState<Partial<Profile>>({});
  const [skillInput, setSkillInput] = useState("");
  const [saveNotice, setSaveNotice] = useState("");
  const [resumePreview, setResumePreview] = useState<ResumeExtractionPreview | null>(null);
  const [resumeError, setResumeError] = useState<string | null>(null);

  useEffect(() => {
    if (profileQuery.data) {
      setForm(profileQuery.data);
    }
  }, [profileQuery.data]);

  const updateMutation = useMutation({
    mutationFn: (payload: Partial<Profile>) => api.updateProfile(payload),
    onSuccess: (updated) => {
      setForm(updated);
      setSaveNotice("Profile saved. Personalized job rankings updated.");
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["discover-jobs"] });
    },
  });

  const handleAddSkill = () => {
    const trimmed = skillInput.trim();
    if (!trimmed) return;
    const current = form.skills ?? [];
    if (!current.some((s) => s.toLowerCase() === trimmed.toLowerCase())) {
      setForm((prev) => ({ ...prev, skills: [...current, trimmed] }));
    }
    setSkillInput("");
  };

  const handleResumeUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setResumeError(null);
    try {
      const preview = await api.previewResume(file);
      setResumePreview(preview);
    } catch (err) {
      setResumeError(err instanceof Error ? err.message : "Failed to parse PDF");
    }
  };

  const applyResumePreview = () => {
    if (!resumePreview) return;
    const existingSkills = new Set((form.skills ?? []).map((s) => s.toLowerCase()));
    const mergedSkills = [...(form.skills ?? [])];
    for (const sk of resumePreview.extracted_skills) {
      if (!existingSkills.has(sk.toLowerCase())) {
        mergedSkills.push(sk);
      }
    }
    setForm((prev) => ({
      ...prev,
      education: resumePreview.extracted_education ?? prev.education,
      degree_field: resumePreview.extracted_degree_field ?? prev.degree_field,
      graduation_year: resumePreview.extracted_graduation_year ?? prev.graduation_year,
      skills: mergedSkills,
    }));
    setResumePreview(null);
    setSaveNotice("Extracted fields copied to form. Review and click Save Profile to persist.");
  };

  if (profileQuery.isLoading) {
    return <div className="p-6 text-sm text-[#687078]">Loading candidate profile...</div>;
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-4 lg:p-6">
      <div>
        <h1 className="text-lg font-semibold text-[#202124]">My Profile</h1>
        <p className="text-xs text-[#687078]">
          Changes to skills, experience, or degree field immediately recalculate personalized match scores.
        </p>
      </div>

      {saveNotice && (
        <div role="status" className="rounded-md border border-[#285C48]/30 bg-[#285C48]/10 px-3 py-2 text-xs font-medium text-[#204A3B]">
          {saveNotice}
        </div>
      )}

      {/* Resume Upload & Review */}
      <section className="rounded-lg border border-[#E3E6E8] bg-white p-4">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-sm font-semibold text-[#202124]">PDF Resume Extraction</h2>
            <p className="text-xs text-[#687078]">
              Extract explicitly listed skills and education from a PDF resume. Nothing is saved until you review and confirm.
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-3 py-1.5 text-xs font-medium text-[#202124] hover:bg-[#EAECEF]">
            <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
            Upload PDF
            <input type="file" accept=".pdf,application/pdf" onChange={handleResumeUpload} className="visually-hidden" />
          </label>
        </div>

        {resumeError && (
          <p role="alert" className="mt-2 text-xs text-red-700">
            {resumeError}
          </p>
        )}

        {resumePreview && (
          <div className="mt-4 space-y-2 rounded-md border border-[#E3E6E8] bg-[#F8F9FA] p-3 text-xs">
            <div className="font-semibold text-[#202124]">
              Review Extracted Data ({resumePreview.filename})
            </div>
            <p className="text-[#687078]">
              Education: {resumePreview.extracted_education ?? "Not detected"} · Field:{" "}
              {resumePreview.extracted_degree_field ?? "Not detected"} · Graduation:{" "}
              {resumePreview.extracted_graduation_year ?? "Not detected"}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {resumePreview.extracted_skills.map((s) => (
                <span key={s} className="rounded bg-white px-2 py-0.5 text-[11px] ring-1 ring-[#E3E6E8]">
                  {s}
                </span>
              ))}
            </div>
            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={applyResumePreview}
                className="rounded-md bg-[#285C48] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#204A3B]"
              >
                Apply to Profile Form
              </button>
              <button
                type="button"
                onClick={() => setResumePreview(null)}
                className="rounded-md border border-[#E3E6E8] bg-white px-3 py-1.5 text-xs text-[#687078]"
              >
                Discard
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Main Profile Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          updateMutation.mutate(form);
        }}
        className="space-y-4 rounded-lg border border-[#E3E6E8] bg-white p-5"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="prof-name" className="mb-1 block text-xs font-medium text-[#202124]">
              Full name
            </label>
            <input
              id="prof-name"
              type="text"
              required
              value={form.full_name ?? ""}
              onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="prof-headline" className="mb-1 block text-xs font-medium text-[#202124]">
              Headline
            </label>
            <input
              id="prof-headline"
              type="text"
              value={form.headline ?? ""}
              onChange={(e) => setForm((p) => ({ ...p, headline: e.target.value }))}
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="prof-edu" className="mb-1 block text-xs font-medium text-[#202124]">
              Education
            </label>
            <input
              id="prof-edu"
              type="text"
              value={form.education ?? ""}
              onChange={(e) => setForm((p) => ({ ...p, education: e.target.value }))}
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-3 gap-2">
            <div>
              <label htmlFor="prof-field" className="mb-1 block text-xs font-medium text-[#202124]">
                Degree field
              </label>
              <input
                id="prof-field"
                type="text"
                value={form.degree_field ?? ""}
                onChange={(e) => setForm((p) => ({ ...p, degree_field: e.target.value }))}
                className="w-full rounded-md border border-[#E3E6E8] px-2.5 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="prof-grad" className="mb-1 block text-xs font-medium text-[#202124]">
                Grad year
              </label>
              <input
                id="prof-grad"
                type="number"
                value={form.graduation_year ?? ""}
                onChange={(e) =>
                  setForm((p) => ({
                    ...p,
                    graduation_year: e.target.value ? Number(e.target.value) : null,
                  }))
                }
                className="w-full rounded-md border border-[#E3E6E8] px-2.5 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="prof-exp" className="mb-1 block text-xs font-medium text-[#202124]">
                Exp (yrs)
              </label>
              <input
                id="prof-exp"
                type="number"
                step="0.5"
                min="0"
                value={form.experience_years ?? 0}
                onChange={(e) =>
                  setForm((p) => ({ ...p, experience_years: Number(e.target.value) }))
                }
                className="w-full rounded-md border border-[#E3E6E8] px-2.5 py-2 text-sm"
              />
            </div>
          </div>
        </div>

        <div>
          <label htmlFor="prof-bio" className="mb-1 block text-xs font-medium text-[#202124]">
            Career summary
          </label>
          <textarea
            id="prof-bio"
            rows={3}
            value={form.bio ?? ""}
            onChange={(e) => setForm((p) => ({ ...p, bio: e.target.value }))}
            className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
          />
        </div>

        {/* Skills Tag Editor */}
        <div>
          <label htmlFor="prof-skill-input" className="mb-1 block text-xs font-medium text-[#202124]">
            Technical Skills
          </label>
          <div className="flex gap-2">
            <input
              id="prof-skill-input"
              type="text"
              value={skillInput}
              onChange={(e) => setSkillInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAddSkill();
                }
              }}
              placeholder="Add skill (e.g. Kubernetes, PyTorch, C++)"
              className="flex-1 rounded-md border border-[#E3E6E8] px-3 py-1.5 text-sm"
            />
            <button
              type="button"
              onClick={handleAddSkill}
              className="inline-flex items-center gap-1 rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-3 py-1.5 text-xs font-medium hover:bg-[#EAECEF]"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add
            </button>
          </div>

          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {(form.skills ?? []).map((sk) => (
              <span
                key={sk}
                className="inline-flex items-center gap-1 rounded border border-[#285C48]/25 bg-[#285C48]/10 px-2.5 py-1 text-xs font-medium text-[#204A3B]"
              >
                {sk}
                <button
                  type="button"
                  onClick={() =>
                    setForm((p) => ({
                      ...p,
                      skills: (p.skills ?? []).filter((item) => item !== sk),
                    }))
                  }
                  aria-label={`Remove ${sk}`}
                  className="rounded hover:bg-[#285C48]/20"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                </button>
              </span>
            ))}
          </div>
        </div>

        <div className="flex justify-end border-t border-[#E3E6E8] pt-4">
          <button
            type="submit"
            disabled={updateMutation.isPending}
            className="rounded-md bg-[#285C48] px-4 py-2 text-xs font-medium text-white hover:bg-[#204A3B] disabled:opacity-50"
          >
            {updateMutation.isPending ? "Saving..." : "Save Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
