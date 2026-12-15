from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def _login(client: TestClient, db: Any, role_email: str = "admin@example.com") -> str:
    ensure_default_settings(db)
    credentials = seed_default_users(db)
    password = next(item["password"] for item in credentials if item["email"] == role_email)
    response = client.post("/api/auth/login", json={"email": role_email, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_case_note_disposition_notification_and_report(client: TestClient, in_memory_db: Any) -> None:
    token = _login(client, in_memory_db)
    headers = {"Authorization": f"Bearer {token}"}
    in_memory_db["investigation_cases"].insert_one(
        {
            "case_id": "CASE-4001",
            "alert_id": "ALT-50001",
            "transaction_id": "TXN-984001",
            "status": "OPEN",
            "disposition": None,
            "priority": "HIGH",
            "notes": [],
            "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        }
    )
    updated = client.patch(
        "/api/investigations/CASE-4001",
        headers=headers,
        json={"status": "UNDER_REVIEW", "note": "Requires manual review", "disposition": "FALSE_POSITIVE"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "UNDER_REVIEW"
    assert updated.json()["disposition"] == "FALSE_POSITIVE"
    assert len(updated.json()["notes"]) == 1

    admin_doc = next(iter(in_memory_db["users"].find({"email": "admin@example.com"})))
    notification = in_memory_db["notifications"].insert_one(
        {
            "notification_id": "NTF-99001",
            "recipient_user_id": str(admin_doc["_id"]),
            "category": "SYSTEM",
            "severity": "INFO",
            "title": "Test",
            "message": "Test",
            "dedupe_key": "manual-test-99001",
            "is_read": False,
            "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        }
    )
    marked = client.patch("/api/notifications/read-all", headers=headers)
    assert marked.status_code == 200

    generated = client.post(
        "/api/reports",
        headers=headers,
        json={"report_type": "DAILY_TRANSACTION_SUMMARY", "title": "Test report"},
    )
    assert generated.status_code == 200
    report_id = generated.json()["report_id"]
    exported = client.get(f"/api/reports/{report_id}/download?format=csv", headers=headers)
    assert exported.status_code == 200
    assert "contains_simulated_data" in exported.text
