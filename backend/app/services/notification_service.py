"""Notification delivery, deduplication, failure-spike check, and user inbox service (§6.4.4)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.schemas.enums import NotificationCategory, Role, Severity
from app.services.settings_service import ensure_default_settings
from app.utils.errors import NotFoundError, ValidationAppError
from app.utils.ids import next_id
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import to_iso_z, utc_now


def notify(
    db: Database,
    *,
    category: str,
    severity: str,
    title: str,
    message: str,
    entity_type: str,
    entity_id: str,
    deep_link: str,
    dedupe_key: str,
    roles: list[str] | None = None,
    user_ids: list[str] | None = None,
    company_id: str | None = None,
) -> int:
    """Create idempotent per-recipient notifications respecting notification_prefs."""
    query: dict[str, Any] = {"is_active": True, "status": {"$ne": "suspended"}}
    if user_ids:
        from bson import ObjectId

        oids = []
        for uid in user_ids:
            try:
                oids.append(ObjectId(uid))
            except Exception:
                continue
        if not oids:
            return 0
        query["_id"] = {"$in": oids}
    elif company_id and roles:
        query["$or"] = [{"company_id": company_id}, {"role": {"$in": roles}}]
    elif company_id:
        query["company_id"] = company_id
    elif roles:
        query["role"] = {"$in": roles}

    recipients = list(db["users"].find(query, {"_id": 1, "notification_prefs": 1, "company_id": 1}))
    now = utc_now()
    created = 0
    for user in recipients:
        prefs = user.get("notification_prefs") or {}
        if prefs.get(category, True) is False:
            continue
        uid = str(user["_id"])
        existing = db["notifications"].find_one(
            {"recipient_user_id": uid, "dedupe_key": dedupe_key},
            {"_id": 1},
        )
        if existing:
            continue
        ntf_id = next_id(db, "NTF")
        doc = {
            "company_id": company_id if company_id is not None else user.get("company_id"),
            "notification_id": ntf_id,
            "recipient_user_id": uid,
            "category": category,
            "severity": severity,
            "title": title,
            "message": message,
            "related_entity_type": entity_type,
            "related_entity_id": entity_id,
            "deep_link": deep_link,
            "dedupe_key": dedupe_key,
            "is_read": False,
            "read_at": None,
            "created_at": now,
        }
        try:
            db["notifications"].insert_one(doc)
            created += 1
        except DuplicateKeyError:
            continue
    return created


def evaluate_failure_spike(db: Database, company_id: str | None = None) -> dict[str, Any]:
    """Check recent window failure rate against app_settings.failure_spike with cooldown."""
    if company_id is None:
        company_ids = sorted(
            str(cid)
            for cid in db["users"].distinct("company_id", {"company_id": {"$ne": None}})
            if cid
        )
        results = [evaluate_failure_spike(db, cid) for cid in company_ids]
        triggered = [r for r in results if r.get("triggered")]
        return {"triggered": bool(triggered), "companies_evaluated": len(results), "results": triggered}

    settings_doc = ensure_default_settings(db)
    cfg = settings_doc.get("failure_spike", {})
    win_min = int(cfg.get("window_minutes", 30))
    threshold_pct = float(cfg.get("rate_threshold_pct", 10.0))
    min_vol = int(cfg.get("min_volume", 50))
    cooldown_min = int(cfg.get("cooldown_minutes", 30))

    now = utc_now()
    since = now - timedelta(minutes=win_min)
    docs = list(
        db["transactions"].find(
            {"company_id": company_id, "transaction_time": {"$gte": since, "$lte": now}},
            {"transaction_status": 1, "provider_name": 1},
        )
    )
    eligible = [d for d in docs if d.get("transaction_status") in ("SUCCESS", "FAILED")]
    if len(eligible) < min_vol:
        return {"triggered": False, "eligible": len(eligible), "reason": "below_min_volume"}

    failed = [d for d in eligible if d.get("transaction_status") == "FAILED"]
    rate = len(failed) / len(eligible) * 100.0
    if rate < threshold_pct:
        return {"triggered": False, "eligible": len(eligible), "failure_rate": round(rate, 2)}

    # Cooldown bucket prevents repeat notifications within cooldown_minutes
    bucket = int(now.timestamp() // max(60, cooldown_min * 60))
    dedupe = f"failure_spike:{company_id}:{bucket}"
    created = notify(
        db,
        category=NotificationCategory.FAILURE_SPIKE.value,
        severity=Severity.HIGH.value,
        title=f"Payment failure spike: {rate:.1f}% over last {win_min}m",
        message=(
            f"Failure rate reached {rate:.2f}% ({len(failed)}/{len(eligible)} eligible txns) "
            f"above the {threshold_pct:.1f}% threshold."
        ),
        entity_type="analytics",
        entity_id="failures",
        deep_link="/payment-analytics",
        dedupe_key=dedupe,
        roles=[Role.ADMIN.value],
        company_id=company_id,
    )
    return {"triggered": True, "failure_rate": round(rate, 2), "notifications_created": created}


def list_notifications(
    db: Database,
    *,
    user_id: str,
    category: str | None = None,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    if category:
        valid_cats = {c.value for c in NotificationCategory}
        if category not in valid_cats:
            raise ValidationAppError(
                f"Invalid notification category '{category}'.",
                [{"field": "category", "message": f"Allowed: {sorted(valid_cats)}"}],
            )

    base = {"recipient_user_id": user_id}
    filt = dict(base)
    if category:
        filt["category"] = category
    if unread_only:
        filt["is_read"] = False

    total = int(db["notifications"].count_documents(filt))
    docs = (
        db["notifications"]
        .find(filt)
        .sort("created_at", DESCENDING)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    items = [serialize_doc(d) for d in docs]

    # Counts for badges & tabs
    all_own = list(db["notifications"].find(base, {"category": 1, "is_read": 1}))
    unread_count = sum(1 for d in all_own if not d.get("is_read", False))
    counts_by_category: dict[str, dict[str, int]] = {}
    for d in all_own:
        cat = d.get("category") or "SYSTEM"
        entry = counts_by_category.setdefault(cat, {"total": 0, "unread": 0})
        entry["total"] += 1
        if not d.get("is_read", False):
            entry["unread"] += 1

    resp = paginated_response(items, page, page_size, total)
    resp["unread_count"] = unread_count
    resp["unread"] = unread_count
    resp["counts_by_category"] = counts_by_category
    return resp


def mark_notification_read(db: Database, *, user_id: str, notification_id: str) -> dict[str, Any]:
    doc = db["notifications"].find_one({"notification_id": notification_id, "recipient_user_id": user_id})
    if not doc:
        raise NotFoundError("Notification not found.")
    now = utc_now()
    if not doc.get("is_read", False):
        db["notifications"].update_one(
            {"notification_id": notification_id, "recipient_user_id": user_id},
            {"$set": {"is_read": True, "read_at": now}},
        )
        doc["is_read"] = True
        doc["read_at"] = now
    out = serialize_doc(doc)
    assert out is not None
    return out


def mark_all_notifications_read(
    db: Database,
    *,
    user_id: str,
    category: str | None = None,
) -> dict[str, Any]:
    filt: dict[str, Any] = {"recipient_user_id": user_id, "is_read": False}
    if category:
        filt["category"] = category
    now = utc_now()
    res = db["notifications"].update_many(filt, {"$set": {"is_read": True, "read_at": now}})
    return {"updated": True, "modified_count": int(res.modified_count), "read_at": to_iso_z(now)}
