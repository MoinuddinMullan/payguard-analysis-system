"""Multi-company M1 tests: company registration, login/pause behavior, and idempotent migration."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.security.auth import hash_password
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users
from scripts.migrate_to_multitenant import migrate_to_multitenant


def test_company_registration_validation_rate_limit_and_forced_role(
    client: TestClient, in_memory_db: Any
) -> None:
    ensure_default_settings(in_memory_db)
    seed_default_users(in_memory_db)

    # Reserved names rejected (422)
    for reserved in ("admin", "Administrator", "PayGuard", "support", "payguard   demo"):
        r = client.post(
            "/api/auth/register",
            json={
                "company_name": reserved,
                "password": "StrongPassword!99",
                "confirm_password": "StrongPassword!99",
            },
        )
        assert r.status_code == 422, f"{reserved} -> {r.text}"

    # Password validation: too short or contains company name
    r_short = client.post(
        "/api/auth/register",
        json={"company_name": "Acme Traders", "password": "Short!1", "confirm_password": "Short!1"},
    )
    assert r_short.status_code == 422

    r_contains = client.post(
        "/api/auth/register",
        json={
            "company_name": "Acme Traders",
            "password": "myAcme Traders99",
            "confirm_password": "myAcme Traders99",
        },
    )
    assert r_contains.status_code == 422

    # Valid registration forces role="company" even if attacker injects role="admin"
    ok = client.post(
        "/api/auth/register",
        json={
            "company_name": "Acme   Traders ",
            "password": "SafePassword!2026",
            "confirm_password": "SafePassword!2026",
            "role": "admin",
        },
    )
    assert ok.status_code == 201, ok.text
    body = ok.json()
    assert body["user"]["role"] == "company"
    assert body["user"]["company_name"] == "Acme Traders"
    assert body["user"]["company_id"].startswith("CMP-")
    assert body["access_token"]

    cid = body["user"]["company_id"]
    conn = in_memory_db["company_connections"].find_one({"company_id": cid})
    assert conn is not None
    assert len(conn["pii_salt"]) >= 32

    # Case-insensitive & whitespace-collapsed duplicate rejected (409)
    dup = client.post(
        "/api/auth/register",
        json={
            "company_name": "acme traders",
            "password": "SafePassword!2026",
            "confirm_password": "SafePassword!2026",
        },
    )
    assert dup.status_code == 409
    assert "already taken" in dup.json()["error"]["message"].lower()


def test_register_rate_limit(client: TestClient, in_memory_db: Any) -> None:
    ensure_default_settings(in_memory_db)
    for idx in range(5):
        r = client.post(
            "/api/auth/register",
            json={
                "company_name": f"Rate Co {idx}",
                "password": "SafePassword!2026",
                "confirm_password": "SafePassword!2026",
            },
        )
        assert r.status_code == 201, r.text

    limited = client.post(
        "/api/auth/register",
        json={
            "company_name": "Rate Co Final",
            "password": "SafePassword!2026",
            "confirm_password": "SafePassword!2026",
        },
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"


def test_suspended_company_blocked_on_login_and_existing_token(
    client: TestClient, in_memory_db: Any
) -> None:
    ensure_default_settings(in_memory_db)
    reg = client.post(
        "/api/auth/register",
        json={
            "company_name": "Beta Retail",
            "password": "BetaPassword!2026",
            "confirm_password": "BetaPassword!2026",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    # Suspend company
    in_memory_db["users"].update_one({"username_lower": "beta retail"}, {"$set": {"status": "suspended"}})

    # Existing JWT immediately fails
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    # Wrong password -> generic 401; right password -> explicit paused message
    wrong = client.post("/api/auth/login", json={"username": "Beta Retail", "password": "WrongPassword!9"})
    assert wrong.status_code == 401
    assert wrong.json()["error"]["message"] == "Invalid company name or password."

    paused = client.post("/api/auth/login", json={"username": "Beta Retail", "password": "BetaPassword!2026"})
    assert paused.status_code == 403
    assert "paused" in paused.json()["error"]["message"].lower()


def test_migration_script_dry_run_and_idempotency(in_memory_db: Any) -> None:
    now = datetime.now(timezone.utc)
    # Seed legacy schema without company_id and with retired roles
    in_memory_db["users"].insert_many(
        [
            {
                "full_name": "Admin User",
                "email": "admin@example.com",
                "password_hash": hash_password("AdminPass!2026"),
                "role": "admin",
                "is_active": True,
                "created_at": now,
            },
            {
                "full_name": "Old Fraud Analyst",
                "email": "priya@example.com",
                "password_hash": hash_password("FraudPass!2026"),
                "role": "fraud_analyst",
                "is_active": True,
                "created_at": now,
            },
            {
                "full_name": "Old Viewer",
                "email": "viewer@example.com",
                "password_hash": hash_password("ViewerPass!2026"),
                "role": "viewer",
                "is_active": True,
                "created_at": now,
            },
        ]
    )
    in_memory_db["merchants"].insert_one(
        {
            "merchant_id": "MRC-101",
            "merchant_name": "UrbanCart",
            "category": "E-Commerce",
            "is_active": True,
            "created_at": now,
        }
    )
    in_memory_db["transactions"].insert_one(
        {
            "transaction_id": "TXN-984001",
            "customer_id": "CUST-1001",
            "transaction_amount": 1500.0,
            "currency": "INR",
            "transaction_time": now,
            "payment_method": "UPI",
            "transaction_status": "SUCCESS",
            "data_source": "synthetic_demo",
            "created_at": now,
        }
    )

    # Dry run changes nothing
    dry = migrate_to_multitenant(in_memory_db, dry_run=True)
    assert dry["demo_created"] is True
    assert dry["retired_users_removed"] == 2
    assert dry["backfilled"]["transactions"] == 1
    assert "company_id" not in in_memory_db["transactions"].find_one({"transaction_id": "TXN-984001"})

    # Real run
    res1 = migrate_to_multitenant(in_memory_db, dry_run=False, yes_i_am_sure=True)
    demo_cid = res1["demo_company_id"]
    assert res1["demo_created"] is True
    assert res1["retired_users_removed"] == 2
    assert res1["backfilled"]["transactions"] == 1
    assert in_memory_db["users"].count_documents({}) == 2
    assert in_memory_db["users"].find_one({"role": "admin"})["username_lower"] == "admin"
    assert in_memory_db["transactions"].find_one({"transaction_id": "TXN-984001"})["company_id"] == demo_cid
    assert in_memory_db["transactions"].find_one({"transaction_id": "TXN-984001"})["external_id"] == "TXN-984001"

    # Second run is strictly idempotent
    res2 = migrate_to_multitenant(in_memory_db, dry_run=False, yes_i_am_sure=True)
    assert res2["demo_created"] is False
    assert res2["retired_users_removed"] == 0
    assert res2["backfilled"]["transactions"] == 0
    assert in_memory_db["users"].count_documents({}) == 2
