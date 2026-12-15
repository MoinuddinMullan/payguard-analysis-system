"""Admin company management and platform overview."""

from __future__ import annotations

import secrets
from typing import Any

from pymongo.database import Database

from app.schemas.enums import AccountStatus, Role
from app.security.auth import hash_password
from app.services.audit_service import log_audit
from app.services.notification_service import notify
from app.utils.errors import ConflictError, NotFoundError
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import utc_now


def platform_overview(db: Database) -> dict[str, Any]:
    users = list(db["users"].find({"role": Role.COMPANY.value, "is_demo": {"$ne": True}}))
    total = len(users)
    active = sum(1 for u in users if u.get("status", "active") == "active" and u.get("is_active", True))
    company_ids = [u["company_id"] for u in users if u.get("company_id")]
    live = db["company_connections"].count_documents({"company_id": {"$in": company_ids}, "status": "connected"})
    month_from = utc_now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    payments = db["transactions"].count_documents({
        "company_id": {"$in": company_ids},
        "transaction_time": {"$gte": month_from},
    }) if company_ids else 0
    eligible = db["transactions"].count_documents({
        "company_id": {"$in": company_ids},
        "transaction_status": {"$in": ["SUCCESS", "FAILED"]},
        "transaction_time": {"$gte": month_from},
    }) if company_ids else 0
    success = db["transactions"].count_documents({
        "company_id": {"$in": company_ids},
        "transaction_status": "SUCCESS",
        "transaction_time": {"$gte": month_from},
    }) if company_ids else 0
    open_cases = db["investigation_cases"].count_documents({
        "company_id": {"$in": company_ids},
        "status": {"$in": ["OPEN", "UNDER_REVIEW"]},
    }) if company_ids else 0

    attention = []
    for user in users:
        cid = user.get("company_id")
        conn = db["company_connections"].find_one({"company_id": cid})
        txn_count = db["transactions"].count_documents({"company_id": cid})
        if (conn and conn.get("status") == "error") or txn_count == 0:
            attention.append({
                "company_id": cid,
                "company_name": user.get("company_name") or user.get("full_name"),
                "reason": "Gateway needs attention" if conn and conn.get("status") == "error" else "No payment data",
            })

    return {
        "companies_total": total,
        "companies_active": active,
        "companies_with_live_connection": live,
        "payments_this_month": payments,
        "platform_success_rate": round(success / eligible * 100.0, 2) if eligible else None,
        "open_cases": open_cases,
        "companies_needing_attention": attention,
    }


def list_companies(db: Database, *, search: str | None = None, status: str | None = None, page: int = 1, page_size: int = 25) -> dict[str, Any]:
    match: dict[str, Any] = {"role": Role.COMPANY.value}
    if search:
        match["company_name"] = {"$regex": search, "$options": "i"}
    if status:
        match["status"] = status
    total = db["users"].count_documents(match)
    docs = list(db["users"].find(match).sort("created_at", -1).skip((page - 1) * page_size).limit(page_size))
    items = []
    for doc in docs:
        cid = doc.get("company_id")
        conn = db["company_connections"].find_one({"company_id": cid}) or {}
        txns = list(db["transactions"].find({"company_id": cid}, {"transaction_status": 1}))
        success = sum(1 for t in txns if t.get("transaction_status") == "SUCCESS")
        failed = sum(1 for t in txns if t.get("transaction_status") == "FAILED")
        eligible = success + failed
        items.append({
            "company_id": cid,
            "company_name": doc.get("company_name") or doc.get("full_name"),
            "registered_at": doc.get("created_at"),
            "status": doc.get("status") or ("active" if doc.get("is_active", True) else "suspended"),
            "is_demo": bool(doc.get("is_demo", False)),
            "data_source": "gateway" if conn.get("status") == "connected" else ("push key" if conn.get("push_key_hash") else ("uploads" if txns else "none")),
            "last_updated": conn.get("last_sync_at") or doc.get("last_login_at"),
            "payments": len(txns),
            "went_through": success,
            "open_cases": db["investigation_cases"].count_documents({"company_id": cid, "status": {"$in": ["OPEN", "UNDER_REVIEW"]}}),
            "success_rate": round(success / eligible * 100.0, 2) if eligible else None,
        })
    return paginated_response(items, page, page_size, total)


