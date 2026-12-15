"""M3 data-source, push-key, encryption, and CSV re-upload checks."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.services.connection_service import encrypt_credentials, decrypt_credentials
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def _register(client: TestClient, name: str, password: str) -> tuple[str, str]:
    response = client.post(
        "/api/auth/register",
        json={"company_name": name, "password": password, "confirm_password": password},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["access_token"], body["user"]["company_id"]


def test_push_key_ingest_encrypt_and_reupload(
    client: TestClient,
    in_memory_db: Any,
) -> None:
    ensure_default_settings(in_memory_db)
    seed_default_users(in_memory_db)
    token, company_id = _register(client, "M3 Company", "M3Password!2026")
    headers = {"Authorization": f"Bearer {token}"}

    encrypted = encrypt_credentials({"key_id": "rzp_test_1234", "key_secret": "TopSecret9876"})
    decrypted = decrypt_credentials(encrypted)
    assert decrypted["key_secret"] == "TopSecret9876"

    key_response = client.post("/api/connections/push-key", headers=headers)
    assert key_response.status_code == 200, key_response.text
    raw_key = key_response.json()["key"]

    ingest = client.post(
        "/api/transactions/ingest",
        headers={"X-API-Key": raw_key},
        json={
            "transaction_id": "TXN-M3-PUSH",
            "customer_id": "CUST-M3-PUSH",
            "merchant_name": "M3 Merchant",
            "transaction_amount": 1250.0,
            "transaction_time": "2026-03-15T10:30:00Z",
            "payment_method": "UPI",
            "transaction_status": "SUCCESS",
        },
    )
    assert ingest.status_code == 200, ingest.text
    txn = in_memory_db["transactions"].find_one({"transaction_id": "TXN-M3-PUSH"})
    assert txn is not None
    assert txn["company_id"] == company_id
    assert txn["data_source"] == "ingest_api"

    csv_bytes = (
        b"payment_date,amount,status,payment_method,merchant,payment_id\n"
        b"2026-03-01 10:30,1500.00,Success,UPI,M3 Store,PAY-ONE\n"
    )
    first = client.post(
        "/api/transactions/import",
        headers=headers,
        files={"file": ("march.csv", csv_bytes, "text/csv")},
    )
    assert first.status_code == 200, first.text

    second = client.post(
        "/api/transactions/import",
        headers=headers,
        files={"file": ("march-copy.csv", csv_bytes, "text/csv")},
    )
    assert second.status_code == 200, second.text
