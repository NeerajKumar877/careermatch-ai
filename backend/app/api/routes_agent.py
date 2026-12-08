from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.orchestrator import format_sse_event, run_agent_turn
from app.api.deps import get_current_user
from app.core.database import get_db
from app.memory.service import (
    add_user_memory,
    delete_user_memory,
    get_user_memories,
    reset_user_memories,
)
from app.models.agent import Conversation, Message
from app.models.user import User
from app.schemas.agent import (
    ChatMessageCreate,
    ConversationCreate,
    ConversationRead,
    MemoryCreate,
    MemoryRead,
    MessageRead,
)

router = APIRouter(prefix="/api/v1", tags=["assistant-and-memory"])


@router.get("/conversations", response_model=list[ConversationRead])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    ).all()
    return [ConversationRead.model_validate(c) for c in rows]


@router.post("/conversations", response_model=ConversationRead, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = Conversation(user_id=current_user.id, title=payload.title.strip())
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationRead.model_validate(conv)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageRead])
def list_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    msgs = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.id.asc())
    ).all()
    return [MessageRead.model_validate(m) for m in msgs]


@router.post("/conversations/{conversation_id}/messages")
def send_message_endpoint(
    conversation_id: int,
    payload: ChatMessageCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    if conv.title == "New Career Search":
        conv.title = payload.content.strip()[:72]
        db.commit()

    accept = request.headers.get("accept", "")
    if "text/event-stream" in accept:
        def event_stream():
            try:
                for event in run_agent_turn(
                    db,
                    user_id=current_user.id,
                    conversation_id=conversation_id,
                    user_message=payload.content,
                    use_deterministic_fallback=payload.use_deterministic_fallback,
                ):
                    yield format_sse_event(event)
            except Exception as exc:
                yield format_sse_event({"type": "error", "message": str(exc)})

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # Non-streaming JSON mode (helpful for tests & clients)
    done_event: dict = {}
    for event in run_agent_turn(
        db,
        user_id=current_user.id,
        conversation_id=conversation_id,
        user_message=payload.content,
        use_deterministic_fallback=payload.use_deterministic_fallback,
    ):
        if event.get("type") == "done":
            done_event = event
    msg = db.scalar(select(Message).where(Message.id == done_event.get("message_id")))
    if msg is None:
        raise HTTPException(status_code=500, detail="Assistant failed to produce a message.")
    return MessageRead.model_validate(msg)


@router.get("/memory", response_model=list[MemoryRead])
def list_memory(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return [MemoryRead.model_validate(m) for m in get_user_memories(db, current_user.id, limit=100)]


@router.post("/memory", response_model=MemoryRead, status_code=status.HTTP_201_CREATED)
def create_memory(
    payload: MemoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    mem = add_user_memory(
        db,
        user_id=current_user.id,
        category=payload.category,
        content=payload.content,
        source_type=payload.source_type,
    )
    return MemoryRead.model_validate(mem)


@router.delete("/memory/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_memory(
    memory_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = delete_user_memory(db, user_id=current_user.id, memory_id=memory_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")


@router.delete("/memory", status_code=status.HTTP_200_OK)
def reset_memory(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = reset_user_memories(db, user_id=current_user.id)
    return {"deleted_count": count}
