"""Single tenant scoping authority and per-company PII anonymization (§6.1–§6.2)."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Query
from pymongo.database import Database

from app.schemas.enums import Role
from app.security.auth import get_current_user
from app.utils.errors import ForbiddenError


@dataclass(frozen=True)
class TenantScope:
    company_id: str | None
    is_admin: bool
    is_demo: bool = False


def resolve_tenant_scope(
    current_user: dict[str, Any],
    requested_company_id: str | None = None,
) -> TenantScope:
    """Resolve effective tenant scope. Companies are forced to their own company_id."""
    req = requested_company_id.strip() if requested_company_id and requested_company_id.strip() else None
    if current_user.get("role") == Role.ADMIN.value:
        return TenantScope(company_id=req, is_admin=True, is_demo=False)

    own_cid = current_user.get("company_id")
    if not own_cid:
        raise ForbiddenError("Company scope is not configured for this account.")
    if req is not None and req != own_cid:
        raise ForbiddenError("Cannot access data for another company.")
    return TenantScope(
        company_id=str(own_cid),
        is_admin=False,
        is_demo=bool(current_user.get("is_demo", False)),
    )


def get_tenant_scope(
    company_id: str | None = Query(default=None),
    company: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> TenantScope:
    """FastAPI dependency resolving tenant scope from current user and optional admin company filter."""
    requested = company_id if (company_id and company_id.strip()) else company
    return resolve_tenant_scope(current_user, requested)


def apply_tenant_match(query: dict[str, Any], company_id: str | None) -> dict[str, Any]:
    """Attach company_id as the leading equality predicate without mutating caller dicts."""
    if not company_id:
        return dict(query)
    if not query:
        return {"company_id": company_id}
    if "company_id" in query:
        if query["company_id"] == company_id:
            return dict(query)
        return {"$and": [{"company_id": company_id}, dict(query)]}
    if "$and" in query:
        return {"company_id": company_id, **query}
    return {"company_id": company_id, **query}


def get_demo_company_id(db: Database) -> str | None:
    """Return the Demo company's company_id when present."""
    demo = db["users"].find_one({"is_demo": True}, {"company_id": 1})
    if demo and demo.get("company_id"):
        return str(demo["company_id"])
    return None


def anonymize_identifier(
    company_id: str,
    raw_value: str | None,
    *,
    pii_salt: str,
    prefix: str = "CUST",
) -> str:
    """Deterministically anonymize an identifier inside one company using per-company HMAC-SHA256."""
    cleaned = (raw_value or "").strip().lower()
    if not cleaned:
        cleaned = "unknown"
    digest = hmac.new(
        pii_salt.encode("utf-8"),
        f"{company_id}:{cleaned}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:10].upper()
    return f"{prefix}-{digest}"
