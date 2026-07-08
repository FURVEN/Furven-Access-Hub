import logging
import time
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.models import User, UserRole
from app.schemas import LoginRequest, MessageOut, RegisterRequest, UserOut
from app.security import create_access_token, dummy_verify, hash_password, verify_password

logger = logging.getLogger(__name__)

settings = get_settings()

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Minimal in-memory brute-force guard: per (client IP, email), only failed
# attempts count, and any success clears the slate. Resets on restart and is
# per-process — replace with a shared store if this ever runs multi-worker.
_FAILED_WINDOW_SECONDS = 300
_MAX_FAILED_ATTEMPTS = 5
# Sweep fully-expired keys once the map grows past this, so an attacker
# rotating IPs/emails cannot grow it without bound.
_SWEEP_THRESHOLD = 10_000
_failed_logins: defaultdict[str, list[float]] = defaultdict(list)


def _throttle_key(request: Request, email: str) -> str:
    client_ip = request.client.host if request.client else "unknown"
    return f"{client_ip}:{email}"


def _is_throttled(key: str) -> bool:
    attempts = _failed_logins.get(key)
    if not attempts:
        return False
    now = time.monotonic()
    attempts[:] = [t for t in attempts if now - t < _FAILED_WINDOW_SECONDS]
    if not attempts:
        del _failed_logins[key]
        return False
    return len(attempts) >= _MAX_FAILED_ATTEMPTS


def _record_failure(key: str) -> None:
    now = time.monotonic()
    if len(_failed_logins) >= _SWEEP_THRESHOLD:
        expired = [
            k
            for k, ts in _failed_logins.items()
            if all(now - t >= _FAILED_WINDOW_SECONDS for t in ts)
        ]
        for k in expired:
            del _failed_logins[k]
    _failed_logins[key].append(now)


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.jwt_expires_minutes * 60,
        path="/",
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response, db: DbSession) -> User:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=UserRole.USER,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("New account registered: %s (id=%s)", user.email, user.id)

    _set_auth_cookie(response, create_access_token(user.id))
    return user


@router.post("/login", response_model=UserOut)
def login(payload: LoginRequest, request: Request, response: Response, db: DbSession) -> User:
    email = payload.email.lower()
    client_ip = request.client.host if request.client else "unknown"
    key = _throttle_key(request, email)
    if _is_throttled(key):
        logger.warning("Login throttled: email=%s ip=%s", email, client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again in a few minutes.",
        )

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        dummy_verify()
    if user is None or not verify_password(payload.password, user.hashed_password):
        _record_failure(key)
        logger.warning("Failed login attempt: email=%s ip=%s", email, client_ip)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        logger.warning("Login rejected for deactivated account: email=%s ip=%s", email, client_ip)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    _failed_logins.pop(key, None)
    logger.info("Login: email=%s role=%s", user.email, user.role.value)
    _set_auth_cookie(response, create_access_token(user.id))
    return user


@router.post("/logout", response_model=MessageOut)
def logout(response: Response) -> MessageOut:
    response.delete_cookie(
        key=settings.cookie_name,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
    return MessageOut(message="Logged out")


@router.get("/me", response_model=UserOut)
def get_me(current_user: CurrentUser) -> User:
    return current_user
