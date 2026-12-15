"""Cross-cutting ★ domain-rule and security tests (§10 Testing Matrix)."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def test_no_code_path_derives_is_fraud_from_status_or_failure_reason() -> None:
    """★ Domain rule (2): static check that no backend code sets is_fraud from transaction_status or failure_reason."""
    app_dir = Path(__file__).resolve().parents[2] / "app"
    for py_file in app_dir.rglob("*.py"):
        src = py_file.read_text(encoding="utf-8")
        # Ensure no line assigns is_fraud from status/failure_reason
        for lineno, line in enumerate(src.splitlines(), start=1):
            low = line.lower()
            if "is_fraud" in low and ("transaction_status" in low or "failure_reason" in low):
                # Allow generator self-check cross-tab grouping or comment explanations
                if "groupby" in low or "#" in line.split("is_fraud")[0]:
                    continue
                raise AssertionError(f"Suspicious is_fraud/status coupling at {py_file}:{lineno}: {line.strip()}")


def test_nosql_injection_in_search_and_body_rejected_or_literal(client: TestClient, in_memory_db: Any) -> None:
    """★ Domain rule (10): NoSQL operators in query search or JSON keys are treated literally or rejected."""
    ensure_default_settings(in_memory_db)
    creds = seed_default_users(in_memory_db)
    admin_pw = next(c["password"] for c in creds if c["email"] == "admin@example.com")
    token = client.post("/api/auth/login", json={"email": "admin@example.com", "password": admin_pw}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {token}"}

    # Regex metacharacters in search should not crash or match everything
    res = client.get("/api/transactions?search=.*%24ne", headers=hdr)
    assert res.status_code == 200
    assert res.json()["total"] == 0

    # JSON keys starting with '$' rejected with 422
    bad_body = client.post("/api/investigations", headers=hdr, json={"$where": "1==1"})
    assert bad_body.status_code == 422


def test_failed_import_without_reason_keeps_null_and_neutralizes_csv_injection(client: TestClient, in_memory_db: Any) -> None:
    """★ Domain rule (8) & CSV injection protection."""
    ensure_default_settings(in_memory_db)
    creds = seed_default_users(in_memory_db)
    admin_pw = next(c["password"] for c in creds if c["email"] == "admin@example.com")
    token = client.post("/api/auth/login", json={"email": "admin@example.com", "password": admin_pw}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {token}"}

    csv_data = (
        "transaction_id,customer_id,merchant_id,merchant_name,transaction_amount,transaction_time,payment_method,transaction_status,failure_reason\n"
        "TXN-IMP-1,CUST-1001,MRC-101,=HYPERLINK(\"http://bad\"),500.0,2026-12-09T10:00:00Z,UPI,FAILED,\n"
    )
    imp = client.post("/api/transactions/import", headers=hdr, files={"file": ("no_reason.csv", csv_data.encode(), "text/csv")})
    assert imp.status_code == 200
    assert imp.json()["rows_accepted"] == 1

    txn = in_memory_db["transactions"].find_one({"transaction_id": "TXN-IMP-1"})
    assert txn["failure_reason"] is None

    exp = client.get("/api/transactions/export?range=90d", headers=hdr)
    assert exp.status_code == 200
    assert "'=HYPERLINK" in exp.text
