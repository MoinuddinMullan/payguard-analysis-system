"""Synchronous PyMongo client lifecycle and DB access (Master Prompt §6.1)."""

from __future__ import annotations

from pymongo import MongoClient
from pymongo.database import Database

from app.config import get_settings

_client: MongoClient | None = None
_db_override: Database | None = None


def set_db_override(db: Database | None) -> None:
    """Allow test suites to inject a test database cleanly."""
    global _db_override
    _db_override = db


def get_client() -> MongoClient:
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.MONGODB_URI:
            raise RuntimeError("MONGODB_URI is not configured in backend/.env.")
        _client = MongoClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=5000,
            appName="PayGuard",
        )
    return _client


def get_db() -> Database:
    if _db_override is not None:
        return _db_override
    settings = get_settings()
    return get_client()[settings.MONGODB_DATABASE]


def ping_db(db: Database | None = None) -> tuple[bool, str | None]:
    try:
        target = db if db is not None else get_db()
        target.command("ping")
        return True, None
    except Exception as exc:
        return False, type(exc).__name__


def close_client() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
