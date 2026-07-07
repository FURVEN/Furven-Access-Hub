from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import LicenseStatus, UserRole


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
    created_at: datetime


# ---------- Services ----------

class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str
    route_path: str
    is_active: bool
    created_at: datetime


# ---------- Licenses ----------

class LicenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    service_id: int
    status: LicenseStatus
    starts_at: datetime
    expires_at: datetime | None
    created_at: datetime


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
