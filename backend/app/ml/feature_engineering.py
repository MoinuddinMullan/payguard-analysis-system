from __future__ import annotations

import math
from datetime import timedelta

import pandas as pd

FORBIDDEN_FEATURES = {
    "transaction_status",
    "failure_reason",
    "status_before_flag",
    "is_fraud",
    "label_source",
    "latest_prediction",
    "data_source",
    "import_batch_id",
    "latency_ms",
    "transaction_id",
    "customer_id",
    "merchant_id",
    "device_id",
}


def batch_features(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    data["transaction_time"] = pd.to_datetime(data["transaction_time"], utc=True)
    data = data.sort_values(["customer_id", "transaction_time"])
    data["amount"] = data["transaction_amount"].astype(float)
    data["log_amount"] = data["amount"].clip(lower=0).map(lambda value: math.log1p(value))

    shifted = data.groupby("customer_id", group_keys=False)["amount"].shift(1)
    prior_mean = shifted.groupby(data["customer_id"]).expanding().mean().reset_index(level=0, drop=True)
    prior_std = shifted.groupby(data["customer_id"]).expanding().std().reset_index(level=0, drop=True)
    data["amount_ratio_to_cust_mean"] = data["amount"] / prior_mean.clip(lower=0.01)
    data["amount_zscore"] = (data["amount"] - prior_mean) / prior_std.clip(lower=1.0)
    data["amount_ratio_to_cust_mean"] = data["amount_ratio_to_cust_mean"].fillna(1.0)
    data["amount_zscore"] = data["amount_zscore"].fillna(0.0)

    ist = data["transaction_time"].dt.tz_convert("Asia/Kolkata")
    data["hour_ist"] = ist.dt.hour
    data["dow_ist"] = ist.dt.day_of_week
    data["is_night"] = ist.dt.hour.between(0, 5).astype(int)
    data["is_weekend"] = ist.dt.day_of_week.ge(5).astype(int)
    data["account_age_days"] = data["account_age_days"].fillna(365)
    data["previous_transaction_count"] = data["previous_transaction_count"].fillna(0)

    data["cust_txn_count_10m"] = 0
    data["cust_txn_count_1h"] = 0
    data["cust_txn_count_24h"] = 0
    data["cust_amount_sum_1h"] = 0.0
    data["cust_failed_count_24h"] = 0
    data["secs_since_prev_txn"] = 0.0
    data["is_new_device"] = 0
    data["cust_distinct_devices_7d"] = 0
    data["device_txn_count_prior"] = 0
    data["state_is_home"] = 1
    data["state_changed_vs_prev"] = 0
    data["geo_jump_flag"] = 0
    data["merchant_fail_rate_30d_prior"] = 0.0
    data["merchant_txn_count_30d_prior"] = 0

    for customer_id, group in data.groupby("customer_id", sort=False):
        indices = group.index
        seen_devices: set[str] = set()
        prev_time = None
        prev_state = None
        for pos, index in enumerate(indices):
            row = group.loc[index]
            now = row["transaction_time"]
            prior = group[group["transaction_time"] < now]
            data.at[index, "cust_txn_count_10m"] = int((prior["transaction_time"] >= now - timedelta(minutes=10)).sum())
            data.at[index, "cust_txn_count_1h"] = int((prior["transaction_time"] >= now - timedelta(hours=1)).sum())
            prior_24 = prior[prior["transaction_time"] >= now - timedelta(hours=24)]
            data.at[index, "cust_txn_count_24h"] = len(prior_24)
            data.at[index, "cust_amount_sum_1h"] = float(prior[prior["transaction_time"] >= now - timedelta(hours=1)]["amount"].sum())
            data.at[index, "cust_failed_count_24h"] = int((prior_24["transaction_status"] == "FAILED").sum())
            if prev_time is not None:
                seconds = max(0.0, (now - prev_time).total_seconds())
                data.at[index, "secs_since_prev_txn"] = math.log1p(seconds)
            device = row["device_id"]
            data.at[index, "is_new_device"] = int(device not in seen_devices)
            seen_devices.add(device)
            prior_devices = prior["device_id"] if len(prior) else prior
            data.at[index, "cust_distinct_devices_7d"] = len(set(prior_devices[prior["transaction_time"] >= now - timedelta(days=7)]) if len(prior) else [])
            data.at[index, "device_txn_count_prior"] = int((prior["device_id"] == device).sum())
            location = row.get("transaction_location")
            state = location.get("state") if isinstance(location, dict) else None
            data.at[index, "state_changed_vs_prev"] = int(prev_state is not None and state != prev_state)
            data.at[index, "geo_jump_flag"] = int(
                prev_state is not None and state != prev_state and prev_time is not None
                and (now - prev_time).total_seconds() <= 7200
            )
            prev_time, prev_state = now, state

    return data


def assert_feature_bundle_safe(feature_names: list[str]) -> None:
    invalid = []
    for feature in feature_names:
        if feature in FORBIDDEN_FEATURES or feature.startswith("latest_prediction"):
            invalid.append(feature)
    if invalid:
        raise ValueError(f"Forbidden model features: {sorted(invalid)}")
