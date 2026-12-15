"""Password hashing (bcrypt), JWT management (PyJWT), and auth dependencies (Master Prompt §6.2)."""

from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import timedelta
from typing import Any

import bcrypt
import jwt
from bson import ObjectId
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.config import get_settings
from app.database.mongodb import get_db
from app.utils.errors import ForbiddenError, UnauthenticatedError
from app.utils.serialization import serialize_doc
from app.utils.timeutils import utc_now

_BCRYPT_ROUNDS = 12
# Generated once per module import for constant-time unknown-user login rejection.
_DUMMY_PASSWORD_HASH: str = bcrypt.hashpw(b"payguard-dummy-secret-check", bcrypt.gensalt(_BCRYPT_ROUNDS)).decode(
    "utf-8"
)

_bearer_scheme = HTTPBearer(auto_error=False)

_MUST_CHANGE_ALLOWED_PATHS = {
    "/api/auth/me",
    "/api/auth/change-password",
    "/api/auth/logout",
}


def hash_password(plain_password: str) -> str:
    if len(plain_password.encode("utf-8")) > 72:
        # bcrypt truncates at 72 bytes; reject overly long passwords explicitly
        raise ValueError("Password exceeds maximum 72-byte length.")
    salt = bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def verify_dummy_password(plain_password: str) -> None:
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def verify_password_hashing_works() -> None:
    """Startup self-test (Master Prompt §6.2) to fail loudly if bcrypt breaks."""
    probe = "PayGuardSelfTest!2026"
    hashed = hash_password(probe)
    if not verify_password(probe, hashed) or verify_password("wrong-password", hashed):
        raise RuntimeError("Password hashing self-test failed.")


def create_access_token(
    user_id: str,
    role: str,
    *,
    company_id: str | None = None,
    remember_me: bool = False,
) -> tuple[str, int, str, Any]:
    settings = get_settings()
    ttl_minutes = (
        settings.ACCESS_TOKEN_REMEMBER_MINUTES if remember_me else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    now = utc_now()
    exp = now + timedelta(minutes=ttl_minutes)
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if company_id:
        payload["company_id"] = company_id
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token, ttl_minutes * 60, jti, exp


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "role", "jti", "iat", "exp"]},
        )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise UnauthenticatedError("Session expired. Please sign in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthenticatedError("Invalid authentication token.") from exc


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthenticatedError("Authentication token is required.")

    payload = decode_access_token(credentials.credentials)
    jti = payload.get("jti")
    sub = payload.get("sub")

    if db["revoked_tokens"].find_one({"jti": jti}, {"_id": 1}):
        raise UnauthenticatedError("Session has been revoked. Please sign in again.")

    try:
        oid = ObjectId(sub)
    except Exception as exc:
        raise UnauthenticatedError("Invalid authentication subject.") from exc

    user_doc = db["users"].find_one({"_id": oid})
    if not user_doc or not user_doc.get("is_active", False):
        raise UnauthenticatedError("Account is inactive or unavailable.")
    if user_doc.get("status") == "suspended":
        raise UnauthenticatedError("This account is paused. Please contact PayGuard.")

    user = serialize_doc(user_doc)
    assert user is not None
    user.pop("password_hash", None)
    user["_token_jti"] = jti
    user["_token_exp"] = payload.get("exp")

    if user.get("must_change_password") and request.url.path not in _MUST_CHANGE_ALLOWED_PATHS:
        raise ForbiddenError("Password change required before accessing this resource.")

    return user


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def verify_ingest_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not x_api_key:
        raise UnauthenticatedError("Missing X-API-Key header.")
    raw_key = x_api_key.strip()
    parts = raw_key.split("_", 2)
    if len(parts) != 3 or parts[0] != "pg":
        raise UnauthenticatedError("Invalid API key.")
    prefix = parts[1]
    conn = db["company_connections"].find_one({"push_key_prefix": prefix})
    if not conn or not conn.get("push_key_hash"):
        raise UnauthenticatedError("Invalid API key.")
    presented_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(presented_hash, str(conn["push_key_hash"])):
        raise UnauthenticatedError("Invalid API key.")
    company = db["users"].find_one({"company_id": conn["company_id"]}, {"status": 1, "is_active": 1})
    if not company or company.get("status") == "suspended" or not company.get("is_active", True):
        raise UnauthenticatedError("Company account is paused.")
    return {
        "id": "system:ingest",
        "full_name": "PayGuard Push Key",
        "role": "system",
        "company_id": conn["company_id"],
        "prefix": conn["push_key_prefix"],
        "last4": conn["push_key_last4"],
    }


verify_ingest_api_key._payguard_permissions = ("api_key:ingest",)  # type: ignore[attr-defined]
