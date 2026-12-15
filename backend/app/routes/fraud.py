"""Fraud prediction and alert queue routes (§6.3 & §6.4.2)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.responses import Response
from pymongo import DESCENDING
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.security.rate_limit import client_ip
from app.security.tenant import TenantScope, get_tenant_scope
from app.services import fraud_service
from app.utils.filters import reject_nosql_operators
from app.utils.serialization import serialize_doc

router = APIRouter(prefix="/fraud", tags=["fraud"])


@router.post("/predict")
def predict_fraud(
    request: Request,
    payload: dict[str, Any] = Body(...),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("fraud:predict")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    reject_nosql_operators(payload)
    return fraud_service.score_transaction_by_id(
        db,
        transaction_id=str(payload["transaction_id"]),
        model_id=payload.get("model_id") or "active",
        force=bool(payload.get("force", False)),
        create_alert=bool(payload.get("create_alert", True)),
        eval_split="live",
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
        company_id=scope.company_id,
    )


@router.get("/alerts")
def list_alerts(
    severity: list[str] | None = Query(default=None),
    model: str | None = Query(default=None),
    status: list[str] | None = Query(default=None),
    alert_source: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("fraud:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return fraud_service.list_alerts(
        db,
        company_id=scope.company_id,
        severity=severity,
        model=model,
        status=status,
        alert_source=alert_source,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/alerts/export")
def export_alerts(
    severity: list[str] | None = Query(default=None),
    model: str | None = Query(default=None),
    status: list[str] | None = Query(default=None),
    alert_source: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    search: str | None = Query(default=None),
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("fraud:read")),
    db: Database = Depends(get_db),
) -> Response:
    csv_text = fraud_service.export_alerts_csv(
        db,
        company_id=scope.company_id,
        severity=severity,
        model=model,
        status=status,
        alert_source=alert_source,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="payguard-fraud-alerts.csv"'},
    )


@router.get("/alerts/{alert_id}")
def get_alert(
    alert_id: str,
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("fraud:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return fraud_service.get_alert_detail(db, alert_id, company_id=scope.company_id)


@router.get("/predictions")
def list_predictions(
    transaction_id: str | None = Query(default=None),
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("fraud:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    filt: dict[str, Any] = {"transaction_id": transaction_id} if transaction_id else {}
    if scope.company_id:
        filt = {"company_id": scope.company_id, **filt} if filt else {"company_id": scope.company_id}
    items = [serialize_doc(doc) for doc in db["fraud_predictions"].find(filt).sort("predicted_at", DESCENDING).limit(100)]
    return {"items": items, "total": db["fraud_predictions"].count_documents(filt)}
