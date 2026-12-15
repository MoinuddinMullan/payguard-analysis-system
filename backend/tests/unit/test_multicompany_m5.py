"""M5 admin company-management and masked connection tests."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.security.auth import hash_password
from app.services.settings_service import ensure_default_settings


def test_admin_company_detail_pause_reset_and_masked_connection(client: TestClient, in_memory_db: Any) -> None:
    ensure_default_settings(in_memory_db)
    now = datetime.now(timezone.utc)
    in_memory_db["users"].insert_many(
        [
            {
                "full_name": "Admin",
                "username": "admin",
                "username_lower": "admin",
                "email": "admin@example.com",
                "company_id": None,
                "password_hash": hash_password("AdminPassword!2026"),
                "role": "admin",
                "status": "active",
                "is_demo": False,
                "is_active": True,
                "created_at": now,
            }
        ]
    )
    login = client.post("/api/auth/login", json={"username": "admin", "password": "AdminPassword!2026"})
    assert login.status_code == 200, login.text
    admin_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    reg = client.post(
        "/api/auth/register",
        json={
            "company_name": "Managed Co",
            "password": "ManagedPassword!2026",
            "confirm_password": "ManagedPassword!2026",
        },
    )
    assert reg.status_code == 201
    company_id = reg.json()["user"]["company_id"]

    in_memory_db["company_connections"].update_one(
        {"company_id": company_id},
        {"$set": {
            "gateway": "Razorpay",
            "credentials_encrypted": "ENCRYPTED-MUST-NOT-LEAK",
            "credentials_last4": "9A2F",
            "status": "connected",
            "push_key_last4": "B7C1",
            "push_key_hash": "hash-must-not-leak",
            "pii_salt": "a" * 64,
        }},
    )

    detail = client.get(f"/api/companies/{company_id}", headers=admin_headers)
    assert detail.status_code == 200, detail.text
    detail_text = detail.text
    assert "ENCRYPTED-MUST-NOT-LEAK" not in detail_text
    assert "hash-must-not-leak" not in detail_text
    assert "9A2F" in detail_text

    pause = client.post(f"/api/companies/{company_id}/pause", headers=admin_headers)
    assert pause.status_code == 200
    assert pause.json()["status"] == "suspended"

    reset = client.post(f"/api/companies/{company_id}/reset-password", headers=admin_headers)
    assert reset.status_code == 200
    assert reset.json()["must_change_password"] is True
    assert reset.json()["temporary_password"]
