"""User management, company registration, authentication, password changes, and seed accounts."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config import get_settings
from app.schemas.auth import normalize_company_name
from app.schemas.enums import AccountStatus, ConnectionStatus, NotificationCategory, Role, Severity
from app.security.auth import (
    create_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.services.audit_service import log_audit, mask_email
from app.services.notification_service import notify
from app.utils.errors import ConflictError, ForbiddenError, NotFoundError, UnauthenticatedError, ValidationAppError
from app.utils.ids import next_id
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import utc_now

DEFAULT_NOTIFICATION_PREFS: dict[str, bool] = {cat.value: True for cat in NotificationCategory}

# (Role, full_name, username, email, is_demo, env_attr)
SEED_ACCOUNTS: list[tuple[Role, str, str, str, bool, str]] = [
    (Role.ADMIN, "Admin User", "admin", "admin@example.com", False, "SEED_PASSWORD_ADMIN"),
    (Role.COMPANY, "PayGuard Demo", "PayGuard Demo", "demo@example.com", True, "SEED_PASSWORD_COMPANY"),
]


def _public_user(doc: dict[str, Any]) -> dict[str, Any]:
    u = serialize_doc(doc)
    assert u is not None
    u.pop("password_hash", None)
    if not u.get("username"):
        u["username"] = u.get("company_name") or u.get("email") or u.get("full_name") or ""
    if "status" not in u:
        u["status"] = AccountStatus.ACTIVE.value if u.get("is_active", True) else AccountStatus.SUSPENDED.value
    if "is_demo" not in u:
        u["is_demo"] = False
    return u


def _mask_identifier(value: str) -> str:
    cleaned = value.strip()
    if "@" in cleaned:
        return mask_email(cleaned)
    if len(cleaned) <= 2:
        return "***"
    return f"{cleaned[:2]}***"


def authenticate_user(
    db: Database,
    *,
    username: str | None = None,
    email: str | None = None,
    password: str,
    remember_me: bool = False,
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    raw_ident = username if username is not None else (email or "")
    norm_username = normalize_company_name(raw_ident).lower()
    norm_email = raw_ident.strip().lower()

    doc = db["users"].find_one({"$or": [{"username_lower": norm_username}, {"email": norm_email}]})

    if doc is None:
        verify_dummy_password(password)
        log_audit(
            db,
            actor=None,
            action="auth.login_failed",
            entity_type="auth",
            entity_id=_mask_identifier(raw_ident),
            after_summary={"reason": "invalid_credentials"},
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )
        raise UnauthenticatedError("Invalid company name or password.")

    password_ok = verify_password(password, doc["password_hash"])
    if not password_ok:
        log_audit(
            db,
            actor=None,
            action="auth.login_failed",
            entity_type="auth",
            entity_id=_mask_identifier(raw_ident),
            after_summary={"reason": "invalid_credentials"},
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )
        raise UnauthenticatedError("Invalid company name or password.")

    if doc.get("status") == AccountStatus.SUSPENDED.value:
        log_audit(
            db,
            actor=None,
            action="auth.login_blocked_suspended",
            entity_type="auth",
            entity_id=doc.get("company_id") or str(doc["_id"]),
            after_summary={"reason": "account_suspended"},
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )
        raise ForbiddenError("This account is paused. Please contact PayGuard.")

    if not doc.get("is_active", False):
        log_audit(
            db,
            actor=None,
            action="auth.login_failed",
            entity_type="auth",
            entity_id=_mask_identifier(raw_ident),
            after_summary={"reason": "invalid_credentials"},
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )
        raise UnauthenticatedError("Invalid company name or password.")

    now = utc_now()
    db["users"].update_one({"_id": doc["_id"]}, {"$set": {"last_login_at": now, "updated_at": now}})
    doc["last_login_at"] = now
    doc["updated_at"] = now
    pub = _public_user(doc)

    token, expires_in, _jti, _exp = create_access_token(
        user_id=pub["id"],
        role=pub["role"],
        company_id=pub.get("company_id"),
        remember_me=remember_me,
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


def register_company(
    db: Database,
    *,
    company_name: str,
    password: str,
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    cleaned_name = normalize_company_name(company_name)
    name_lower = cleaned_name.lower()

    if db["users"].find_one({"username_lower": name_lower}, {"_id": 1}):
        raise ConflictError("That company name is already taken.")

    company_id = next_id(db, "CMP")
    now = utc_now()
    user_doc = {
        "full_name": cleaned_name,
        "username": cleaned_name,
        "username_lower": name_lower,
        "email": None,
        "company_id": company_id,
        "company_name": cleaned_name,
        "password_hash": hash_password(password),
        "role": Role.COMPANY.value,
        "status": AccountStatus.ACTIVE.value,
        "is_demo": False,
        "is_active": True,
        "must_change_password": False,
        "notification_prefs": dict(DEFAULT_NOTIFICATION_PREFS),
        "last_login_at": now,
        "created_by": "self:register",
        "created_at": now,
        "updated_at": now,
    }

    try:
        res = db["users"].insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise ConflictError("That company name is already taken.") from exc
    user_doc["_id"] = res.inserted_id

    db["company_connections"].insert_one(
        {
            "company_id": company_id,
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

    pub = _public_user(user_doc)
    token, expires_in, _jti, _exp = create_access_token(
        user_id=pub["id"],
        role=pub["role"],
        company_id=company_id,
        remember_me=False,
    )

    log_audit(
        db,
        actor=pub,
        action="company.registered",
        entity_type="company",
        entity_id=company_id,
        after_summary={"company_name": cleaned_name, "role": Role.COMPANY.value},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )

    notify(
        db,
        category=NotificationCategory.SYSTEM.value,
        severity=Severity.INFO.value,
        title=f"New company registered: {cleaned_name}",
        message=f"{cleaned_name} ({company_id}) created a PayGuard company account.",
        entity_type="company",
        entity_id=company_id,
        deep_link=f"/companies/{company_id}",
        dedupe_key=f"company_registered:{company_id}",
        roles=[Role.ADMIN.value],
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
    if len(new_password.encode("utf-8")) > 72:
        raise ValidationAppError(
            "New password exceeds 72-byte bcrypt limit.",
            [{"field": "new_password", "message": "Maximum 72 bytes"}],
        )
    doc = db["users"].find_one({"_id": ObjectId(user["id"])})
    if not doc or not verify_password(current_password, doc["password_hash"]):
        raise UnauthenticatedError("Current password is incorrect.")
    if current_password == new_password:
        raise ValidationAppError(
            "New password must differ from your current password.",
            [{"field": "new_password", "message": "Must differ from current password"}],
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
        after_summary={"must_change_password": False},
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
    items = [_public_user(d) for d in docs]
    return paginated_response(items, page, page_size, total)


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
    norm_email = email.strip().lower()
    if db["users"].find_one({"$or": [{"email": norm_email}, {"username_lower": norm_email}]}):
        raise ConflictError("A user with this email already exists.")
    now = utc_now()
    company_id = next_id(db, "CMP") if role == Role.COMPANY else None
    doc = {
        "full_name": full_name.strip(),
        "username": full_name.strip() if role == Role.COMPANY else norm_email,
        "username_lower": (full_name.strip() if role == Role.COMPANY else norm_email).lower(),
        "email": norm_email,
        "company_id": company_id,
        "company_name": full_name.strip() if role == Role.COMPANY else None,
        "password_hash": hash_password(temporary_password),
        "role": role.value,
        "status": AccountStatus.ACTIVE.value if is_active else AccountStatus.SUSPENDED.value,
        "is_demo": False,
        "is_active": is_active,
        "must_change_password": must_change_password,
        "notification_prefs": dict(DEFAULT_NOTIFICATION_PREFS),
        "last_login_at": None,
        "created_by": actor["id"],
        "created_at": now,
        "updated_at": now,
    }
    res = db["users"].insert_one(doc)
    doc["_id"] = res.inserted_id
    if company_id:
        db["company_connections"].insert_one(
            {
                "company_id": company_id,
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
    pub = _public_user(doc)
    log_audit(
        db,
        actor=actor,
        action="user.created",
        entity_type="user",
        entity_id=pub["id"],
        after_summary={"role": role.value, "is_active": is_active},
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
        set_doc["status"] = AccountStatus.ACTIVE.value if new_active else AccountStatus.SUSPENDED.value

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
    """Idempotently seed the 2 multi-tenant accounts (admin + PayGuard Demo company)."""
    settings = get_settings()
    created_credentials: list[dict[str, str]] = []
    now = utc_now()

    for role, full_name, username, email, is_demo, env_attr in SEED_ACCOUNTS:
        existing = db["users"].find_one(
            {"$or": [{"username_lower": username.lower()}, {"email": email}]}
        )
        if existing:
            if is_demo and existing.get("company_id"):
                cid = existing["company_id"]
                if not db["company_connections"].find_one({"company_id": cid}, {"_id": 1}):
                    db["company_connections"].insert_one(
                        {
                            "company_id": cid,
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

        company_id = next_id(db, "CMP") if role == Role.COMPANY else None
        doc = {
            "full_name": full_name,
            "username": username,
            "username_lower": username.lower(),
            "email": email,
            "company_id": company_id,
            "company_name": full_name if role == Role.COMPANY else None,
            "password_hash": hash_password(pw),
            "role": role.value,
            "status": AccountStatus.ACTIVE.value,
            "is_demo": is_demo,
            "is_active": True,
            "must_change_password": False,
            "notification_prefs": dict(DEFAULT_NOTIFICATION_PREFS),
            "last_login_at": None,
            "created_by": "system:seed",
            "created_at": now,
            "updated_at": now,
        }
        db["users"].insert_one(doc)
        if company_id:
            db["company_connections"].insert_one(
                {
                    "company_id": company_id,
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
        created_credentials.append(
            {
                "role": role.value,
                "username": username,
                "email": email,
                "company_id": company_id or "",
                "password": pw,
                "source": source,
            }
        )

    return created_credentials
