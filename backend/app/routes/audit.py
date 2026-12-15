"""Append-only audit log read route (Master Prompt §6.3 & §6.7)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.settings import AuditLogListResponse
from app.security.permissions import has_permission, require_any_permission
from app.security.tenant import TenantScope, get_tenant_scope
from app.services import audit_service

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
def get_audit_logs(
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_any_permission("audit:read_all", "audit:read_own")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    actor_filter = None if has_permission(current_user, "audit:read_all") else current_user["id"]
    return audit_service.list_audit_logs(
        db,
        actor_user_id_filter=actor_filter,
        action=action,
        entity_type=entity_type,
        company_id_filter=scope.company_id,
        page=page,
        page_size=page_size,
    )
