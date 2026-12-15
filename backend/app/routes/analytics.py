"""Analytics routes: overview, failures, customers, merchants, fraud (§6.3 & §6.5)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.security.tenant import TenantScope, get_tenant_scope
from app.services import analytics_service
from app.utils.errors import ValidationAppError
from app.utils.filters import CommonFilters, get_common_filters, get_date_range_filters

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/history")
def history(
    year: int = Query(default=0, ge=2000, le=2100),
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_monthly_history(db, company_id=scope.company_id, year=year or None)


@router.get("/overview")
def overview(
    filters: CommonFilters = Depends(get_common_filters),
    current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_overview_analytics(db, filters, current_user)


@router.get("/failures")
def failures(
    failure_reason: str | None = Query(default=None),
    heatmap_by: str = Query(default="hour"),
    filters: CommonFilters = Depends(get_common_filters),
    _current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if heatmap_by not in ("hour", "day_hour"):
        raise ValidationAppError(
            "heatmap_by must be 'hour' or 'day_hour'.",
            [{"field": "heatmap_by", "message": "Allowed: hour, day_hour"}],
        )
    return analytics_service.get_failure_analytics(
        db,
        filters,
        failure_reason=failure_reason,
        heatmap_by=heatmap_by,
    )


@router.get("/customers")
def analytics_customers(
    search: str | None = Query(default=None),
    sort: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    filters: CommonFilters = Depends(get_common_filters),
    _current_user: dict[str, Any] = Depends(require_permission("customers:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_customer_analytics(
        db,
        filters,
        search=search,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/customers/{customer_id}")
def analytics_customer_profile(
    customer_id: str,
    filters: CommonFilters = Depends(get_common_filters),
    _current_user: dict[str, Any] = Depends(require_permission("customers:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_customer_profile(db, customer_id, filters)


@router.get("/merchants")
def analytics_merchants(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    elevated_only: bool = Query(default=False),
    sort: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    filters: CommonFilters = Depends(get_common_filters),
    _current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_merchant_analytics(
        db,
        filters,
        search=search,
        category=category,
        elevated_only=elevated_only,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/merchants/{merchant_id}")
def analytics_merchant_detail(
    merchant_id: str,
    filters: CommonFilters = Depends(get_date_range_filters),
    _current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_merchant_detail(db, merchant_id, filters)


@router.get("/fraud")
def analytics_fraud(
    filters: CommonFilters = Depends(get_common_filters),
    _current_user: dict[str, Any] = Depends(require_permission("fraud:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_fraud_analytics(db, filters)
