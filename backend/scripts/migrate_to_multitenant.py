"""Idempotent migration script from single-workspace PayGuard to multi-company schema (§11)."""

from __future__ import annotations

import argparse
import secrets
import sys
from typing import Any

from app.config import get_settings
from app.database.indexes import ensure_collections_and_indexes
from app.database.mongodb import close_client, get_db
from app.schemas.enums import AccountStatus, ConnectionStatus, Role
from app.security.auth import hash_password
from app.services.audit_service import log_audit
from app.services.user_service import DEFAULT_NOTIFICATION_PREFS
from app.utils.ids import next_id
from app.utils.timeutils import utc_now
from scripts.rebuild_latest_predictions import rebuild_cache

TENANT_COLLECTIONS = (
    "transactions",
    "fraud_predictions",
    "fraud_alerts",
    "investigation_cases",
    "notifications",
    "reports",
    "import_batches",
    "merchants",
    "audit_logs",
)


def migrate_to_multitenant(
    db: Any,
    *,
    dry_run: bool = False,
    yes_i_am_sure: bool = False,
) -> dict[str, Any]:
    """Migrate an existing database idempotently to multi-company ownership."""
    has_existing = any(db[c].count_documents({}) > 0 for c in ("transactions", "users", "merchants"))
    if has_existing and not dry_run and not yes_i_am_sure:
        raise RuntimeError(
            "Existing data detected. Re-run with --yes-i-am-sure (or inspect first with --dry-run)."
        )

    now = utc_now()
    demo_user = db["users"].find_one({"$or": [{"is_demo": True}, {"username_lower": "payguard demo"}]})
    demo_cid = str(demo_user["company_id"]) if (demo_user and demo_user.get("company_id")) else None
    demo_created = False

    if not demo_cid:
        demo_cid = "CMP-0001" if not db["users"].find_one({"company_id": "CMP-0001"}) else next_id(db, "CMP")

    summary: dict[str, Any] = {
        "dry_run": dry_run,
        "demo_company_id": demo_cid,
        "demo_created": False,
        "admin_updated": False,
        "retired_users_removed": 0,
        "backfilled": {},
        "external_ids_backfilled": 0,
        "predictions_rebuilt": 0,
    }

    if dry_run:
        summary["demo_created"] = demo_user is None
        admin_doc = db["users"].find_one({"role": Role.ADMIN.value})
        summary["admin_updated"] = bool(admin_doc and not admin_doc.get("username_lower"))
        summary["retired_users_removed"] = int(
            db["users"].count_documents({"role": {"$in": ["fraud_analyst", "financial_analyst", "viewer"]}})
        )
        for coll in TENANT_COLLECTIONS:
            summary["backfilled"][coll] = int(
                db[coll].count_documents({"$or": [{"company_id": {"$exists": False}}, {"company_id": None}]})
            )
        summary["external_ids_backfilled"] = int(
            db["transactions"].count_documents({"$or": [{"external_id": {"$exists": False}}, {"external_id": None}]})
        )
        return summary

    # 1. Ensure Demo company user + company_connections
    if not demo_user:
        demo_pw = (get_settings().SEED_PASSWORD_COMPANY or "").strip() or f"Pg!{secrets.token_urlsafe(10)}"
        db["users"].insert_one(
            {
                "full_name": "PayGuard Demo",
                "username": "PayGuard Demo",
                "username_lower": "payguard demo",
                "email": "demo@example.com",
                "company_id": demo_cid,
                "company_name": "PayGuard Demo",
                "password_hash": hash_password(demo_pw),
                "role": Role.COMPANY.value,
                "status": AccountStatus.ACTIVE.value,
                "is_demo": True,
                "is_active": True,
                "must_change_password": False,
                "notification_prefs": dict(DEFAULT_NOTIFICATION_PREFS),
                "last_login_at": None,
                "created_by": "system:migrate",
                "created_at": now,
                "updated_at": now,
            }
        )
        demo_created = True
    elif not demo_user.get("company_id") or not demo_user.get("is_demo"):
        db["users"].update_one(
            {"_id": demo_user["_id"]},
            {
                "$set": {
                    "company_id": demo_cid,
                    "company_name": "PayGuard Demo",
                    "username": "PayGuard Demo",
                    "username_lower": "payguard demo",
                    "role": Role.COMPANY.value,
                    "status": AccountStatus.ACTIVE.value,
                    "is_demo": True,
                    "updated_at": now,
                }
            },
        )
    summary["demo_created"] = demo_created

    if demo_cid == "CMP-0001":
        db["counters"].update_one({"_id": "CMP"}, {"$max": {"seq": 1}}, upsert=True)

    if not db["company_connections"].find_one({"company_id": demo_cid}, {"_id": 1}):
        db["company_connections"].insert_one(
            {
                "company_id": demo_cid,
                "gateway": None,
                "credentials_encrypted": None,
                "credentials_last4": None,
                "status": ConnectionStatus.NOT_CONNECTED.value,
                "last_sync_at": None,
                "last_error": None,
                "consecutive_failures": 0,
                "sync_lock_until": None,
                "push_key_prefix": None,
                "push_key_hash": None,
                "push_key_last4": None,
                "pii_salt": secrets.token_hex(32),
                "created_at": now,
                "updated_at": now,
            }
        )

    # 2. Ensure admin username="admin" and retire legacy staff/viewer accounts
    admin_doc = db["users"].find_one({"role": Role.ADMIN.value})
    if admin_doc:
        upd: dict[str, Any] = {}
        if admin_doc.get("username_lower") != "admin":
            upd["username"] = "admin"
            upd["username_lower"] = "admin"
        if "status" not in admin_doc:
            upd["status"] = AccountStatus.ACTIVE.value if admin_doc.get("is_active", True) else AccountStatus.SUSPENDED.value
        if "is_demo" not in admin_doc:
            upd["is_demo"] = False
        if "company_id" not in admin_doc:
            upd["company_id"] = None
        if upd:
            upd["updated_at"] = now
            db["users"].update_one({"_id": admin_doc["_id"]}, {"$set": upd})
            summary["admin_updated"] = True

    retired = db["users"].delete_many({"role": {"$in": ["fraud_analyst", "financial_analyst", "viewer"]}})
    summary["retired_users_removed"] = int(retired.deleted_count)

    # 3. Backfill company_id across tenant collections & external_id on transactions
    missing_cid = {"$or": [{"company_id": {"$exists": False}}, {"company_id": None}]}
    for coll in TENANT_COLLECTIONS:
        res = db[coll].update_many(missing_cid, {"$set": {"company_id": demo_cid}})
        summary["backfilled"][coll] = int(res.modified_count)

    ext_missing = list(
        db["transactions"].find(
            {"$or": [{"external_id": {"$exists": False}}, {"external_id": None}]},
            {"_id": 1, "transaction_id": 1},
        )
    )
    ext_updated = 0
    for txn in ext_missing:
        db["transactions"].update_one(
            {"_id": txn["_id"]},
            {"$set": {"external_id": txn.get("transaction_id")}},
        )
        ext_updated += 1
    summary["external_ids_backfilled"] = ext_updated

    # 4. Drop legacy global merchant index if present, ensure new validators & indexes
    try:
        db["merchants"].drop_index("uniq_merchant_id")
    except Exception:
        pass
    ensure_collections_and_indexes(db)

    # 5. Rebuild latest_prediction caches
    summary["predictions_rebuilt"] = rebuild_cache(db, company_id=demo_cid)

    log_audit(
        db,
        actor=None,
        action="system.migrated_multitenant",
        entity_type="system",
        entity_id="multitenant",
        company_id=demo_cid,
        after_summary=summary,
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Migrate PayGuard database to multi-company schema.")
    parser.add_argument("--dry-run", action="store_true", help="Inspect migration counts without writing.")
    parser.add_argument("--yes-i-am-sure", action="store_true", help="Confirm in-place migration when data exists.")
    args = parser.parse_args(argv)

    if not get_settings().MONGODB_URI:
        print("ERROR: MONGODB_URI is not configured in backend/.env")
        return 1

    db = get_db()
    try:
        res = migrate_to_multitenant(db, dry_run=args.dry_run, yes_i_am_sure=args.yes_i_am_sure)
        print(f"Migration summary: {res}")
        return 0
    finally:
        close_client()


if __name__ == "__main__":
    sys.exit(main())
