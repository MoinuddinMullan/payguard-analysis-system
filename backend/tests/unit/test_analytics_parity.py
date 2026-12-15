"""Independent pandas parity tests and RBAC trimming tests for analytics endpoints (§9 P4 & §10)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pandas as pd
from fastapi.testclient import TestClient

from app.data_gen.generator import generate_demo_transactions
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users
from app.utils.timeutils import IST, utc_now


def _login_all(client: TestClient, db: Any) -> dict[str, str]:
    ensure_default_settings(db)
    creds = seed_default_users(db)
    tokens: dict[str, str] = {}
    for c in creds:
        res = client.post("/api/auth/login", json={"username": c["username"], "password": c["password"]})
        assert res.status_code == 200
        tokens[c["role"]] = res.json()["access_token"]
    return tokens


def _seed_sample_dataset(db: Any, size: int = 1000) -> pd.DataFrame:
    demo_cid = (db["users"].find_one({"is_demo": True}) or {}).get("company_id", "CMP-0001")
    end_str = utc_now().astimezone(IST).strftime("%Y-%m-%d")
    df = generate_demo_transactions(size=size, days=20, seed=7, end_date=end_str)
    for rec in df.to_dict("records"):
        rec["transaction_time"] = rec["transaction_time"].to_pydatetime()
        rec["created_at"] = rec["created_at"].to_pydatetime()
        rec["updated_at"] = rec["updated_at"].to_pydatetime()
        rec["company_id"] = demo_cid
        rec["latest_prediction"] = None
        db["transactions"].insert_one(rec)
    return df


def test_analytics_overview_and_failures_match_independent_pandas(client: TestClient, in_memory_db: Any) -> None:
    tokens = _login_all(client, in_memory_db)
    df = _seed_sample_dataset(in_memory_db, size=1000)

    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    comp_hdr = {"Authorization": f"Bearer {tokens['company']}"}

    ov_resp = client.get("/api/analytics/overview?range=30d", headers=admin_hdr)
    assert ov_resp.status_code == 200, ov_resp.text
    ov = ov_resp.json()

    assert ov["scope"]["contains_simulated_data"] is True
    assert ov["kpis"]["total_transactions"]["value"] == len(df)
    succ = int((df["transaction_status"] == "SUCCESS").sum())
    fail = int((df["transaction_status"] == "FAILED").sum())
    assert ov["kpis"]["successful_payments"]["value"] == succ
    assert ov["kpis"]["failed_payments"]["value"] == fail
    expected_sr = round(succ / (succ + fail) * 100.0, 2)
    assert ov["kpis"]["success_rate"]["value"] == expected_sr
    assert ov["kpis"]["total_transaction_value"]["value"] == round(float(df["transaction_amount"].sum()), 2)
    assert ov["kpis"]["failed_payment_value"]["value"] == round(
        float(df.loc[df["transaction_status"] == "FAILED", "transaction_amount"].sum()), 2
    )
    assert ov["kpis"]["total_transactions"]["delta_pct"] is None  # previous period has 0 rows
    assert ov["recent_transactions"] is not None
    assert ov["latest_alerts"] is not None

    # Demo company overview also shows full demo analytics
    c_ov = client.get("/api/analytics/overview?range=30d", headers=comp_hdr).json()
    assert c_ov["recent_transactions"] is not None
    assert c_ov["scope"]["contains_simulated_data"] is True

    # Failures endpoint vs pandas
    fail_resp = client.get("/api/analytics/failures?range=30d", headers=admin_hdr)
    assert fail_resp.status_code == 200
    f_json = fail_resp.json()
    assert f_json["kpis"]["total_failed"]["value"] == fail
    assert len(f_json["heatmap"]["hourly"]) == 12


def test_customer_and_merchant_analytics_and_filter_options(client: TestClient, in_memory_db: Any) -> None:
    tokens = _login_all(client, in_memory_db)
    df = _seed_sample_dataset(in_memory_db, size=1000)
    hdr = {"Authorization": f"Bearer {tokens['company']}"}

    meta = client.get("/api/meta/filter-options", headers=hdr)
    assert meta.status_code == 200
    assert meta.json()["contains_simulated_data"] is True
    assert meta.json()["data_range"]["min"] is not None

    cust_resp = client.get("/api/analytics/customers?range=30d", headers=hdr)
    assert cust_resp.status_code == 200
    cust = cust_resp.json()
    assert cust["kpis"]["active_customers"]["value"] == int(df["customer_id"].nunique())
    assert cust["new_vs_returning"]["new"] == int(df["customer_id"].nunique())

    first_cid = cust["customers"]["items"][0]["customer_id"]
    prof = client.get(f"/api/analytics/customers/{first_cid}", headers=hdr)
    assert prof.status_code == 200
    assert prof.json()["customer_id"] == first_cid

    merch_resp = client.get("/api/analytics/merchants?range=30d", headers=hdr)
    assert merch_resp.status_code == 200
    merch = merch_resp.json()
    assert merch["kpis"]["active_merchants"] == int(df["merchant_id"].nunique())
    first_mid = merch["directory"]["items"][0]["merchant_id"]
    mdet = client.get(f"/api/analytics/merchants/{first_mid}", headers=hdr)
    assert mdet.status_code == 200
    assert mdet.json()["merchant"]["merchant_id"] == first_mid
