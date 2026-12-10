"""User management, authentication, password changes, and seed accounts (Master Prompt §6.2 & Appendix C)."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config import get_settings
from app.schemas.enums import NotificationCategory, Role
from app.security.auth import (
    create_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.services.audit_service import log_audit, mask_email
from app.utils.errors import ConflictError, NotFoundError, UnauthenticatedError, ValidationAppError
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import utc_now

DEFAULT_NOTIFICATION_PREFS: dict[str, bool] = {cat.value: True for cat in NotificationCategory}

SEED_ACCOUNTS: list[tuple[Role, str, str, str]] = [
    (Role.ADMIN, "Admin User", "admin@example.com", "SEED_PASSWORD_ADMIN"),
    (Role.FRAUD_ANALYST, "Priya Nair", "priya.nair@example.com", "SEED_PASSWORD_FRAUD_ANALYST"),
    (Role.FINANCIAL_ANALYST, "Alex Morgan", "alex.morgan@example.com", "SEED_PASSWORD_FINANCIAL_ANALYST"),
    (Role.VIEWER, "Viewer User", "viewer@example.com", "SEED_PASSWORD_VIEWER"),
]


def _public_user(doc: dict[str, Any]) -> dict[str, Any]:
    u = serialize_doc(doc)
    assert u is not None
    u.pop("password_hash", None)
    return u


def authenticate_user(
    db: Database,
    *,
    email: str,
    password: str,
    remember_me: bool = False,
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    norm_email = email.strip().lower()
    doc = db["users"].find_one({"email": norm_email})

    if doc is None:
        verify_dummy_password(password)
        log_audit(
            db,
            actor=None,
            action="auth.login_failed",
            entity_type="auth",
            entity_id=mask_email(norm_email),
            after_summary={"reason": "invalid_credentials"},
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )
        raise UnauthenticatedError("Invalid email or password.")

    password_ok = verify_password(password, doc["password_hash"])
    if not password_ok or not doc.get("is_active", False):
        log_audit(
            db,
            actor=None,
            action="auth.login_failed",
            entity_type="auth",
            entity_id=mask_email(norm_email),
            after_summary={"reason": "invalid_credentials"},
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )
        raise UnauthenticatedError("Invalid email or password.")

    now = utc_now()
    db["users"].update_one({"_id": doc["_id"]}, {"$set": {"last_login_at": now, "updated_at": now}})
    doc["last_login_at"] = now
    doc["updated_at"] = now
    pub = _public_user(doc)

    token, expires_in, _jti, _exp = create_access_token(
        user_id=pub["id"], role=pub["role"], remember_me=remember_me
    )

    log_audit(
        db,
        actor=pub,
        action="auth.login_success",
        entity_type="user",
        entity_id=pub["id"],
        after_summary={"remember_me": remember_me},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": pub,
    }


def logout_user(
    db: Database,
    *,
    user: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> None:
    jti = user.get("_token_jti")
    exp_ts = user.get("_token_exp")
    if jti and exp_ts:
        expires_at = datetime.fromtimestamp(int(exp_ts), tz=UTC)
        db["revoked_tokens"].update_one(
            {"jti": jti},
            {"$setOnInsert": {"jti": jti, "expires_at": expires_at, "revoked_at": utc_now()}},
            upsert=True,
        )
    log_audit(
        db,
        actor=user,
        action="auth.logout",
        entity_type="user",
        entity_id=user["id"],
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )


def change_password(
    db: Database,
    *,
    user: dict[str, Any],
    current_password: str,
    new_password: str,
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    if len(new_password) < 8:
        raise ValidationAppError(
            "New password must be at least 8 characters.",
            [{"field": "new_password", "message": "Minimum 8 characters"}],
        )
    if current_password == new_password:
        raise ValidationAppError(
            "New password must differ from current password.",
            [{"field": "new_password", "message": "Must not match current password"}],
        )
    doc = db["users"].find_one({"_id": ObjectId(user["id"])})
    if not doc or not verify_password(current_password, doc["password_hash"]):
        raise ValidationAppError(
            "Current password is incorrect.",
            [{"field": "current_password", "message": "Current password is incorrect"}],
        )

    now = utc_now()
    db["users"].update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "password_hash": hash_password(new_password),
                "must_change_password": False,
                "updated_at": now,
            }
        },
    )
    log_audit(
        db,
        actor=user,
        action="auth.password_changed",
        entity_type="user",
        entity_id=user["id"],
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    updated = db["users"].find_one({"_id": doc["_id"]})
    assert updated is not None
    return _public_user(updated)


def list_users(db: Database, *, page: int = 1, page_size: int = 25) -> dict[str, Any]:
    total = db["users"].count_documents({})
    skip = (page - 1) * page_size
    docs = db["users"].find({}).sort("created_at", ASCENDING).skip(skip).limit(page_size)
    return paginated_response([_public_user(d) for d in docs], page, page_size, total)


def create_user(
    db: Database,
    *,
    full_name: str,
    email: str,
    role: Role,
    temporary_password: str,
    must_change_password: bool = True,
    is_active: bool = True,
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    now = utc_now()
    doc = {
        "full_name": full_name.strip(),
        "email": email.strip().lower(),
        "password_hash": hash_password(temporary_password),
        "role": role.value,
        "is_active": is_active,
        "must_change_password": must_change_password,
        "notification_prefs": dict(DEFAULT_NOTIFICATION_PREFS),
        "last_login_at": None,
        "created_by": actor["id"],
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db["users"].insert_one(doc)
    except DuplicateKeyError as exc:
        raise ConflictError("A user with this email already exists.") from exc
    doc["_id"] = res.inserted_id
    pub = _public_user(doc)

    log_audit(
        db,
        actor=actor,
        action="user.created",
        entity_type="user",
        entity_id=pub["id"],
        after_summary={"email": pub["email"], "role": pub["role"], "is_active": pub["is_active"]},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    return pub


def update_user(
    db: Database,
    *,
    user_id: str,
    updates: dict[str, Any],
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    try:
        oid = ObjectId(user_id)
    except Exception as exc:
        raise NotFoundError("User not found.") from exc

    target = db["users"].find_one({"_id": oid})
    if not target:
        raise NotFoundError("User not found.")

    # Last-admin protection (§6.3): an admin cannot deactivate or demote themselves if they are the last active admin
    new_role = updates.get("role")
    if isinstance(new_role, Role):
        new_role = new_role.value
    new_active = updates.get("is_active")

    demoting_self_or_admin = (
        target.get("role") == Role.ADMIN.value
        and (
            (new_role is not None and new_role != Role.ADMIN.value)
            or (new_active is False)
        )
    )
    if demoting_self_or_admin:
        active_admins = db["users"].count_documents({"role": Role.ADMIN.value, "is_active": True})
        if active_admins <= 1 and target.get("is_active", False):
            raise ConflictError("Cannot deactivate or demote the last active administrator.")

    set_doc: dict[str, Any] = {}
    before: dict[str, Any] = {}
    after: dict[str, Any] = {}

    if updates.get("full_name") is not None:
        name = updates["full_name"].strip()
        if name != target["full_name"]:
            before["full_name"] = target["full_name"]
            after["full_name"] = name
            set_doc["full_name"] = name

    if new_role is not None and new_role != target["role"]:
        before["role"] = target["role"]
        after["role"] = new_role
        set_doc["role"] = new_role

    if new_active is not None and new_active != target["is_active"]:
        before["is_active"] = target["is_active"]
        after["is_active"] = new_active
        set_doc["is_active"] = new_active

    if updates.get("temporary_password") is not None:
        set_doc["password_hash"] = hash_password(updates["temporary_password"])
        set_doc["must_change_password"] = (
            updates["must_change_password"] if updates.get("must_change_password") is not None else True
        )
        after["password_reset"] = True
    elif updates.get("must_change_password") is not None:
        set_doc["must_change_password"] = updates["must_change_password"]
        after["must_change_password"] = updates["must_change_password"]

    if set_doc:
        set_doc["updated_at"] = utc_now()
        db["users"].update_one({"_id": oid}, {"$set": set_doc})

        if "is_active" in after and after["is_active"] is False:
            action = "user.deactivated"
        elif "role" in after:
            action = "user.role_changed"
        else:
            action = "user.updated"

        log_audit(
            db,
            actor=actor,
            action=action,
            entity_type="user",
            entity_id=user_id,
            before_summary=before,
            after_summary=after,
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )

    fresh = db["users"].find_one({"_id": oid})
    assert fresh is not None
    return _public_user(fresh)


def seed_default_users(db: Database) -> list[dict[str, str]]:
    """Idempotently seed the 4 Appendix C accounts; returns newly generated credentials for one-time console display."""
    settings = get_settings()
    created_credentials: list[dict[str, str]] = []
    now = utc_now()

    for role, full_name, email, env_attr in SEED_ACCOUNTS:
        existing = db["users"].find_one({"email": email})
        if existing:
            continue
        configured_pw = (getattr(settings, env_attr, "") or "").strip()
        if configured_pw:
            if len(configured_pw) < 8:
                raise ValueError(f"{env_attr} must be at least 8 characters.")
            pw = configured_pw
            source = "env"
        else:
            pw = f"Pg!{secrets.token_urlsafe(10)}"
            source = "generated"

        doc = {
            "full_name": full_name,
            "email": email,
            "password_hash": hash_password(pw),
            "role": role.value,
            "is_active": True,
            "must_change_password": False,
            "notification_prefs": dict(DEFAULT_NOTIFICATION_PREFS),
            "last_login_at": None,
            "created_by": "system:seed",
            "created_at": now,
            "updated_at": now,
        }
        db["users"].insert_one(doc)
        created_credentials.append({"role": role.value, "email": email, "password": pw, "source": source})

    return created_credentials
