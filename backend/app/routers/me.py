from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.deps import CurrentUser, DbSession
from app.models import License, Service
from app.schemas import LicenseDetailOut, ServiceOut

router = APIRouter(prefix="/api/me", tags=["me"])


@router.get("/services", response_model=list[ServiceOut])
def my_services(current_user: CurrentUser, db: DbSession) -> list[Service]:
    """Services the current user can access right now (ACTIVE, unexpired license)."""
    licenses = db.scalars(
        select(License)
        .options(joinedload(License.service))
        .where(License.user_id == current_user.id)
    ).all()
    return [
        lic.service
        for lic in licenses
        if lic.is_currently_active() and lic.service.is_active
    ]


@router.get("/licenses", response_model=list[LicenseDetailOut])
def my_licenses(current_user: CurrentUser, db: DbSession) -> list[License]:
    """All licenses belonging to the current user, regardless of status."""
    return list(
        db.scalars(
            select(License)
            .options(joinedload(License.service))
            .where(License.user_id == current_user.id)
            .order_by(License.created_at.desc())
        ).all()
    )
