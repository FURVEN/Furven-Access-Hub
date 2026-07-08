from datetime import datetime, timezone
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, PlainSerializer

from app.models import LicenseStatus, UserRole


def _to_utc_iso(dt: datetime) -> str:
    """SQLite hands back naive datetimes; they are stored as UTC, so mark them
    as such — otherwise clients (e.g. JS `new Date`) interpret them as local time."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


UTCDateTime = Annotated[datetime, PlainSerializer(_to_utc_iso, return_type=str, when_used="json")]


# ---------- Auth ----------

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: UTCDateTime


# ---------- Services ----------

class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str
    route_path: str
    is_active: bool
    created_at: UTCDateTime


# ---------- Licenses ----------

class LicenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    service_id: int
    status: LicenseStatus
    starts_at: UTCDateTime
    expires_at: UTCDateTime | None
    created_at: UTCDateTime


class LicenseDetailOut(LicenseOut):
    service: ServiceOut


class AdminLicenseOut(LicenseOut):
    user: UserOut
    service: ServiceOut


class GrantLicenseRequest(BaseModel):
    user_id: int
    service_id: int
    expires_at: datetime | None = None


class RevokeLicenseRequest(BaseModel):
    license_id: int


# ---------- Access ----------

class AccessCheckOut(BaseModel):
    service_code: str
    allowed: bool
    reason: str


# ---------- Misc ----------

class MessageOut(BaseModel):
    message: str
