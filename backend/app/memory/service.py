from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent import Conversation, Message, UserMemory


def get_user_memories(db: Session, user_id: int, limit: int = 30) -> list[UserMemory]:
    stmt = (
        select(UserMemory)
        .where(UserMemory.user_id == user_id, UserMemory.is_active.is_(True))
        .order_by(UserMemory.updated_at.desc(), UserMemory.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def add_user_memory(
    db: Session,
    *,
    user_id: int,
    content: str,
    category: str = "preference",
    source_type: str = "user_stated",
    confidence: float = 1.0,
) -> UserMemory:
    cleaned = " ".join(content.strip().split())
    existing = db.scalar(
        select(UserMemory).where(
            UserMemory.user_id == user_id,
            UserMemory.is_active.is_(True),
            UserMemory.content == cleaned,
        )
    )
    if existing:
        return existing

    mem = UserMemory(
        user_id=user_id,
        category=category,
        content=cleaned,
        source_type=source_type,
        confidence=confidence,
        is_active=True,
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return mem


def delete_user_memory(db: Session, *, user_id: int, memory_id: int) -> bool:
    mem = db.scalar(
        select(UserMemory).where(UserMemory.id == memory_id, UserMemory.user_id == user_id)
    )
    if mem is None:
        return False
    db.delete(mem)
    db.commit()
    return True


def reset_user_memories(db: Session, *, user_id: int) -> int:
    rows = db.scalars(select(UserMemory).where(UserMemory.user_id == user_id)).all()
    count = len(rows)
    for r in rows:
        db.delete(r)
    db.commit()
    return count


def get_bounded_conversation_context(
    db: Session,
    *,
    conversation_id: int,
    user_id: int,
    max_recent_messages: int = 8,
) -> tuple[str | None, list[Message]]:
    conv = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    if conv is None:
        return None, []

    all_msgs = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.id.asc())
        ).all()
    )
    if len(all_msgs) > max_recent_messages:
        older = all_msgs[:-max_recent_messages]
        recent = all_msgs[-max_recent_messages:]
        summary_lines = [
            f"{m.role}: {m.content[:140]}" for m in older[-6:]
        ]
        conv.summary = "Earlier discussion: " + " | ".join(summary_lines)
        db.commit()
        return conv.summary, recent
    return conv.summary, all_msgs


def extract_explicit_remember_statement(user_message: str) -> str | None:
    """Detect explicit user instructions like 'Remember that I prefer startups...'."""
    match = re.search(
        r"\bremember(?:\s+that)?\s+(.+)",
        user_message.strip(),
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    fact = match.group(1).strip().rstrip(".")
    if len(fact) < 4 or len(fact) > 400:
        return None
    return fact + "."
