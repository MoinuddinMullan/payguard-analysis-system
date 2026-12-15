"""Admin company management routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.services.company_service import (
    company_detail,
    list_companies,
    platform_overview,
    reset_company_password,
    set_company_status,
)
from app.services.connection_service import disable_push_key, disconnect_gateway

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("/overview")
def overview(
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return platform_overview(db)


@router.get("")
def companies(
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return list_companies(db, search=search, status=status, page=page, page_size=page_size)


@router.get("/{company_id}")
def detail(
    company_id: str,
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return company_detail(db, company_id)


@router.post("/{company_id}/pause")
def pause(
    company_id: str,
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return set_company_status(db, company_id, True, current_user)


@router.post("/{company_id}/reactivate")
def reactivate(
    company_id: str,
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return set_company_status(db, company_id, False, current_user)


@router.post("/{company_id}/reset-password")
def reset_password(
    company_id: str,
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return reset_company_password(db, company_id, current_user)


@router.post("/{company_id}/gateway/disconnect")
def disconnect(
    company_id: str,
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return disconnect_gateway(db, company_id, current_user)


@router.post("/{company_id}/push-key/off")
def push_off(
    company_id: str,
    current_user: dict[str, Any] = Depends(require_permission("companies:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return disable_push_key(db, company_id, current_user)
