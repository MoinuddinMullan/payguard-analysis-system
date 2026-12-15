"""Investigation Center routes (§6.3 & §6.4.3)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request, status
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.security.rate_limit import client_ip
from app.security.tenant import TenantScope, get_tenant_scope
from app.services import investigation_service
from app.utils.filters import reject_nosql_operators

router = APIRouter(prefix="/investigations", tags=["investigations"])


@router.get("")
def list_cases(
    view: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
    assignee: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("cases:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return investigation_service.list_cases(
        db,
        company_id=scope.company_id,
        view=view,
        status=status_filter,
        priority=priority,
        assignee=assignee,
        search=search,
        current_user=current_user,
        page=page,
        page_size=page_size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_case(
    payload: dict[str, Any] = Body(...),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("cases:write")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    reject_nosql_operators(payload)
    return investigation_service.create_case(
        db,
        company_id=scope.company_id,
        alert_id=payload.get("alert_id"),
        transaction_id=payload.get("transaction_id"),
        priority=payload.get("priority"),
        assigned_analyst_id=payload.get("assigned_analyst_id"),
        actor=current_user,
    )


@router.get("/{case_id}")
def get_case(
    case_id: str,
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("cases:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return investigation_service.get_case_detail(db, case_id, company_id=scope.company_id)


@router.patch("/{case_id}")
def update_case(
    case_id: str,
    request: Request,
    payload: dict[str, Any] = Body(...),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("cases:write")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    reject_nosql_operators(payload)
    return investigation_service.update_case(
        db,
        company_id=scope.company_id,
        case_id=case_id,
        payload=payload,
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{case_id}/notes")
def add_note(
    case_id: str,
    request: Request,
    payload: dict[str, Any] = Body(...),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("cases:write")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    reject_nosql_operators(payload)
    return investigation_service.add_case_note(
        db,
        company_id=scope.company_id,
        case_id=case_id,
        note_text=str(payload.get("note") or ""),
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
