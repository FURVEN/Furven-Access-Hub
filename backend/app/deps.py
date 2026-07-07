import logging
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User, UserRole
from app.security import decode_access_token

logger = logging.getLogger(__name__)

settings = get_settings()


def get_current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    furven_access_token: Annotated[str | None, Cookie(alias=settings.cookie_name)] = None,
) -> User:
    if furven_access_token is None:
        logger.info("Unauthenticated request to %s", request.url.path)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated. Please log in.",
        )

    user_id = decode_access_token(furven_access_token)
    if user_id is None:
        logger.warning("Rejected invalid or expired token on %s", request.url.path)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or has expired. Please log in again.",
        )

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        logger.warning(
            "Rejected token for missing or deactivated user id=%s on %s",
            user_id,
            request.url.path,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account no longer exists or has been deactivated.",
        )
    return user


def require_admin(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    if current_user.role != UserRole.ADMIN:
        logger.warning(
            "Forbidden admin access: user=%s path=%s", current_user.email, request.url.path
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges are required for this action.",
        )
    return current_user


CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_admin)]
DbSession = Annotated[Session, Depends(get_db)]
