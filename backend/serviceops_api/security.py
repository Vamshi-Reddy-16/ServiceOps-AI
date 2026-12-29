from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from serviceops_api.config import settings
from serviceops_api.db.models import AuditEvent, User, UserRole, UserSession
from serviceops_api.db.session import get_db

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def audit(
    db: Session,
    *,
    actor: User | None,
    action: str,
    resource_type: str,
    resource_id: str | None,
    request: Request,
    details: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            id=f"audit-{uuid4().hex}",
            actor_user_id=actor.id if actor else None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=getattr(request.state, "request_id", None),
            ip_address=request.client.host if request.client else None,
            details=details or {},
        )
    )


def create_session(db: Session, user: User) -> tuple[str, str, datetime]:
    raw_token = secrets.token_urlsafe(48)
    raw_csrf = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(minutes=settings.session_ttl_minutes)
    db.add(
        UserSession(
            id=f"session-{uuid4().hex}",
            user_id=user.id,
            token_hash=digest(raw_token),
            csrf_token_hash=digest(raw_csrf),
            expires_at=expires,
            last_seen_at=datetime.now(UTC),
        )
    )
    return raw_token, raw_csrf, expires


def current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        if settings.security_enforced:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
            )
        return None
    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == digest(raw_token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(UTC),
        )
    )
    user = db.get(User, session.user_id) if session else None
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session"
        )
    session.last_seen_at = datetime.now(UTC)
    return user


def require_csrf(request: Request, db: Session, user: User | None) -> None:
    if not settings.security_enforced or request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    raw_token = request.cookies.get(settings.session_cookie_name)
    csrf = request.headers.get("X-CSRF-Token")
    if not raw_token or not csrf:
        raise HTTPException(status_code=403, detail="CSRF protection required")
    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == digest(raw_token), UserSession.revoked_at.is_(None)
        )
    )
    if not session or not secrets.compare_digest(session.csrf_token_hash, digest(csrf)):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")


def require_roles(*roles: UserRole):
    def dependency(
        user: User | None = Depends(current_user),
        db: Session = Depends(get_db),
        request: Request = None,
    ):
        if user is None and not settings.security_enforced:
            return None
        if user is None or user.role not in {role.value for role in roles}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
            )
        return user

    return dependency


def revoke_session(db: Session, request: Request) -> None:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if raw_token:
        db.execute(
            update(UserSession)
            .where(UserSession.token_hash == digest(raw_token), UserSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
