"""Admin-only user management routes (Master Prompt §6.3 & D-13)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.auth import UserCreateRequest, UserPublic, UsersListResponse, UserUpdateRequest
from app.security.permissions import require_permission
from app.security.rate_limit import client_ip
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=UsersListResponse)
def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _current_user: dict[str, Any] = Depends(require_permission("users:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return user_service.list_users(db, page=page, page_size=page_size)


@router.post("", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(require_permission("users:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return user_service.create_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        role=payload.role,
        temporary_password=payload.temporary_password,
        must_change_password=payload.must_change_password,
        is_active=payload.is_active,
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.patch("/{user_id}", response_model=UserPublic)
def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(require_permission("users:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return user_service.update_user(
        db,
        user_id=user_id,
        updates=payload.model_dump(exclude_unset=True),
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
