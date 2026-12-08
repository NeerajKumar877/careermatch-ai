from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    title: str = Field(default="New Career Search", min_length=1, max_length=240)


class ConversationRead(BaseModel):
    id: int
    title: str
    summary: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ToolTraceItem(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    summary: str
    status: str = "success"
    latency_ms: float = 0.0


class MessageRead(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    referenced_job_ids: list[int] = Field(default_factory=list)
    tool_trace: list[ToolTraceItem] = Field(default_factory=list)
    follow_ups: list[str] = Field(default_factory=list)
    provider_label: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    use_deterministic_fallback: bool = False


class MemoryRead(BaseModel):
    id: int
    category: str
    content: str
    source_type: Literal["user_stated", "inferred"] | str
    confidence: float
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MemoryCreate(BaseModel):
    category: str = Field(default="preference", max_length=64)
    content: str = Field(min_length=2, max_length=1000)
    source_type: Literal["user_stated", "inferred"] = "user_stated"
