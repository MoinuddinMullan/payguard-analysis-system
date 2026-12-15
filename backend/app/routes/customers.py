"""Customer routes delegating to analytics_service (§6.5.3)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.services import analytics_service
from app.utils.filters import CommonFilters, get_common_filters

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("")
def customers(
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


@router.get("/{customer_id}")
def customer_profile(
    customer_id: str,
    filters: CommonFilters = Depends(get_common_filters),
    _current_user: dict[str, Any] = Depends(require_permission("customers:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return analytics_service.get_customer_profile(db, customer_id, filters)
