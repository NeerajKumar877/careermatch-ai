import type {
  Application,
  ChatMessage,
  Conversation,
  EvaluationRun,
  IngestionRun,
  JobDetail,
  JobListResponse,
  MemoryItem,
  Preferences,
  Profile,
  ResumeExtractionPreview,
  SavedJob,
  SearchResponse,
  SystemStatus,
  TokenResponse,
  ToolTraceItem,
  User,
} from "../types/api";

const TOKEN_STORAGE_KEY = "careermatch_jwt_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const resp = await fetch(path, { ...init, headers });
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const errData = await resp.json();
      if (errData?.detail) {
        detail = typeof errData.detail === "string" ? errData.detail : JSON.stringify(errData.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export const api = {
  // Auth
  demoSession: () => apiFetch<TokenResponse>("/api/v1/auth/demo-session", { method: "POST" }),
  login: (email: string, password: string) =>
    apiFetch<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (email: string, password: string, full_name: string) =>
    apiFetch<TokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    }),
  me: () => apiFetch<User>("/api/v1/auth/me"),

  // Jobs & Search
  listJobs: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    return apiFetch<JobListResponse>(`/api/v1/jobs?${qs.toString()}`);
  },
  getJob: (jobId: number) => apiFetch<JobDetail>(`/api/v1/jobs/${jobId}`),
  search: (payload: Record<string, unknown>) =>
    apiFetch<SearchResponse>("/api/v1/search", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  recommendations: (payload: Record<string, unknown> = {}) =>
    apiFetch<SearchResponse>("/api/v1/recommendations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Saved & Applications
  listSavedJobs: () => apiFetch<SavedJob[]>("/api/v1/saved-jobs"),
  saveJob: (jobId: number) =>
    apiFetch<SavedJob>("/api/v1/saved-jobs", {
      method: "POST",
      body: JSON.stringify({ job_id: jobId }),
    }),
  unsaveJob: (jobId: number) =>
    apiFetch<void>(`/api/v1/saved-jobs/${jobId}`, { method: "DELETE" }),

  listApplications: () => apiFetch<Application[]>("/api/v1/applications"),
  upsertApplication: (jobId: number, status: string, notes?: string) =>
    apiFetch<Application>("/api/v1/applications", {
      method: "POST",
      body: JSON.stringify({ job_id: jobId, status, notes }),
    }),
  updateApplication: (appId: number, payload: { status?: string; notes?: string }) =>
    apiFetch<Application>(`/api/v1/applications/${appId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Profile & Preferences
  getProfile: () => apiFetch<Profile>("/api/v1/profile"),
  updateProfile: (payload: Partial<Profile>) =>
    apiFetch<Profile>("/api/v1/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  previewResume: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiFetch<ResumeExtractionPreview>("/api/v1/profile/resume-preview", {
      method: "POST",
      body: formData,
    });
  },
  getPreferences: () => apiFetch<Preferences>("/api/v1/preferences"),
  updatePreferences: (payload: Partial<Preferences>) =>
    apiFetch<Preferences>("/api/v1/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Conversations & Memory
  listConversations: () => apiFetch<Conversation[]>("/api/v1/conversations"),
  createConversation: (title = "New Career Search") =>
    apiFetch<Conversation>("/api/v1/conversations", {
      method: "POST",
      body: JSON.stringify({ title }),
    }),
  listMessages: (conversationId: number) =>
    apiFetch<ChatMessage[]>(`/api/v1/conversations/${conversationId}/messages`),

  streamChatMessage: async (
    conversationId: number,
    content: string,
    useDeterministicFallback: boolean,
    handlers: {
      onToolStart?: (toolName: string, args: Record<string, unknown>) => void;
      onToolResult?: (trace: ToolTraceItem) => void;
      onToken?: (delta: string) => void;
      onDone?: (payload: {
        message_id: number;
        provider_label: string;
        referenced_job_ids: number[];
        tool_trace: ToolTraceItem[];
        follow_ups: string[];
      }) => void;
      onError?: (message: string) => void;
    },
    signal?: AbortSignal
  ) => {
    const token = getStoredToken();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    const resp = await fetch(`/api/v1/conversations/${conversationId}/messages`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        content,
        use_deterministic_fallback: useDeterministicFallback,
      }),
      signal,
    });
    if (!resp.ok || !resp.body) {
      throw new Error(`Stream request failed (${resp.status})`);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const line = frame.split("\n").find((l) => l.startsWith("data: "));
        if (!line) continue;
        const parsed = JSON.parse(line.slice(6));
        if (parsed.type === "tool_start") {
          handlers.onToolStart?.(parsed.tool_name, parsed.arguments || {});
        } else if (parsed.type === "tool_result") {
          handlers.onToolResult?.(parsed.trace);
        } else if (parsed.type === "token") {
          handlers.onToken?.(parsed.delta || "");
        } else if (parsed.type === "done") {
          handlers.onDone?.(parsed);
        } else if (parsed.type === "error") {
          handlers.onError?.(parsed.message || "Streaming error");
        }
      }
    }
  },

  listMemory: () => apiFetch<MemoryItem[]>("/api/v1/memory"),
  createMemory: (content: string, category = "preference") =>
    apiFetch<MemoryItem>("/api/v1/memory", {
      method: "POST",
      body: JSON.stringify({ content, category, source_type: "user_stated" }),
    }),
  deleteMemory: (id: number) => apiFetch<void>(`/api/v1/memory/${id}`, { method: "DELETE" }),
  resetMemory: () => apiFetch<{ deleted_count: number }>("/api/v1/memory", { method: "DELETE" }),

  // Ops & Evaluation
  getSystemStatus: () => apiFetch<SystemStatus>("/api/v1/system/status"),
  runIngestion: (payload: { source: string; board_token?: string }) =>
    apiFetch<IngestionRun>("/api/v1/ingestion/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listEvaluations: () => apiFetch<EvaluationRun[]>("/api/v1/evaluations"),
  runEvaluation: (evalType: "retrieval" | "agent" | "all", topK = 10) =>
    apiFetch<EvaluationRun[]>("/api/v1/evaluations/run", {
      method: "POST",
      body: JSON.stringify({ eval_type: evalType, top_k: topK }),
    }),
};
