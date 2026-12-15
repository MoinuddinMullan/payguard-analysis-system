"""M4 IST period presets and monthly history tests."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def test_month_boundary_history_and_presets(client: TestClient, in_memory_db: Any) -> None:
    ensure_default_settings(in_memory_db)
    seed_default_users(in_memory_db)
    reg = client.post(
        "/api/auth/register",
        json={
            "company_name": "History Co",
            "password": "HistoryPassword!2026",
            "confirm_password": "HistoryPassword!2026",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    company_id = reg.json()["user"]["company_id"]
    headers = {"Authorization": f"Bearer {token}"}

    in_memory_db["transactions"].insert_one(
        {
            "company_id": company_id,
            "transaction_id": "TXN-M4-APRIL",
            "external_id": "TXN-M4-APRIL",
            "customer_id": "CUST-M4",
            "merchant_id": "MRC-M4",
            "transaction_amount": 1000.0,
            "currency": "INR",
            "transaction_time": datetime(2026, 3, 31, 20, 0, tzinfo=timezone.utc),
            "payment_method": "UPI",
            "transaction_status": "SUCCESS",
            "data_source": "csv_upload",
            "created_at": datetime.now(timezone.utc),
        }
    )

    history = client.get("/api/analytics/history?year=2026", headers=headers)
    assert history.status_code == 200, history.text
    april = next(row for row in history.json()["months"] if row["month"] == "2026-04")
    assert april["payments"] == 1

    assert client.get("/api/transactions?range=month&month=2026-04", headers=headers).status_code == 200
    assert client.get("/api/transactions?range=this_month", headers=headers).status_code == 200
    assert client.get("/api/transactions?range=unknown", headers=headers).status_code == 422