def company_detail(db: Database, company_id: str) -> dict[str, Any]:
    user = db["users"].find_one({"company_id": company_id, "role": Role.COMPANY.value})
    if not user:
        raise NotFoundError("Company not found.")
    conn = db["company_connections"].find_one({"company_id": company_id}) or {}
    txns = list(db["transactions"].find({"company_id": company_id}, {"transaction_status": 1, "transaction_time": 1}))
    now = utc_now()
    month_from = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    year_from = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    def count_in(rows, start):
        return sum(1 for t in rows if t.get("transaction_time") and t["transaction_time"] >= start)
    return {
        "company": {
            "company_id": company_id,
            "company_name": user.get("company_name") or user.get("full_name"),
            "registered_at": user.get("created_at"),
            "status": user.get("status") or ("active" if user.get("is_active", True) else "suspended"),
            "last_login_at": user.get("last_login_at"),
            "is_demo": bool(user.get("is_demo", False)),
        },
        "connection": {
            "gateway": conn.get("gateway"),
            "credentials_last4": conn.get("credentials_last4"),
            "status": conn.get("status") or "not_connected",
            "last_sync_at": conn.get("last_sync_at"),
            "last_error": conn.get("last_error"),
            "push_key_last4": conn.get("push_key_last4"),
            "push_key_enabled": bool(conn.get("push_key_hash")),
        },
        "uploads": [serialize_doc(d) for d in db["import_batches"].find({"company_id": company_id}).sort("started_at", -1).limit(100)],
        "totals": {
            "this_month": count_in(txns, month_from),
            "this_year": count_in(txns, year_from),
            "all_time": len(txns),
        },
    }


def set_company_status(db: Database, company_id: str, suspended: bool, actor: dict[str, Any]) -> dict[str, Any]:
    user = db["users"].find_one({"company_id": company_id, "role": Role.COMPANY.value})
    if not user:
        raise NotFoundError("Company not found.")
    status = AccountStatus.SUSPENDED.value if suspended else AccountStatus.ACTIVE.value
    db["users"].update_one(
        {"_id": user["_id"]},
        {"$set": {"status": status, "is_active": not suspended, "updated_at": utc_now()}},
    )
    action = "company.paused" if suspended else "company.reactivated"
    log_audit(db, actor=actor, action=action, entity_type="company", entity_id=company_id)
    notify(
        db,
        category="SYSTEM",
        severity="INFO",
        title="Company account paused" if suspended else "Company account reactivated",
        message="Your PayGuard account is paused." if suspended else "Your PayGuard account is active again.",
        entity_type="company",
        entity_id=company_id,
        deep_link="/overview",
        dedupe_key=f"{action}:{company_id}:{int(utc_now().timestamp())}",
        company_id=company_id,
    )
    return {"company_id": company_id, "status": status}


def reset_company_password(db: Database, company_id: str, actor: dict[str, Any]) -> dict[str, Any]:
    user = db["users"].find_one({"company_id": company_id, "role": Role.COMPANY.value})
    if not user:
        raise NotFoundError("Company not found.")
    temporary = f"Pg!{secrets.token_urlsafe(10)}"
    db["users"].update_one(
        {"_id": user["_id"]},
        {"$set": {"password_hash": hash_password(temporary), "must_change_password": True, "updated_at": utc_now()}},
    )
    log_audit(db, actor=actor, action="company.password_reset", entity_type="company", entity_id=company_id)
    return {"temporary_password": temporary, "must_change_password": True}
