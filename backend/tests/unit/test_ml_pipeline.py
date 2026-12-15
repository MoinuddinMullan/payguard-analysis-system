"""Comprehensive ML pipeline tests: parity, leakage guards, calibration, registry, deploy & rollback (§9 P5)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.data_gen.generator import generate_demo_transactions
from app.ml.feature_engineering import (
    FORBIDDEN_FEATURES,
    MODEL_FEATURES,
    NUMERIC_FEATURES,
    assert_feature_bundle_safe,
    batch_features,
    online_features,
)
from app.ml.model_registry import clear_bundle_cache, load_model_bundle
from app.ml.train import _split_dataframe, execute_training_experiment
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def _seed_ml_rows(db: Any, size: int = 8000) -> pd.DataFrame:
    demo_cid = (db["users"].find_one({"is_demo": True}) or {}).get("company_id", "CMP-0001")
    df = generate_demo_transactions(size=size, days=30, seed=42, end_date="2026-12-09")
    records = df.to_dict("records")
    for rec in records:
        rec["transaction_time"] = rec["transaction_time"].to_pydatetime()
        rec["created_at"] = rec["created_at"].to_pydatetime()
        rec["updated_at"] = rec["updated_at"].to_pydatetime()
        rec["company_id"] = demo_cid
        rec["latest_prediction"] = None
    db["transactions"].insert_many(records)
    return df


def test_batch_vs_online_feature_parity_over_200_rows(in_memory_db: Any) -> None:
    df = _seed_ml_rows(in_memory_db, size=1000)
    batch_df = batch_features(df)

    # Sample 210 transactions across the timeline and compare online_features vs batch_features
    sample_indices = np.linspace(0, len(df) - 1, num=210, dtype=int)
    for idx in sample_indices:
        row_dict = df.iloc[idx].to_dict()
        row_dict["transaction_time"] = row_dict["transaction_time"].to_pydatetime()
        online_df = online_features(in_memory_db, row_dict)

        for col in NUMERIC_FEATURES:
            b_val = float(batch_df.iloc[idx][col])
            o_val = float(online_df.iloc[0][col])
            assert abs(b_val - o_val) < 1e-6, f"Parity mismatch at idx={idx}, col={col}: batch={b_val} online={o_val}"
        for col in ("payment_method", "merchant_category", "device_type"):
            assert str(batch_df.iloc[idx][col]) == str(online_df.iloc[0][col])


def test_split_ordering_and_fit_on_train_only(in_memory_db: Any) -> None:
    df = _seed_ml_rows(in_memory_db, size=8000)
    feat_df = batch_features(df)
    train_df, val_df, test_df, leakage_warn = _split_dataframe(feat_df, "time_based")
    assert leakage_warn is False
    assert train_df["transaction_time"].max() <= val_df["transaction_time"].min()
    assert val_df["transaction_time"].max() <= test_df["transaction_time"].min()

    # Check preprocessing scaler mean equals train split mean (fit-on-train-only)
    from app.ml.preprocessing import build_preprocessor

    pre = build_preprocessor(scale_numeric=True)
    pre.fit(train_df[MODEL_FEATURES])
    scaler = pre.named_transformers_["numeric"].named_steps["scale"]
    expected_amount_mean = float(train_df["amount"].mean())
    assert abs(float(scaler.mean_[0]) - expected_amount_mean) < 1e-6


def test_end_to_end_training_registry_sha_deploy_and_rollback(client: TestClient, in_memory_db: Any, tmp_path: Any, monkeypatch: Any) -> None:
    monkeypatch.setenv("MODEL_DIRECTORY", str(tmp_path))
    from app.config import get_settings

    get_settings.cache_clear()
    clear_bundle_cache()
    try:
        ensure_default_settings(in_memory_db)
        creds = seed_default_users(in_memory_db)
        admin_pw = next(c["password"] for c in creds if c["email"] == "admin@example.com")
        token = client.post("/api/auth/login", json={"email": "admin@example.com", "password": admin_pw}).json()["access_token"]
        hdr = {"Authorization": f"Bearer {token}"}

        _seed_ml_rows(in_memory_db, size=8000)

        # Train LR, XGBoost, Isolation Forest, and DBSCAN via API (run_sync=True for deterministic test)
        res = client.post(
            "/api/models/train",
            headers=hdr,
            json={
                "dataset": "synthetic_demo",
                "test_strategy": "time_based",
                "primary_metric": "pr_auc",
                "models": ["Logistic Regression", "XGBoost", "Isolation Forest", "DBSCAN"],
                "run_sync": True,
            },
        )
        assert res.status_code == 202, res.text
        exp_id = res.json()["experiment_id"]

        exp = client.get(f"/api/models/experiments/{exp_id}", headers=hdr).json()
        assert exp["status"] == "COMPLETED"
        assert exp["progress"] == 100

        models_data = client.get("/api/models", headers=hdr).json()
        sup_list = models_data["supervised"]
        anom_list = models_data["anomaly"]
        assert len(sup_list) == 2
        assert len(anom_list) == 2

        for m in sup_list:
            assert_feature_bundle_safe(m["feature_list"])
            assert FORBIDDEN_FEATURES.isdisjoint(set(m["feature_list"]))

        dbscan_reg = next(a for a in anom_list if a["model_name"] == "DBSCAN")
        assert dbscan_reg["status"] == "NOT_DEPLOYABLE"
        assert dbscan_reg["deployable"] is False

        # Deploying DBSCAN must be rejected (409)
        bad_deploy = client.post(f"/api/models/{dbscan_reg['model_id']}/deploy", headers=hdr, json={"note": "try"})
        assert bad_deploy.status_code == 409

        # Deploy LR then XGBoost, verify rollback returns LR to READY and back to DEPLOYED
        lr_id = next(s["model_id"] for s in sup_list if s["model_name"] == "Logistic Regression")
        xgb_id = next(s["model_id"] for s in sup_list if s["model_name"] == "XGBoost")
        assert client.post(f"/api/models/{lr_id}/deploy", headers=hdr, json={"note": "v1"}).status_code == 200
        assert client.post(f"/api/models/{xgb_id}/deploy", headers=hdr, json={"note": "v2"}).status_code == 200

        active = client.get("/api/models/active", headers=hdr).json()
        assert active["active_supervised"]["model_id"] == xgb_id

        # Rollback to LR
        assert client.post(f"/api/models/{lr_id}/deploy", headers=hdr, json={"note": "rollback"}).status_code == 200
        active_after = client.get("/api/models/active", headers=hdr).json()
        assert active_after["active_supervised"]["model_id"] == lr_id

        # Verify SHA-256 tamper protection
        reg_doc, _ = load_model_bundle(in_memory_db, lr_id)
        artifact_file = tmp_path / reg_doc["artifact_path"]
        artifact_file.write_bytes(b"corrupted-model-bytes")
        clear_bundle_cache()
        try:
            load_model_bundle(in_memory_db, lr_id)
        except Exception as exc:
            assert "SHA-256" in str(exc)
        else:
            raise AssertionError("Corrupted model artifact loaded without SHA-256 failure!")

        # CSV comparison export
        cmp_csv = client.get("/api/models/compare?family=supervised&format=csv", headers=hdr)
        assert cmp_csv.status_code == 200
        assert "pr_auc" in cmp_csv.text
    finally:
        get_settings.cache_clear()
        clear_bundle_cache()
