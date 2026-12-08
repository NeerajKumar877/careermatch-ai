import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  ChevronRight,
  Plus,
  Send,
  Square,
  Terminal,
} from "lucide-react";
import { api } from "../services/api";
import type { ChatMessage, JobDetail, ToolTraceItem } from "../types/api";

const SUGGESTED_PROMPTS = [
  "Find software engineering jobs suitable for an ECE graduate.",
  "Find backend engineering internships requiring Python and SQL.",
  "Recommend remote AI engineering internships for freshers.",
  "Remember that I prefer startups and backend engineering roles.",
];

export function AssistantPage() {
  const qc = useQueryClient();
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamText, setStreamText] = useState("");
  const [streamTraces, setStreamTraces] = useState<ToolTraceItem[]>([]);
  const [activeTool, setActiveTool] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [useDeterministic, setUseDeterministic] = useState(true);
  const [previewJob, setPreviewJob] = useState<JobDetail | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const statusQuery = useQuery({
    queryKey: ["system-status"],
    queryFn: api.getSystemStatus,
  });

  const convsQuery = useQuery({
    queryKey: ["conversations"],
    queryFn: api.listConversations,
  });

  useEffect(() => {
    if (activeConvId === null && convsQuery.data && convsQuery.data.length > 0) {
      setActiveConvId(convsQuery.data[0].id);
    }
  }, [activeConvId, convsQuery.data]);

  const msgsQuery = useQuery({
    queryKey: ["messages", activeConvId],
    queryFn: () => api.listMessages(activeConvId as number),
    enabled: activeConvId !== null,
  });

  const handleNewConversation = async () => {
    const created = await api.createConversation("New Career Search");
    await qc.invalidateQueries({ queryKey: ["conversations"] });
    setActiveConvId(created.id);
    setErrorMsg(null);
  };

  const handleSend = async (promptText?: string) => {
    const text = (promptText ?? input).trim();
    if (!text || streaming) return;
    setErrorMsg(null);

    let convId = activeConvId;
    if (convId === null) {
      const created = await api.createConversation(text.slice(0, 60));
      await qc.invalidateQueries({ queryKey: ["conversations"] });
      convId = created.id;
      setActiveConvId(convId);
    }

    if (!promptText) setInput("");
    setStreaming(true);
    setStreamText("");
    setStreamTraces([]);
    setActiveTool(null);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await api.streamChatMessage(
        convId,
        text,
        useDeterministic,
        {
          onToolStart: (toolName) => setActiveTool(toolName),
          onToolResult: (trace) => {
            setActiveTool(null);
            setStreamTraces((prev) => [...prev, trace]);
          },
          onToken: (delta) => setStreamText((prev) => prev + delta),
          onDone: async () => {
            await qc.invalidateQueries({ queryKey: ["messages", convId] });
            await qc.invalidateQueries({ queryKey: ["conversations"] });
            await qc.invalidateQueries({ queryKey: ["memories"] });
          },
          onError: (msg) => setErrorMsg(msg),
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setErrorMsg(err instanceof Error ? err.message : "Assistant request failed");
      }
    } finally {
      setStreaming(false);
      setActiveTool(null);
      abortRef.current = null;
      await qc.invalidateQueries({ queryKey: ["messages", convId] });
    }
  };

  const openJobPreview = async (jobId: number) => {
    try {
      const detail = await api.getJob(jobId);
      setPreviewJob(detail);
    } catch {
      setPreviewJob(null);
    }
  };

  const llmConfigured = statusQuery.data?.llm_configured ?? false;

  return (
    <div className="mx-auto flex h-[calc(100vh-3rem)] max-w-[1440px] flex-col lg:flex-row">
      {/* Thread History */}
      <aside
        aria-label="Conversation history"
        className="w-full shrink-0 border-b border-[#E3E6E8] bg-white p-3 lg:w-64 lg:border-b-0 lg:border-r"
      >
        <div className="mb-3 flex items-center justify-between">
          <h1 className="text-sm font-semibold text-[#202124]">Career Assistant</h1>
          <button
            type="button"
            onClick={handleNewConversation}
            className="inline-flex items-center gap-1 rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-2 py-1 text-xs font-medium text-[#202124] hover:bg-[#EAECEF]"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            New
          </button>
        </div>

        <ul className="flex gap-1 overflow-x-auto lg:flex-col lg:overflow-y-auto">
          {(convsQuery.data ?? []).map((conv) => (
            <li key={conv.id} className="shrink-0">
              <button
                type="button"
                onClick={() => setActiveConvId(conv.id)}
                className={`w-full truncate rounded-md px-2.5 py-1.5 text-left text-xs transition-colors ${
                  conv.id === activeConvId
                    ? "bg-[#285C48]/10 font-medium text-[#204A3B]"
                    : "text-[#687078] hover:bg-[#F5F6F7] hover:text-[#202124]"
                }`}
              >
                {conv.title}
              </button>
            </li>
          ))}
        </ul>
      </aside>

      {/* Main Conversation Stream */}
      <div className="flex min-w-0 flex-1 flex-col bg-[#F8F9FA]">
        {!llmConfigured && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E3E6E8] bg-white px-4 py-2 text-xs">
            <div className="flex items-center gap-2 text-[#687078]">
              <AlertCircle className="h-4 w-4 text-[#285C48]" aria-hidden="true" />
              <span>
                No external LLM API key configured (<code className="font-mono">GEMINI_API_KEY</code> /{" "}
                <code className="font-mono">OPENAI_API_KEY</code>).
              </span>
            </div>
            <label className="flex cursor-pointer items-center gap-2 font-medium text-[#202124]">
              <input
                type="checkbox"
                checked={useDeterministic}
                onChange={(e) => setUseDeterministic(e.target.checked)}
                className="accent-[#285C48]"
              />
              Use Deterministic Tool Runner (no LLM)
            </label>
          </div>
        )}

        <div className="flex-1 overflow-y-auto p-4 lg:p-6">
          <div className="mx-auto max-w-3xl space-y-6">
            {(!msgsQuery.data || msgsQuery.data.length === 0) && !streaming && (
              <div className="rounded-lg border border-[#E3E6E8] bg-white p-6">
                <h2 className="text-base font-semibold text-[#202124]">
                  Ask CareerMatch AI about jobs, skill gaps, or your profile
                </h2>
                <p className="mt-1 text-xs text-[#687078]">
                  Answers are grounded in PostgreSQL job records via real backend tool calls.
                </p>
                <div className="mt-4 grid gap-2 sm:grid-cols-2">
                  {SUGGESTED_PROMPTS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => handleSend(q)}
                      className="rounded-md border border-[#E3E6E8] bg-[#F8F9FA] p-3 text-left text-xs text-[#202124] hover:border-[#285C48] hover:bg-white"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {(msgsQuery.data ?? []).map((msg: ChatMessage) => (
              <div key={msg.id} className="space-y-2">
                {msg.role === "user" ? (
                  <div className="border-b border-[#E3E6E8] pb-2">
                    <div className="text-[11px] font-medium uppercase tracking-wide text-[#687078]">
                      Query
                    </div>
                    <p className="mt-0.5 text-base font-semibold text-[#202124]">{msg.content}</p>
                  </div>
                ) : (
                  <div className="rounded-lg border border-[#E3E6E8] bg-white p-4">
                    <div className="mb-2 flex items-center justify-between text-[11px] text-[#687078]">
                      <span className="font-medium text-[#285C48]">CareerMatch Answer</span>
                      {msg.provider_label && (
                        <span className="rounded border border-[#E3E6E8] bg-[#F8F9FA] px-1.5 py-0.5 font-mono">
                          {msg.provider_label}
                        </span>
                      )}
                    </div>

                    {msg.tool_trace.length > 0 && (
                      <details className="mb-3 rounded border border-[#E3E6E8] bg-[#F8F9FA] px-3 py-2 text-xs">
                        <summary className="flex cursor-pointer items-center gap-1.5 font-medium text-[#202124]">
                          <Terminal className="h-3.5 w-3.5 text-[#285C48]" aria-hidden="true" />
                          Tool Execution ({msg.tool_trace.length} steps)
                        </summary>
                        <ul className="mt-2 space-y-1.5 border-t border-[#E3E6E8] pt-2">
                          {msg.tool_trace.map((tr, i) => (
                            <li key={i} className="flex items-start justify-between gap-2 text-[11px]">
                              <span className="text-[#202124]">
                                <code className="font-mono font-semibold text-[#285C48]">
                                  {tr.tool_name}
                                </code>
                                : {tr.summary}
                              </span>
                              <span className="shrink-0 font-mono text-[#687078]">
                                {tr.latency_ms.toFixed(0)}ms
                              </span>
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}

                    <div className="whitespace-pre-wrap text-sm leading-relaxed text-[#202124]">
                      {msg.content}
                    </div>

                    {msg.referenced_job_ids.length > 0 && (
                      <div className="mt-3 border-t border-[#E3E6E8] pt-3">
                        <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-[#687078]">
                          Referenced Database Records
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {msg.referenced_job_ids.map((jid) => (
                            <button
                              key={jid}
                              type="button"
                              onClick={() => openJobPreview(jid)}
                              className="inline-flex items-center gap-1 rounded border border-[#E3E6E8] bg-[#F8F9FA] px-2 py-1 font-mono text-xs text-[#285C48] hover:border-[#285C48] hover:bg-white"
                            >
                              Job #{jid}
                              <ChevronRight className="h-3 w-3" aria-hidden="true" />
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {msg.follow_ups.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5 border-t border-[#E3E6E8] pt-3">
                        {msg.follow_ups.map((fu) => (
                          <button
                            key={fu}
                            type="button"
                            onClick={() => handleSend(fu)}
                            className="rounded-full border border-[#E3E6E8] bg-white px-2.5 py-1 text-xs text-[#687078] hover:border-[#285C48] hover:text-[#202124]"
                          >
                            {fu}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}

            {streaming && (
              <div className="rounded-lg border border-[#E3E6E8] bg-white p-4">
                <div className="mb-2 flex items-center gap-2 text-xs font-medium text-[#285C48]">
                  <span>{activeTool ? `Running ${activeTool}...` : "Generating response..."}</span>
                </div>
                {streamTraces.length > 0 && (
                  <ul className="mb-3 space-y-1 rounded border border-[#E3E6E8] bg-[#F8F9FA] p-2.5 text-[11px]">
                    {streamTraces.map((tr, i) => (
                      <li key={i} className="flex items-center gap-1.5 text-[#202124]">
                        <CheckCircle2 className="h-3 w-3 text-[#285C48]" aria-hidden="true" />
                        <code className="font-mono font-semibold">{tr.tool_name}</code>
                        <span className="text-[#687078]">— {tr.summary}</span>
                      </li>
                    ))}
                  </ul>
                )}
                <div className="whitespace-pre-wrap text-sm text-[#202124]">{streamText}</div>
              </div>
            )}

            {errorMsg && (
              <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                {errorMsg}
              </div>
            )}
          </div>
        </div>

        {/* Input Composer */}
        <div className="border-t border-[#E3E6E8] bg-white p-3">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="mx-auto flex max-w-3xl items-end gap-2"
          >
            <label htmlFor="assistant-input" className="visually-hidden">
              Ask Career Assistant
            </label>
            <textarea
              id="assistant-input"
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder="Ask about jobs, missing skills, job comparisons, or preferences to remember..."
              className="flex-1 resize-y rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-3 py-2 text-sm text-[#202124] placeholder:text-[#687078] focus:bg-white"
            />
            {streaming ? (
              <button
                type="button"
                onClick={() => abortRef.current?.abort()}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#E3E6E8] bg-white px-3.5 py-2 text-xs font-medium text-[#202124] hover:bg-[#F5F6F7]"
              >
                <Square className="h-3.5 w-3.5" aria-hidden="true" />
                Stop
              </button>
            ) : (
              <button
                type="submit"
                disabled={!input.trim()}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#285C48] px-4 py-2 text-xs font-medium text-white hover:bg-[#204A3B] disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
                Send
              </button>
            )}
          </form>
        </div>
      </div>

      {/* Referenced Job Quick Drawer */}
      {previewJob && (
        <aside
          aria-label="Referenced job detail"
          className="w-full shrink-0 overflow-y-auto border-t border-[#E3E6E8] bg-white p-4 lg:w-80 lg:border-l lg:border-t-0"
        >
          <div className="mb-3 flex items-center justify-between">
            <span className="font-mono text-xs text-[#687078]">Job #{previewJob.id}</span>
            <button
              type="button"
              onClick={() => setPreviewJob(null)}
              className="text-xs text-[#687078] hover:text-[#202124]"
            >
              Close
            </button>
          </div>
          <h2 className="text-sm font-semibold text-[#202124]">{previewJob.title}</h2>
          <p className="mt-0.5 text-xs text-[#687078]">
            {previewJob.company.name} · {previewJob.location} ({previewJob.work_mode})
          </p>
          {previewJob.explanation && (
            <p className="mt-3 rounded border border-[#E3E6E8] bg-[#F8F9FA] p-2.5 text-xs text-[#202124]">
              {previewJob.explanation}
            </p>
          )}
          <div className="mt-3">
            <h3 className="text-[11px] font-semibold uppercase text-[#687078]">Matched</h3>
            <div className="mt-1 flex flex-wrap gap-1">
              {previewJob.matched_skills.map((s) => (
                <span key={s} className="rounded bg-[#285C48]/10 px-1.5 py-0.5 text-[11px] text-[#204A3B]">
                  {s}
                </span>
              ))}
            </div>
          </div>
          <div className="mt-3">
            <h3 className="text-[11px] font-semibold uppercase text-[#687078]">Missing</h3>
            <div className="mt-1 flex flex-wrap gap-1">
              {previewJob.missing_skills.map((s) => (
                <span key={s} className="rounded bg-[#F5F6F7] px-1.5 py-0.5 text-[11px] text-[#687078]">
                  {s}
                </span>
              ))}
            </div>
          </div>
          <p className="mt-3 text-xs leading-relaxed text-[#202124]">{previewJob.description}</p>
        </aside>
      )}
    </div>
  );
}
