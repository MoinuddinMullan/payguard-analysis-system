"""Multi-company isolation proof for tenant-scoped routes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def _register(client: TestClient, name: str, password: str) -> tuple[str, str]:
    response = client.post(
        "/api/auth/register",
        json={
            "company_name": name,
            "password": password,
            "confirm_password": password,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["access_token"], body["user"]["company_id"]


def test_sentinel_isolation_across_tenant_routes(
    client: TestClient,
    in_memory_db: Any,
) -> None:
    ensure_default_settings(in_memory_db)
    seed_default_users(in_memory_db)

    token_a, company_a = _register(client, "Sentinel Alpha", "AlphaPassword!2026")
    token_b, company_b = _register(client, "Sentinel Beta", "BetaPassword!2026")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    now = datetime.now(timezone.utc)

    in_memory_db["transactions"].insert_many(
        [
            {
                "company_id": company_a,
                "transaction_id": "TXN-A-SENTINEL",
                "external_id": "TXN-A-SENTINEL",
                "customer_id": "CUST-A-SENTINEL",
                "merchant_id": "MRC-A-SENTINEL",
                "merchant_name": "Alpha Sentinel Merchant",
                "merchant_category": "E-Commerce",
                "transaction_amount": 1111.0,
                "currency": "INR",
                "transaction_time": now,
                "payment_method": "UPI",
                "transaction_status": "SUCCESS",
                "data_source": "csv_upload",
                "created_at": now,
            },
            {
                "company_id": company_b,
                "transaction_id": "TXN-B-SENTINEL",
                "external_id": "TXN-B-SENTINEL",
                "customer_id": "CUST-B-SENTINEL",
                "merchant_id": "MRC-B-SENTINEL",
                "merchant_name": "Beta Sentinel Merchant",
                "merchant_category": "Travel",
                "transaction_amount": 987654.0,
                "currency": "INR",
                "transaction_time": now - timedelta(hours=1),
                "payment_method": "CREDIT_CARD",
                "transaction_status": "FAILED",
                "failure_reason": "NETWORK_ERROR",
                "data_source": "ingest_api",
                "created_at": now,
            },
        ]
    )
    in_memory_db["fraud_alerts"].insert_many(
        [
            {
                "company_id": company_a,
                "alert_id": "ALT-A-SENTINEL",
                "transaction_id": "TXN-A-SENTINEL",
                "alert_source": "supervised",
                "severity": "MEDIUM",
                "status": "OPEN",
                "created_at": now,
            },
            {
                "company_id": company_b,
                "alert_id": "ALT-B-SENTINEL",
                "transaction_id": "TXN-B-SENTINEL",
                "alert_source": "supervised",
                "severity": "HIGH",
                "status": "OPEN",
                "created_at": now,
            },
        ]
    )
    in_memory_db["investigation_cases"].insert_many(
        [
            {
                "company_id": company_a,
                "case_id": "CASE-A-SENTINEL",
                "alert_id": "ALT-A-SENTINEL",
                "transaction_id": "TXN-A-SENTINEL",
                "priority": "MEDIUM",
                "status": "OPEN",
                "created_at": now,
                "notes": [],
            },
            {
                "company_id": company_b,
                "case_id": "CASE-B-SENTINEL",
                "alert_id": "ALT-B-SENTINEL",
                "transaction_id": "TXN-B-SENTINEL",
                "priority": "HIGH",
                "status": "OPEN",
                "created_at": now,
                "notes": [],
            },
        ]
    )
    in_memory_db["reports"].insert_many(
        [
            {
                "company_id": company_a,
                "report_id": "RPT-A-SENTINEL",
                "report_type": "DAILY_TRANSACTION_SUMMARY",
                "title": "Alpha report",
                "generated_by": "u-alpha",
                "status": "COMPLETED",
                "generated_at": now,
            },
            {
                "company_id": company_b,
                "report_id": "RPT-B-SENTINEL",
                "report_type": "DAILY_TRANSACTION_SUMMARY",
                "title": "Beta sentinel report",
                "generated_by": "u-beta",
                "status": "COMPLETED",
                "generated_at": now,
            },
        ]
    )

    list_response = client.get("/api/transactions", headers=headers_a)
    assert list_response.status_code == 200
    list_text = list_response.text
    assert "TXN-A-SENTINEL" in list_text
    assert "TXN-B-SENTINEL" not in list_text

    for path in (
        "/api/transactions/TXN-B-SENTINEL",
        "/api/fraud/alerts/ALT-B-SENTINEL",
        "/api/investigations/CASE-B-SENTINEL",
        "/api/reports/RPT-B-SENTINEL",
    ):
        assert client.get(path, headers=headers_a).status_code == 404, path

    alert_list = client.get("/api/fraud/alerts", headers=headers_a)
    assert alert_list.status_code == 200
    assert "ALT-B-SENTINEL" not in alert_list.text

    case_list = client.get("/api/investigations", headers=headers_a)
    assert case_list.status_code == 200
    assert "CASE-B-SENTINEL" not in case_list.text

    report_list = client.get("/api/reports", headers=headers_a)
    assert report_list.status_code == 200
    assert "RPT-B-SENTINEL" not in report_list.text
