import logging

from fastapi import APIRouter
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import License, LicenseStatus, Service
from app.schemas import AccessCheckOut

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/access", tags=["access"])


def _evaluate_access(code: str, current_user_id: int, db: DbSession) -> AccessCheckOut:
    service = db.scalar(select(Service).where(Service.code == code))
    if service is None:
        return AccessCheckOut(service_code=code, allowed=False, reason="Service not found")
    if not service.is_active:
        return AccessCheckOut(service_code=code, allowed=False, reason="Service is disabled")

    license_ = db.scalar(
        select(License).where(
            License.user_id == current_user_id,
            License.service_id == service.id,
        )
    )
    if license_ is None:
        return AccessCheckOut(service_code=code, allowed=False, reason="No license for this service")
    if license_.status == LicenseStatus.REVOKED:
        return AccessCheckOut(service_code=code, allowed=False, reason="License has been revoked")
    if not license_.is_currently_active():
        return AccessCheckOut(service_code=code, allowed=False, reason="License is expired")

    return AccessCheckOut(service_code=code, allowed=True, reason="Active license")


@router.get("/check/{service_code}", response_model=AccessCheckOut)
def check_access(service_code: str, current_user: CurrentUser, db: DbSession) -> AccessCheckOut:
    result = _evaluate_access(service_code.upper(), current_user.id, db)
    if not result.allowed:
        logger.info(
            "Access denied: user=%s service=%s reason=%s",
            current_user.email,
            result.service_code,
            result.reason,
        )
    return result
