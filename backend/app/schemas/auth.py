"""Authentication and user schemas (Master Prompt §6.2–6.3 & Appendix C)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.enums import Role


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def _clean_email(cls, v: str) -> str:
        return v.strip().lower()


class UserPublic(BaseModel):
    id: str
    full_name: str
    email: str
    role: Role
    is_active: bool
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
