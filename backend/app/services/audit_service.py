"""Append-only audit logging service (Master Prompt §6.7 & §11)."""

from __future__ import annotations

import re
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database

from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import utc_now

FORBIDDEN_AUDIT_KEY_RE = re.compile(
    r"(password|token|secret|authorization|api_key|push_key|credentials_encrypted|key_secret|key_id|pii_salt|password_hash|hash|mongodb_uri|cvv|pin|otp|card_number)",
    re.IGNORECASE,
)


def mask_email(email: str) -> str:
    cleaned = email.strip().lower()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    prefix = local[:2] if len(local) >= 2 else local[:1]
    return f"{prefix}***@{domain}"


def sanitize_summary(summary: dict[str, Any] | None) -> dict[str, Any] | None:
    if summary is None:
        return None
    cleaned: dict[str, Any] = {}
    for k, v in summary.items():
        if FORBIDDEN_AUDIT_KEY_RE.search(str(k)):
            continue
        if isinstance(v, dict):
            cleaned[k] = sanitize_summary(v)
        else:
            cleaned[k] = v
    return cleaned


def log_audit(
    db: Database,
    *,
    actor: dict[str, Any] | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    company_id: str | None = None,
    before_summary: dict[str, Any] | None = None,
    after_summary: dict[str, Any] | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    actor_user_id = None
    actor_name = "System"
    actor_role = "system"
    eff_company_id = company_id
    if actor:
        actor_user_id = actor.get("id")
        actor_name = actor.get("full_name", "System")
        actor_role = str(actor.get("role", "system"))
        if eff_company_id is None:
            eff_company_id = actor.get("company_id")

    doc = {
        "company_id": eff_company_id,
        "actor_user_id": actor_user_id,
        "actor_name": actor_name,
        "actor_role": actor_role,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "before_summary": sanitize_summary(before_summary),
        "after_summary": sanitize_summary(after_summary),
        "ip": ip,
        "user_agent": (user_agent or "")[:200] or None,
        "request_id": request_id,
        "created_at": utc_now(),
    }
    res = db["audit_logs"].insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def list_audit_logs(
    db: Database,
    *,
    actor_user_id_filter: str | None = None,
    company_id_filter: str | None = None,
    action: str | None = None,
    entity_type: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if actor_user_id_filter:
        query["actor_user_id"] = actor_user_id_filter
    if company_id_filter:
        query["company_id"] = company_id_filter
    if action:
        query["action"] = action
    if entity_type:
        query["entity_type"] = entity_type

    total = db["audit_logs"].count_documents(query)
    skip = (page - 1) * page_size
    cursor = (
        db["audit_logs"]
        .find(query)
        .sort("created_at", DESCENDING)
        .skip(skip)
        .limit(page_size)
    )
    items = [serialize_doc(d) for d in cursor]
    return paginated_response(items, page, page_size, total)
