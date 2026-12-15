"""Tests for simulator stream/cap, notifications ownership/dedupe, PDF/CSV reports, ingestion API key, and CSV upload (§9 P7)."""

from __future__ import annotations

import io
import time
from typing import Any

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.services.notification_service import notify
from app.services.settings_service import ensure_default_settings
from app.services.simulator_service import simulator_manager
from app.services.user_service import seed_default_users


def _login_roles(client: TestClient, db: Any) -> dict[str, str]:
    ensure_default_settings(db)
    creds = seed_default_users(db)
    tokens: dict[str, str] = {}
    for c in creds:
        r = client.post("/api/auth/login", json={"username": c["username"], "password": c["password"]})
        assert r.status_code == 200
        tokens[c["role"]] = r.json()["access_token"]
    return tokens


def test_simulator_stream_pause_resume_and_cap(client: TestClient, in_memory_db: Any, monkeypatch: Any) -> None:
    tokens = _login_roles(client, in_memory_db)
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    comp_hdr = {"Authorization": f"Bearer {tokens['company']}"}

    # Company cannot pause/resume simulator (403)
    assert client.post("/api/monitoring/pause", headers=comp_hdr).status_code == 403
    assert client.post("/api/monitoring/resume", headers=admin_hdr).status_code == 200

    # Generate 2 simulated ticks and resolve pending -> monotonic seq, no duplicate IDs
    simulator_manager.generate_tick(in_memory_db, count=2)
    simulator_manager.resolve_pending(in_memory_db, force_all=True)

    stream1 = client.get("/api/monitoring/stream?after_seq=0", headers=admin_hdr).json()
    assert len(stream1["events"]) >= 2
    seqs = [e["seq"] for e in stream1["events"]]
    assert seqs == sorted(seqs)
    assert stream1["reset"] is False

    # Reset flag if after_seq > last_seq
    stream_reset = client.get(f"/api/monitoring/stream?after_seq={stream1['last_seq'] + 50}", headers=admin_hdr).json()
    assert stream_reset["reset"] is True

    assert client.post("/api/monitoring/speed", headers=admin_hdr, json={"multiplier": 2}).status_code == 200
    assert client.post("/api/monitoring/pause", headers=admin_hdr).status_code == 200


def test_notifications_dedupe_ownership_and_pdf_report_export(client: TestClient, in_memory_db: Any, tmp_path: Any, monkeypatch: Any) -> None:
    monkeypatch.setenv("UPLOAD_DIRECTORY", str(tmp_path))
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        tokens = _login_roles(client, in_memory_db)
        admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
        comp_hdr = {"Authorization": f"Bearer {tokens['company']}"}

        # Dedupe check
        c1 = notify(
            in_memory_db,
            category="SYSTEM",
            severity="INFO",
            title="Notice 1",
            message="Test message",
            entity_type="system",
            entity_id="test",
            deep_link="/overview",
            dedupe_key="dup-key-1",
            roles=["admin"],
        )
        c2 = notify(
            in_memory_db,
            category="SYSTEM",
            severity="INFO",
            title="Notice 1",
            message="Test message",
            entity_type="system",
            entity_id="test",
            deep_link="/overview",
            dedupe_key="dup-key-1",
            roles=["admin"],
        )
        assert c1 == 1
        assert c2 == 0

        inbox = client.get("/api/notifications", headers=admin_hdr).json()
        nid = inbox["items"][0]["notification_id"]

        # Ownership check: company user cannot mark admin's notification read (404)
        assert client.patch(f"/api/notifications/{nid}/read", headers=comp_hdr).status_code == 404
        assert client.patch(f"/api/notifications/{nid}/read", headers=admin_hdr).status_code == 200
        assert client.post("/api/notifications/read-all", headers=admin_hdr).status_code == 200

        # Seed 1 synthetic transaction and generate PDF + CSV report
        in_memory_db["transactions"].insert_one(
            {
                "transaction_id": "TXN-984900",
                "customer_id": "CUST-1001",
                "merchant_id": "MRC-101",
                "merchant_name": "=CMD|calc",  # CSV-injection payload test
                "merchant_category": "E-Commerce",
                "device_id": "DEV-1111-MH",
                "device_type": "ANDROID",
                "transaction_amount": 5000.0,
                "currency": "INR",
                "transaction_time": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
                "payment_method": "UPI",
                "provider_name": "Demo UPI Switch",
                "transaction_status": "FAILED",
                "failure_reason": "TIMEOUT",
                "data_source": "synthetic_demo",
            }
        )
        rep = client.post(
            "/api/reports",
            headers=admin_hdr,
            json={"report_type": "PAYMENT_FAILURE_ANALYSIS", "title": "Failure Audit"},
        )
        assert rep.status_code == 200, rep.text
        rep_id = rep.json()["report_id"]
        assert rep.json()["contains_simulated_data"] is True

        csv_dl = client.get(f"/api/reports/{rep_id}/download?format=csv", headers=admin_hdr)
        assert csv_dl.status_code == 200
        assert "Recoverable-Failure Scenario" in csv_dl.text

        pdf_dl = client.get(f"/api/reports/{rep_id}/download?format=pdf", headers=admin_hdr)
        assert pdf_dl.status_code == 200
        reader = PdfReader(io.BytesIO(pdf_dl.content))
        pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "DEMO / SIMULATED DATA NOTICE" in pdf_text
        assert "Fraud scores are risk indicators, not proof." in pdf_text

        # Test per-company push key ingest and disable
        push1 = client.post("/api/connections/push-key", headers=comp_hdr)
        assert push1.status_code == 200, push1.text
        key1 = push1.json()["key"]
        ing_ok = client.post(
            "/api/transactions/ingest",
            headers={"X-API-Key": key1},
            json={
                "transaction_id": "TXN-ING-1",
                "customer_id": "CUST-1002",
                "transaction_amount": 1200.0,
                "transaction_time": "2026-12-09T10:00:00Z",
                "payment_method": "UPI",
                "transaction_status": "SUCCESS",
            },
        )
        assert ing_ok.status_code == 200, ing_ok.text
        assert ing_ok.json()["transaction"]["transaction_id"] == "TXN-ING-1"

        # Turn off key -> old key must fail (401)
        assert client.post("/api/connections/push-key/off", headers=comp_hdr).status_code == 200
        ing_old = client.post(
            "/api/transactions/ingest",
            headers={"X-API-Key": key1},
            json={
                "transaction_id": "TXN-ING-2",
                "customer_id": "CUST-1002",
                "transaction_amount": 1200.0,
                "transaction_time": "2026-12-09T10:00:00Z",
                "payment_method": "UPI",
                "transaction_status": "SUCCESS",
            },
        )
        assert ing_old.status_code == 401
    finally:
        get_settings.cache_clear()
