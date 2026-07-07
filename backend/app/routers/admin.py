import logging

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.deps import AdminUser, DbSession
from app.models import License, LicenseStatus, Service, User
from app.schemas import (
    AdminLicenseOut,
    GrantLicenseRequest,
    RevokeLicenseRequest,
    ServiceOut,
    UserOut,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
def list_users(_: AdminUser, db: DbSession) -> list[User]:
    return list(db.scalars(select(User).order_by(User.id)).all())


@router.get("/services", response_model=list[ServiceOut])
def list_services(_: AdminUser, db: DbSession) -> list[Service]:
    return list(db.scalars(select(Service).order_by(Service.id)).all())


@router.get("/licenses", response_model=list[AdminLicenseOut])
def list_licenses(_: AdminUser, db: DbSession) -> list[License]:
    return list(
        db.scalars(
            select(License)
            .options(joinedload(License.user), joinedload(License.service))
            .order_by(License.id)
        ).all()
    )


@router.post("/licenses/grant", response_model=AdminLicenseOut, status_code=status.HTTP_201_CREATED)
def grant_license(payload: GrantLicenseRequest, admin: AdminUser, db: DbSession) -> License:
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {payload.user_id} not found",
        )

    service = db.get(Service, payload.service_id)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service with id {payload.service_id} not found",
        )

    existing = db.scalar(
        select(License).where(
            License.user_id == payload.user_id,
            License.service_id == payload.service_id,
        )
    )
    if existing is not None:
        # Re-granting reactivates a revoked/expired license instead of duplicating it.
        existing.status = LicenseStatus.ACTIVE
        existing.expires_at = payload.expires_at
        db.commit()
        db.refresh(existing)
        license_ = existing
    else:
        license_ = License(
            user_id=payload.user_id,
            service_id=payload.service_id,
            status=LicenseStatus.ACTIVE,
            expires_at=payload.expires_at,
        )
        db.add(license_)
        db.commit()
        db.refresh(license_)

    logger.info(
        "License granted: admin=%s user=%s service=%s expires_at=%s%s",
        admin.email,
        user.email,
        service.code,
        payload.expires_at or "never",
        " (reactivated)" if existing is not None else "",
    )
    return license_


@router.post("/licenses/revoke", response_model=AdminLicenseOut)
def revoke_license(payload: RevokeLicenseRequest, admin: AdminUser, db: DbSession) -> License:
    license_ = db.get(License, payload.license_id)
    if license_ is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"License with id {payload.license_id} not found",
        )

    license_.status = LicenseStatus.REVOKED
    db.commit()
    db.refresh(license_)
    logger.info(
        "License revoked: admin=%s user=%s service=%s license_id=%s",
        admin.email,
        license_.user.email,
        license_.service.code,
        license_.id,
    )
    return license_
