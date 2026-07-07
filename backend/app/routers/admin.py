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
def grant_license(payload: GrantLicenseRequest, _: AdminUser, db: DbSession) -> License:
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    service = db.get(Service, payload.service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")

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
        return existing

    license_ = License(
        user_id=payload.user_id,
        service_id=payload.service_id,
        status=LicenseStatus.ACTIVE,
        expires_at=payload.expires_at,
    )
    db.add(license_)
    db.commit()
    db.refresh(license_)
    return license_


@router.post("/licenses/revoke", response_model=AdminLicenseOut)
def revoke_license(payload: RevokeLicenseRequest, _: AdminUser, db: DbSession) -> License:
    license_ = db.get(License, payload.license_id)
    if license_ is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="License not found")

    license_.status = LicenseStatus.REVOKED
    db.commit()
    db.refresh(license_)
    return license_
