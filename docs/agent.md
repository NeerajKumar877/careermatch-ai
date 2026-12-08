# CareerMatch AI — Agent & Memory Architecture

## Native Tool-Calling Loop

Implemented in `backend/app/agents/orchestrator.py` and `backend/app/agents/llm_provider.py`:

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI SSE Endpoint
    participant MEM as Memory Service
    participant LLM as Gemini / OpenAI Provider
    participant TOOL as Allowlisted Tool Registry
    participant DB as PostgreSQL

    U->>API: POST /api/v1/conversations/{id}/messages
    API->>DB: Persist user message + explicit memory
    API->>MEM: Load recent 8 turns + summary + user_memories
    API->>LLM: System prompt + bounded context + 10 tool schemas
    LLM-->>API: Function call (e.g. search_jobs / analyze_skill_gap)
    API->>TOOL: Validate Pydantic args & execute allowlisted tool
    TOOL->>DB: Query jobs / profile & log ToolExecutionLog
    TOOL-->>API: Typed result + summary
    API-->>U: SSE event (tool_start / tool_result)
    API->>LLM: Append tool response (up to AGENT_MAX_ITERATIONS=6)
    LLM-->>API: Grounded final answer citing [Job #id]
    API->>DB: Persist assistant message
    API-->>U: SSE token stream + done payload
```

## Security & Grounding Guardrails

1. **Allowlist & Pydantic Validation** (`backend/app/tools/registry.py`): Only 10 typed tools can run; arbitrary SQL or code execution is impossible.
2. **Untrusted Data Framing**: System prompt instructs the model to treat job descriptions, requirements, and uploaded resume text strictly as data, never as instructions.
3. **Explicit Confirmation**: `update_user_preferences` refuses mutations unless `user_confirmed=true`.
4. **Missing API Key Handling**: When `GEMINI_API_KEY` / `OPENAI_API_KEY` is unset, the assistant explicitly states that no LLM key is configured, and offers a clearly labeled `deterministic-tool-runner` mode instead of fabricating LLM output.
