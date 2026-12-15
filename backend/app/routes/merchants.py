"""Merchant routes delegating to analytics_service (§6.5.4)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.services import analytics_service
from app.utils.filters import CommonFilters, get_common_filters, get_date_range_filters

router = APIRouter(prefix="/merchants", tags=["merchants"])


@router.get("")
def merchants(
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


@router.get("/{merchant_id}")
def merchant_detail(
    merchant_id: str,
    filters: CommonFilters = Depends(get_date_range_filters),
    _current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_merchant_detail(db, merchant_id, filters)
