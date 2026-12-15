"""Authentication, registration, and user schemas (Multi-Company §4.1–§4.2)."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.enums import AccountStatus, Role

COMPANY_NAME_RE = re.compile(r"^[A-Za-z0-9 .,&\-_'()]+$")
RESERVED_COMPANY_NAMES = {
    "admin",
    "administrator",
    "root",
    "payguard",
    "support",
    "payguard demo",
}


def normalize_company_name(value: str) -> str:
    return " ".join(value.strip().split())


class LoginRequest(BaseModel):
    username: str | None = Field(default=None, min_length=2, max_length=254)
    email: str | None = Field(default=None, min_length=2, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False

    @model_validator(mode="after")
    def _ensure_identifier(self) -> LoginRequest:
        raw = self.username if self.username is not None else self.email
        if raw is None or not raw.strip():
            raise ValueError("Company name or username is required.")
        self.username = normalize_company_name(raw)
        if self.email is not None:
            self.email = self.email.strip().lower()
        return self


class RegisterRequest(BaseModel):
    company_name: str = Field(..., min_length=3, max_length=60)
    password: str = Field(..., min_length=10, max_length=72)
    confirm_password: str = Field(..., min_length=1, max_length=72)

    @field_validator("company_name")
    @classmethod
    def _validate_company_name(cls, v: str) -> str:
        cleaned = normalize_company_name(v)
        if len(cleaned) < 3 or len(cleaned) > 60:
            raise ValueError("Company name must be between 3 and 60 characters.")
        if not COMPANY_NAME_RE.match(cleaned):
            raise ValueError(
                "Company name may only include letters, numbers, spaces, and . , & - _ ' ( )."
            )
        if cleaned.lower() in RESERVED_COMPANY_NAMES:
            raise ValueError("That company name is reserved.")
        return cleaned

    @model_validator(mode="after")
    def _validate_passwords(self) -> RegisterRequest:
        if len(self.password.encode("utf-8")) > 72:
            raise ValueError("Password exceeds maximum 72-byte length.")
        if self.company_name.lower() in self.password.lower():
            raise ValueError("Password must not contain your company name.")
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class UserPublic(BaseModel):
    id: str
    full_name: str
    username: str
    email: str | None = None
    company_id: str | None = None
    company_name: str | None = None
    role: Role
    status: AccountStatus = AccountStatus.ACTIVE
    is_demo: bool = False
    is_active: bool = True
    must_change_password: bool = False
    notification_prefs: dict[str, bool] = Field(default_factory=dict)
    last_login_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic


class MeResponse(BaseModel):
    user: UserPublic
    permissions: list[str]
    data_sources_present: list[str]
    contains_simulated_data: bool
    last_data_updated_at: str | None = None
    simulator_state: dict[str, Any]


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=8, max_length=72)


class UserCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    role: Role
    temporary_password: str = Field(..., min_length=8, max_length=72)
    must_change_password: bool = True
    is_active: bool = True

    @field_validator("email")
    @classmethod
    def _norm_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Role | None = None
    is_active: bool | None = None
    temporary_password: str | None = Field(default=None, min_length=8, max_length=72)
    must_change_password: bool | None = None


class UsersListResponse(BaseModel):
    items: list[UserPublic]
    page: int
    page_size: int
    total: int
    total_pages: int
