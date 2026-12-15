"""Reports generation and CSV/PDF download routes (§6.3 & §6.6)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.responses import Response
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.security.rate_limit import client_ip
from app.security.tenant import TenantScope, get_tenant_scope
from app.services import report_service
from app.utils.filters import reject_nosql_operators

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def list_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("reports:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return report_service.list_reports(db, page=page, page_size=page_size, company_id=scope.company_id)


@router.post("")
def generate_report(
    request: Request,
    payload: dict[str, Any] = Body(...),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("reports:generate")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    reject_nosql_operators(payload)
    return report_service.generate_report(
        db,
        company_id=scope.company_id,
        report_type=str(payload.get("report_type") or "DAILY_TRANSACTION_SUMMARY"),
        title=payload.get("title"),
        date_range=payload.get("date_range"),
        filters_in=payload.get("filters"),
        current_user=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/{report_id}")
def get_report(
    report_id: str,
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("reports:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return report_service.get_report(db, report_id, company_id=scope.company_id)


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    request: Request,
    format: str = Query(default="csv"),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("reports:read")),
    db: Database = Depends(get_db),
) -> Response:
    content, media_type, filename = report_service.download_report_bytes(
        db,
        report_id=report_id,
        fmt=format,
        current_user=current_user,
        company_id=scope.company_id,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{report_id}/export/csv")
def export_report_csv_alias(
    report_id: str,
    request: Request,
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("reports:read")),
    db: Database = Depends(get_db),
) -> Response:
    content, media_type, filename = report_service.download_report_bytes(
        db,
        report_id=report_id,
        fmt="csv",
        current_user=current_user,
        company_id=scope.company_id,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
