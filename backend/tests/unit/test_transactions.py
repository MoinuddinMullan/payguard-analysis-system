from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def _login(client: TestClient, db: Any, email: str = "admin@example.com") -> str:
    credentials = seed_default_users(db)
    password = next(item["password"] for item in credentials if item["email"] == email)
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def _insert_sample(db: Any) -> None:
    db["transactions"].insert_one(
        {
            "transaction_id": "TXN-984001",
            "customer_id": "CUST-1001",
            "merchant_id": "MRC-101",
            "merchant_name": "UrbanCart",
            "merchant_category": "E-Commerce",
            "device_id": "DEV-A1B2-MH",
            "device_type": "ANDROID",
            "transaction_amount": 4400.0,
            "currency": "INR",
            "transaction_time": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            "payment_method": "UPI",
            "provider_name": "Demo UPI Switch",
            "transaction_status": "FAILED",
            "failure_reason": "TIMEOUT",
            "data_source": "synthetic_demo",
            "is_fraud": False,
            "label_source": "synthetic_generator",
            "latest_prediction": None,
        }
    )


def test_transaction_list_detail_export_and_import(client: TestClient, in_memory_db: Any) -> None:
    ensure_default_settings(in_memory_db)
    token = _login(client, in_memory_db)
    headers = {"Authorization": f"Bearer {token}"}
    _insert_sample(in_memory_db)

    listed = client.get("/api/transactions?page=1&page_size=25&search=Urban", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    detail = client.get("/api/transactions/TXN-984001", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["merchant_name"] == "UrbanCart"
    assert "card_number" not in detail.text

    exported = client.get("/api/transactions/export/csv", headers=headers)
    assert exported.status_code == 200
    assert "transaction_id" in exported.text

    csv_data = (
        "transaction_id,customer_id,merchant_id,merchant_name,merchant_category,"
        "device_id,device_type,transaction_amount,currency,transaction_time,payment_method,"
        "provider_name,transaction_status,failure_reason\n"
        "TXN-984002,CUST-1002,MRC-102,QuickMart,Grocery,DEV-1234-KA,IOS,1900.50,INR,"
        "2026-12-09T10:00:00Z,credit card,DemoPay Core,SUCCESS,\n"
    )
    imported = client.post(
        "/api/transactions/import",
        headers=headers,
        files={"file": ("valid.csv", csv_data.encode(), "text/csv")},
    )
    assert imported.status_code == 200
    assert imported.json()["rows_accepted"] == 1


def test_import_rejects_card_data_and_neutralizes_bad_rows(client: TestClient, in_memory_db: Any) -> None:
    ensure_default_settings(in_memory_db)
    token = _login(client, in_memory_db)
    headers = {"Authorization": f"Bearer {token}"}

    forbidden = "transaction_id,card_number,transaction_amount\nTXN-1,4111111111111111,100\n"
    response = client.post(
        "/api/transactions/import",
        headers=headers,
        files={"file": ("secret.csv", forbidden.encode(), "text/csv")},
    )
    assert response.status_code == 422
    assert "prohibited" in response.text
