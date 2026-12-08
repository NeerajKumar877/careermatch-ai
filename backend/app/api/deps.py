from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import decode_access_token
from app.ingestion.pipeline import seed_demo_user
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    settings = get_settings()
    if credentials is not None:
        try:
            payload = decode_access_token(credentials.credentials)
            user_id = int(payload["sub"])
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
            )
        user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authenticated user account not found or inactive.",
            )
        return user

    if settings.demo_mode:
        return seed_demo_user(db)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
    )


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    settings = get_settings()
    if credentials is not None:
        try:
            payload = decode_access_token(credentials.credentials)
            user_id = int(payload["sub"])
            return db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
        except Exception:
            return None
    if settings.demo_mode:
        return seed_demo_user(db)
    return None


def require_admin_or_demo(user: User = Depends(get_current_user)) -> User:
    settings = get_settings()
    if user.role == "admin" or (settings.demo_mode and user.is_demo):
        return user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Administrator privileges required for this developer operation.",
    )
