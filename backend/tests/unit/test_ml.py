from __future__ import annotations

import pandas as pd

from app.ml.feature_engineering import FORBIDDEN_FEATURES, assert_feature_bundle_safe, batch_features


def test_forbidden_features_are_rejected() -> None:
    try:
        assert_feature_bundle_safe(["amount", "transaction_status"])
    except ValueError:
        pass
    else:
        raise AssertionError("transaction_status was accepted as a model feature")


def test_batch_features_are_leakage_safe_for_prior_history() -> None:
    frame = pd.DataFrame(
        [
            {
                "customer_id": "CUST-1001",
                "transaction_time": pd.Timestamp("2026-12-09T08:00:00Z"),
                "transaction_amount": 100.0,
                "account_age_days": 30,
                "previous_transaction_count": 2,
                "device_id": "DEV-1",
                "device_type": "ANDROID",
                "transaction_location": {"state": "Maharashtra"},
                "payment_method": "UPI",
                "merchant_category": "E-Commerce",
                "merchant_id": "MRC-101",
                "transaction_status": "SUCCESS",
            },
            {
                "customer_id": "CUST-1001",
                "transaction_time": pd.Timestamp("2026-12-09T09:00:00Z"),
                "transaction_amount": 300.0,
                "account_age_days": 30,
                "previous_transaction_count": 3,
                "device_id": "DEV-2",
                "device_type": "ANDROID",
                "transaction_location": {"state": "Maharashtra"},
                "payment_method": "UPI",
                "merchant_category": "E-Commerce",
                "merchant_id": "MRC-101",
                "transaction_status": "FAILED",
            },
        ]
    )
    result = batch_features(frame)
    second = result.iloc[-1]
    assert second["is_new_device"] == 1
    assert second["cust_txn_count_1h"] == 1
    assert second["cust_failed_count_24h"] == 0
    assert FORBIDDEN_FEATURES.isdisjoint({"amount", "hour_ist"})
