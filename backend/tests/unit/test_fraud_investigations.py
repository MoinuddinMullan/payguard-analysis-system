"""Fraud scoring, append-only predictions, alert deduplication, FLAGGED hold/restore, and investigation state machine (§9 P6)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi.testclient import TestClient

from app.data_gen.generator import generate_demo_transactions
from app.ml.model_registry import clear_bundle_cache
from app.services.fraud_service import persist_prediction_outputs
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def _login_roles(client: TestClient, db: Any) -> dict[str, str]:
    ensure_default_settings(db)
    creds = seed_default_users(db)
    tokens: dict[str, str] = {}
    for c in creds:
        r = client.post("/api/auth/login", json={"email": c["email"], "password": c["password"]})
        assert r.status_code == 200
        tokens[c["role"]] = r.json()["access_token"]
    return tokens


def test_append_only_predictions_dedup_alerts_flagged_hold_and_state_machine(
    client: TestClient, in_memory_db: Any, tmp_path: Any, monkeypatch: Any
) -> None:
    monkeypatch.setenv("MODEL_DIRECTORY", str(tmp_path))
    from app.config import get_settings

    get_settings.cache_clear()
    clear_bundle_cache()
    try:
        tokens = _login_roles(client, in_memory_db)
        admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
        fraud_hdr = {"Authorization": f"Bearer {tokens['fraud_analyst']}"}
        fin_hdr = {"Authorization": f"Bearer {tokens['financial_analyst']}"}

        df = generate_demo_transactions(size=8000, days=30, seed=42, end_date="2026-12-09")
        for rec in df.to_dict("records"):
            rec["transaction_time"] = rec["transaction_time"].to_pydatetime()
            rec["created_at"] = rec["created_at"].to_pydatetime()
            rec["updated_at"] = rec["updated_at"].to_pydatetime()
            rec["latest_prediction"] = None
            in_memory_db["transactions"].insert_one(rec)

        # Train XGBoost + Isolation Forest and deploy both
        tr = client.post(
            "/api/models/train",
            headers=admin_hdr,
            json={
                "dataset": "synthetic_demo",
                "test_strategy": "time_based",
                "primary_metric": "pr_auc",
                "models": ["XGBoost", "Isolation Forest"],
                "run_sync": True,
            },
        )
        assert tr.status_code == 202
        models_res = client.get("/api/models", headers=admin_hdr).json()
        xgb_id = models_res["supervised"][0]["model_id"]
        if_id = models_res["anomaly"][0]["model_id"]
        client.post(f"/api/models/{xgb_id}/deploy", headers=admin_hdr, json={"note": "deploy xgb"})
        client.post(f"/api/models/{if_id}/deploy", headers=admin_hdr, json={"note": "deploy if"})

        # Pick a SUCCESS transaction and score twice with force=True -> append-only predictions!
        success_txn = in_memory_db["transactions"].find_one({"transaction_status": "SUCCESS"})
        assert success_txn is not None
        tid = success_txn["transaction_id"]

        p1 = client.post("/api/fraud/predict", headers=fraud_hdr, json={"transaction_id": tid, "force": True})
        assert p1.status_code == 200, p1.text
        p2 = client.post("/api/fraud/predict", headers=fraud_hdr, json={"transaction_id": tid, "force": True})
        assert p2.status_code == 200

        preds = list(in_memory_db["fraud_predictions"].find({"transaction_id": tid}))
        # 2 supervised + 2 anomaly = 4 append-only docs
        assert len(preds) == 4
        for p in preds:
            if p["prediction_type"] == "supervised_fraud_probability":
                assert p["anomaly_score"] is None
                assert p["fraud_probability"] is not None
            else:
                assert p["fraud_probability"] is None
                assert p["risk_score"] is None
                assert p["anomaly_score"] is not None

        # Simulate high-risk supervised output on a SUCCESS txn -> creates 1 alert, sets FLAGGED, creates case
        settings_doc = ensure_default_settings(in_memory_db)
        target_txn = in_memory_db["transactions"].find_one({"transaction_status": "SUCCESS", "transaction_id": {"$ne": tid}})
        assert target_txn is not None
        target_id = target_txn["transaction_id"]

        fake_high = {
            "supervised": {
                "model_id": xgb_id,
                "model_name": "XGBoost",
                "model_version": "1.0.0",
                "fraud_probability": 0.92,
                "risk_score": 92,
                "risk_level": "CRITICAL",
                "calibrated": True,
                "top_factors": [{"feature": "geo_jump_flag", "contribution": 1.2, "direction": "increases_risk"}],
                "inference_ms": 1.0,
                "feature_snapshot": {},
            },
            "anomaly": None,
        }
        r1 = persist_prediction_outputs(in_memory_db, txn_doc=target_txn, outputs=fake_high, eval_split="live", create_alert=True, settings_doc=settings_doc)
        # Re-score same txn -> still ONE alert (unique index dedupe)
        persist_prediction_outputs(in_memory_db, txn_doc=target_txn, outputs=fake_high, eval_split="live", create_alert=True, settings_doc=settings_doc)
        assert in_memory_db["fraud_alerts"].count_documents({"transaction_id": target_id}) == 1

        flagged_txn = in_memory_db["transactions"].find_one({"transaction_id": target_id})
        assert flagged_txn["transaction_status"] == "FLAGGED"
        assert flagged_txn["status_before_flag"] == "SUCCESS"

        case_id = r1["case"]["case_id"]
        # Verify financial_analyst cannot dispose (403)
        forb = client.patch(
            f"/api/investigations/{case_id}",
            headers=fin_hdr,
            json={"disposition": "CONFIRMED_FRAUD", "reason": "Blocked test attempt"},
        )
        assert forb.status_code == 403

        # Verify invalid transition OPEN -> CONFIRMED_FRAUD directly returns 409
        bad_trans = client.patch(
            f"/api/investigations/{case_id}",
            headers=fraud_hdr,
            json={"status": "CONFIRMED_FRAUD", "disposition": "CONFIRMED_FRAUD", "reason": "Skipping under review"},
        )
        assert bad_trans.status_code == 409

        # Transition OPEN -> UNDER_REVIEW
        detail_before = client.get(f"/api/investigations/{case_id}", headers=fraud_hdr).json()
        expected_ts = detail_before["case"]["updated_at"]
        rev = client.patch(
            f"/api/investigations/{case_id}",
            headers=fraud_hdr,
            json={"status": "UNDER_REVIEW", "expected_updated_at": expected_ts},
        )
        assert rev.status_code == 200
        assert rev.json()["status"] == "UNDER_REVIEW"

        # Stale expected_updated_at -> 409
        stale = client.patch(
            f"/api/investigations/{case_id}",
            headers=fraud_hdr,
            json={"priority": "LOW", "expected_updated_at": expected_ts},
        )
        assert stale.status_code == 409

        # Disposition without reason >= 10 chars -> 422
        short_reason = client.patch(
            f"/api/investigations/{case_id}",
            headers=fraud_hdr,
            json={"disposition": "FALSE_POSITIVE", "reason": "short"},
        )
        assert short_reason.status_code == 422

        # Disposition FALSE_POSITIVE -> restores status_before_flag (SUCCESS) and sets label_source="analyst_confirmed"
        fp_res = client.patch(
            f"/api/investigations/{case_id}",
            headers=fraud_hdr,
            json={"disposition": "FALSE_POSITIVE", "reason": "Verified genuine customer purchase via travel call."},
        )
        assert fp_res.status_code == 200
        assert fp_res.json()["disposition"] == "FALSE_POSITIVE"

        restored_txn = in_memory_db["transactions"].find_one({"transaction_id": target_id})
        assert restored_txn["transaction_status"] == "SUCCESS"
        assert restored_txn["is_fraud"] is False
        assert restored_txn["label_source"] == "analyst_confirmed"

        # FAILED transaction stays FAILED even when alerted (D-26)
        fail_txn = in_memory_db["transactions"].find_one({"transaction_status": "FAILED"})
        assert fail_txn is not None
        persist_prediction_outputs(in_memory_db, txn_doc=fail_txn, outputs=fake_high, eval_split="live", create_alert=True, settings_doc=settings_doc)
        fail_after = in_memory_db["transactions"].find_one({"transaction_id": fail_txn["transaction_id"]})
        assert fail_after["transaction_status"] == "FAILED"
    finally:
        get_settings.cache_clear()
        clear_bundle_cache()
