from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.core.config import get_settings
from app.core.logging import get_logger
from app.tools.registry import TOOL_REGISTRY

logger = get_logger(__name__)


@dataclass
class ToolCallRequest:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    provider_label: str = ""


class LLMProvider(Protocol):
    provider_label: str

    def generate(
        self,
        *,
        system_prompt: str,
        conversation_turns: list[dict[str, Any]],
    ) -> LLMResponse:
        ...


def _json_schema_for_tool(model_cls) -> dict[str, Any]:
    schema = model_cls.model_json_schema()
    schema.pop("title", None)
    return schema


class GeminiLLMProvider:
    def __init__(self, api_key: str, model: str, timeout_seconds: int = 30) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.provider_label = f"gemini:{model}"

    def generate(
        self,
        *,
        system_prompt: str,
        conversation_turns: list[dict[str, Any]],
    ) -> LLMResponse:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)
        declarations = []
        for name, spec in TOOL_REGISTRY.items():
            declarations.append(
                types.FunctionDeclaration(
                    name=name,
                    description=spec.description,
                    parameters=_json_schema_for_tool(spec.input_model),
                )
            )
        tools = [types.Tool(function_declarations=declarations)]

        contents: list[types.Content] = []
        for turn in conversation_turns:
            role = "user" if turn["role"] == "user" else "model"
            parts: list[types.Part] = []
            if turn.get("text"):
                parts.append(types.Part.from_text(text=turn["text"]))
            for tc in turn.get("tool_calls", []):
                parts.append(
                    types.Part.from_function_call(name=tc["name"], args=tc["arguments"])
                )
            for tr in turn.get("tool_results", []):
                parts.append(
                    types.Part.from_function_response(
                        name=tr["name"],
                        response={"result": tr["result"]},
                    )
                )
            if parts:
                contents.append(types.Content(role=role, parts=parts))

        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=tools,
            temperature=0.2,
        )

        last_err: Exception | None = None
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                )
                tool_calls: list[ToolCallRequest] = []
                text_parts: list[str] = []
                if response.candidates:
                    cand_content = response.candidates[0].content
                    if cand_content and cand_content.parts:
                        for idx, part in enumerate(cand_content.parts):
                            if getattr(part, "function_call", None):
                                fc = part.function_call
                                tool_calls.append(
                                    ToolCallRequest(
                                        id=f"gemini-call-{idx}",
                                        name=fc.name,
                                        arguments=dict(fc.args or {}),
                                    )
                                )
                            elif getattr(part, "text", None):
                                text_parts.append(part.text)
                return LLMResponse(
                    text="\n".join(text_parts).strip(),
                    tool_calls=tool_calls,
                    provider_label=self.provider_label,
                )
            except Exception as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(0.6 * (2**attempt))
        raise RuntimeError(f"Gemini provider error: {last_err}")


class OpenAILLMProvider:
    def __init__(self, api_key: str, model: str, timeout_seconds: int = 30) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.provider_label = f"openai:{model}"

    def generate(
        self,
        *,
        system_prompt: str,
        conversation_turns: list[dict[str, Any]],
    ) -> LLMResponse:
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, timeout=self.timeout_seconds)
        tools = [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": spec.description,
                    "parameters": _json_schema_for_tool(spec.input_model),
                },
            }
            for name, spec in TOOL_REGISTRY.items()
        ]

        messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for turn in conversation_turns:
            if turn.get("tool_calls"):
                messages.append(
                    {
                        "role": "assistant",
                        "content": turn.get("text") or None,
                        "tool_calls": [
                            {
                                "id": tc["id"],
                                "type": "function",
                                "function": {
                                    "name": tc["name"],
                                    "arguments": json.dumps(tc["arguments"]),
                                },
                            }
                            for tc in turn["tool_calls"]
                        ],
                    }
                )
            elif turn.get("tool_results"):
                for tr in turn["tool_results"]:
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tr["id"],
                            "content": json.dumps(tr["result"]),
                        }
                    )
            else:
                messages.append({"role": turn["role"], "content": turn.get("text", "")})

        last_err: Exception | None = None
        for attempt in range(3):
            try:
                resp = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=tools,
                    temperature=0.2,
                )
                msg = resp.choices[0].message
                tool_calls: list[ToolCallRequest] = []
                for tc in msg.tool_calls or []:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    tool_calls.append(
                        ToolCallRequest(
                            id=tc.id,
                            name=tc.function.name,
                            arguments=args,
                        )
                    )
                return LLMResponse(
                    text=(msg.content or "").strip(),
                    tool_calls=tool_calls,
                    provider_label=self.provider_label,
                )
            except Exception as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(0.6 * (2**attempt))
        raise RuntimeError(f"OpenAI provider error: {last_err}")


def get_configured_llm_provider() -> LLMProvider | None:
    settings = get_settings()
    if settings.llm_provider == "gemini" and settings.gemini_api_key.strip():
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key.strip(),
            model=settings.gemini_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    if settings.llm_provider == "openai" and settings.openai_api_key.strip():
        return OpenAILLMProvider(
            api_key=settings.openai_api_key.strip(),
            model=settings.openai_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    return None
