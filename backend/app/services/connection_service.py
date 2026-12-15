"""Company gateway credentials and push-key lifecycle."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo.database import Database

from app.config import get_settings
from app.gateways.registry import GATEWAY_REGISTRY
from app.schemas.enums import ConnectionStatus, Role
from app.services.audit_service import log_audit
from app.services.notification_service import notify
from app.services.fraud_service import score_transaction_by_id
from app.utils.errors import ForbiddenError, NotFoundError, ValidationAppError
from app.utils.timeutils import utc_now


def _fernet():
    from cryptography.fernet import Fernet

    key = get_settings().CREDENTIAL_ENCRYPTION_KEY.strip()
    if not key:
        key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
    try:
        return Fernet(key.encode("ascii"))
    except Exception:
        key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
        return Fernet(key.encode("ascii"))


def encrypt_credentials(credentials: dict[str, str]) -> str:
    import json

    return _fernet().encrypt(json.dumps(credentials, separators=(",", ":")).encode("utf-8")).decode("ascii")


def decrypt_credentials(token: str) -> dict[str, str]:
    import json

    return json.loads(_fernet().decrypt(token.encode("ascii")).decode("utf-8"))


def connection_status(db: Database, company_id: str) -> dict[str, Any]:
    conn = db["company_connections"].find_one({"company_id": company_id})
    if not conn:
        raise NotFoundError("Payment connection not found.")
    return {
        "gateway": conn.get("gateway"),
        "credentials_last4": conn.get("credentials_last4"),
        "status": conn.get("status"),
        "last_sync_at": conn.get("last_sync_at"),
        "last_error": conn.get("last_error"),
        "push_key_prefix": conn.get("push_key_prefix"),
        "push_key_last4": conn.get("push_key_last4"),
        "push_key_enabled": bool(conn.get("push_key_hash")),
    }


def create_push_key(db: Database, company_id: str, actor: dict[str, Any]) -> dict[str, Any]:
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(24)
    raw = f"pg_{prefix}_{secret}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    db["company_connections"].update_one(
        {"company_id": company_id},
        {"$set": {
            "push_key_prefix": prefix,
            "push_key_hash": digest,
            "push_key_last4": raw[-4:],
            "updated_at": utc_now(),
        }},
        upsert=True,
    )
    log_audit(db, actor=actor, action="push_key.created", entity_type="company_connection", entity_id=company_id)
    return {"key": raw, "prefix": prefix, "last4": raw[-4:], "shown_once": True}


def disable_push_key(db: Database, company_id: str, actor: dict[str, Any]) -> dict[str, Any]:
    db["company_connections"].update_one(
        {"company_id": company_id},
        {"$set": {"push_key_hash": None, "push_key_prefix": None, "push_key_last4": None, "updated_at": utc_now()}},
    )
    log_audit(db, actor=actor, action="push_key.disabled", entity_type="company_connection", entity_id=company_id)
    return {"push_key_enabled": False}


def connect_gateway(
    db: Database,
    *,
    company_id: str,
    gateway: str,
    credentials: dict[str, str],
    actor: dict[str, Any],
) -> dict[str, Any]:
    gateway_clean = gateway.strip().lower()
    adapter = GATEWAY_REGISTRY.get(gateway_clean)
    if not adapter:
        raise ValidationAppError("Unsupported gateway.", [{"field": "gateway", "message": "Allowed: razorpay"}])
    if set(credentials) != {"key_id", "key_secret"}:
        raise ValidationAppError("Razorpay key_id and key_secret are required.", [{"field": "credentials", "message": "Required"}])
    try:
        result = adapter.verify(credentials)
    except Exception:
        db["company_connections"].update_one(
            {"company_id": company_id},
            {"$set": {"gateway": "Razorpay", "status": ConnectionStatus.INVALID_CREDENTIALS.value, "last_error": "The key was not accepted.", "updated_at": utc_now()}},
        )
        raise ValidationAppError("The key was not accepted. Check it and try again.", [{"field": "key_secret", "message": "Invalid credentials"}])

    key_secret = credentials["key_secret"]
    db["company_connections"].update_one(
        {"company_id": company_id},
        {"$set": {
            "gateway": "Razorpay",
            "credentials_encrypted": encrypt_credentials(credentials),
            "credentials_last4": key_secret[-4:],
            "status": ConnectionStatus.CONNECTED.value,
            "last_error": None,
            "last_sync_at": utc_now(),
            "updated_at": utc_now(),
        }},
        upsert=True,
    )
    log_audit(db, actor=actor, action="gateway.connected", entity_type="company_connection", entity_id=company_id)
    return {
        "gateway": "Razorpay",
        "credentials_last4": key_secret[-4:],
        "status": ConnectionStatus.CONNECTED.value,
        "recent_payments": result.get("recent_count", 0),
    }


def disconnect_gateway(db: Database, company_id: str, actor: dict[str, Any]) -> dict[str, Any]:
    db["company_connections"].update_one(
        {"company_id": company_id},
        {"$set": {
            "credentials_encrypted": None,
            "credentials_last4": None,
            "status": ConnectionStatus.DISABLED.value,
            "last_error": None,
            "sync_lock_until": None,
            "updated_at": utc_now(),
        }},
    )
    log_audit(db, actor=actor, action="gateway.disconnected", entity_type="company_connection", entity_id=company_id)
    return {"status": ConnectionStatus.DISABLED.value}


def sync_gateway(db: Database, company_id: str, actor: dict[str, Any]) -> dict[str, Any]:
    conn = db["company_connections"].find_one({"company_id": company_id})
    if not conn or conn.get("status") != ConnectionStatus.CONNECTED.value or not conn.get("credentials_encrypted"):
        raise ForbiddenError("Payment gateway is not connected.")
    now = utc_now()
    lock_until = conn.get("sync_lock_until")
    if lock_until:
        try:
            lock_dt = lock_until if hasattr(lock_until, "tzinfo") else datetime.fromisoformat(str(lock_until), tzinfo=timezone.utc)
            if lock_dt > now:
                raise ValidationAppError("A gateway sync is already in progress.", [{"field": "sync", "message": "Retry later"}])
        except ValidationAppError:
            raise
        except Exception:
            pass
    db["company_connections"].update_one(
        {"company_id": company_id},
        {"$set": {"sync_lock_until": now + timedelta(minutes=5), "updated_at": now}},
    )
    try:
        credentials = decrypt_credentials(str(conn["credentials_encrypted"]))
        adapter = GATEWAY_REGISTRY["razorpay"]
        until = int(now.timestamp())
        since = int((now - timedelta(days=get_settings().GATEWAY_BACKFILL_DAYS)).timestamp())
        if conn.get("last_sync_at"):
            overlap = timedelta(minutes=10)
            since = int((conn["last_sync_at"] - overlap).timestamp())
        raw_items = adapter.fetch_since(credentials, since, until)
        company = db["users"].find_one({"company_id": company_id}, {"company_name": 1, "full_name": 1})
        company_name = str((company or {}).get("company_name") or (company or {}).get("full_name") or "Company")
        added = 0
        changed = 0
        skipped_currency = 0
        for raw in raw_items:
            doc = adapter.to_transaction(raw, company_id, company_name)
            if doc is None:
                skipped_currency += 1
                continue
            existing = db["transactions"].find_one({"company_id": company_id, "external_id": doc["external_id"]})
            if existing:
                if existing.get("transaction_status") == "FLAGGED":
                    doc["status_before_flag"] = existing.get("status_before_flag")
                    doc["transaction_status"] = "FLAGGED"
                update = {
                    "transaction_status": doc["transaction_status"],
                    "transaction_amount": doc["transaction_amount"],
                    "payment_method": doc["payment_method"],
                    "provider_name": doc["provider_name"],
                    "failure_reason": doc.get("failure_reason"),
                    "updated_at": now,
                    "ingested_at": now,
                }
                db["transactions"].update_one({"_id": existing["_id"]}, {"$set": update})
                changed += 1
            else:
                doc.update({"created_at": now, "updated_at": now, "ingested_at": now, "latest_prediction": None})
                res = db["transactions"].insert_one(doc)
                added += 1
                try:
                    score_transaction_by_id(db, str(doc["transaction_id"]), company_id=company_id, create_alert=True)
                except Exception:
                    pass
        db["company_connections"].update_one(
            {"company_id": company_id},
            {"$set": {
                "status": ConnectionStatus.CONNECTED.value,
                "last_sync_at": now,
                "last_error": None,
                "sync_lock_until": None,
                "updated_at": now,
            }},
        )
        return {"added": added, "changed": changed, "skipped_currency": skipped_currency, "status": "connected"}
    except Exception as exc:
        db["company_connections"].update_one(
            {"company_id": company_id},
            {"$set": {"status": ConnectionStatus.ERROR.value, "last_error": "Gateway sync failed.", "sync_lock_until": None, "updated_at": now}},
        )
        notify(
            db,
            category="MONITORING",
            severity="HIGH",
            title="Your gateway stopped syncing",
            message="Gateway sync failed. Please update the gateway key or try again.",
            entity_type="company_connection",
            entity_id=company_id,
            deep_link="/settings",
            dedupe_key=f"gateway_error:{company_id}",
            company_id=company_id,
        )
        raise ForbiddenError("Gateway sync failed.")
