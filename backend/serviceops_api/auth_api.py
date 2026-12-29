from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from serviceops_api.config import settings
from serviceops_api.db.models import AuditEvent, User, UserRole, UserSession
from serviceops_api.db.session import get_db
from serviceops_api.security import (
    audit,
    create_session,
    current_user,
    digest,
    hash_password,
    require_csrf,
    require_roles,
    revoke_session,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool


class RoleUpdate(BaseModel):
    role: UserRole


class SessionResponse(BaseModel):
    id: str
    created_at: str
    last_seen_at: str
    expires_at: str
    revoked_at: str | None
    current: bool


def _cookie(response: Response, token: str, csrf: str) -> None:
    secure = settings.app_env == "production"
    response.set_cookie(
        settings.session_cookie_name,
        token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf,
        httponly=False,
        secure=secure,
        samesite="lax",
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )


@router.post("/register", response_model=UserResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> User:
    email = str(payload.email).lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    existing = db.scalar(select(User.id))
    role = UserRole.ADMINISTRATOR.value if existing is None else UserRole.READ_ONLY_ANALYST.value
    user = User(
        id=f"user-{uuid4().hex}",
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=role,
    )
    db.add(user)
    audit(
        db,
        actor=None,
        action="user.registered",
        resource_type="user",
        resource_id=user.id,
        request=request,
        details={"role": role},
    )
    db.commit()
    return user


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)
) -> User:
    user = db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        audit(
            db,
            actor=None,
            action="auth.login_failed",
            resource_type="user",
            resource_id=None,
            request=request,
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token, csrf, _ = create_session(db, user)
    audit(
        db,
        actor=user,
        action="auth.login",
        resource_type="session",
        resource_id=None,
        request=request,
    )
    db.commit()
    _cookie(response, token, csrf)
    return user


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user),
) -> Response:
    require_csrf(request, db, user)
    revoke_session(db, request)
    audit(
        db,
        actor=user,
        action="auth.logout",
        resource_type="session",
        resource_id=None,
        request=request,
    )
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    response.status_code = 204
    return response


@router.get("/me", response_model=UserResponse)
def me(user: User | None = Depends(current_user)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


@router.get("/sessions", response_model=list[SessionResponse])
def sessions(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user),
) -> list[dict]:
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    current_hash = digest(request.cookies.get(settings.session_cookie_name, ""))
    return [
        {
            "id": session.id,
            "created_at": session.created_at.isoformat(),
            "last_seen_at": session.last_seen_at.isoformat(),
            "expires_at": session.expires_at.isoformat(),
            "revoked_at": session.revoked_at.isoformat() if session.revoked_at else None,
            "current": session.token_hash == current_hash,
        }
        for session in db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user.id)
            .order_by(UserSession.created_at.desc())
        )
    ]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_user_session(
    session_id: str,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User | None = Depends(current_user),
) -> Response:
    require_csrf(request, db, user)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    session = db.scalar(
        select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id)
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    session.revoked_at = datetime.now(UTC)
    audit(
        db,
        actor=user,
        action="auth.session_revoked",
        resource_type="session",
        resource_id=session.id,
        request=request,
    )
    db.commit()
    response.status_code = 204
    return response


@router.get("/users", response_model=list[UserResponse])
def users(
    db: Session = Depends(get_db), _: User | None = Depends(require_roles(UserRole.ADMINISTRATOR))
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at.desc())))


@router.patch("/users/{user_id}/role", response_model=UserResponse)
def update_role(
    user_id: str,
    payload: RoleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(require_roles(UserRole.ADMINISTRATOR)),
) -> User:
    require_csrf(request, db, actor)
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.role = payload.role.value
    audit(
        db,
        actor=actor,
        action="user.role_changed",
        resource_type="user",
        resource_id=user.id,
        request=request,
        details={"role": payload.role.value},
    )
    db.commit()
    return user


@router.get("/audit")
def audit_events(
    db: Session = Depends(get_db),
    _: User | None = Depends(require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)),
) -> list[dict]:
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(100)).all()
    return [
        {
            "id": row.id,
            "actor_user_id": row.actor_user_id,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "request_id": row.request_id,
            "created_at": row.created_at,
        }
        for row in rows
    ]
