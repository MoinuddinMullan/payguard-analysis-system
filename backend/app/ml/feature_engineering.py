"""Leakage-safe feature engineering with single-source batch & online parity (§7.3)."""

from __future__ import annotations

import math
import statistics
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
from pymongo.database import Database

UTC = timezone.utc
IST = ZoneInfo("Asia/Kolkata")

NUMERIC_FEATURES: list[str] = [
    "amount",
    "log_amount",
    "amount_ratio_to_cust_mean",
    "amount_zscore",
    "hour_ist",
    "dow_ist",
    "is_night",
    "is_weekend",
    "account_age_days",
    "previous_transaction_count",
    "cust_txn_count_10m",
    "cust_txn_count_1h",
    "cust_txn_count_24h",
    "cust_amount_sum_1h",
    "cust_failed_count_24h",
    "secs_since_prev_txn",
    "is_new_device",
    "cust_distinct_devices_7d",
    "device_txn_count_prior",
    "state_is_home",
    "state_changed_vs_prev",
    "geo_jump_flag",
    "merchant_fail_rate_30d_prior",
    "merchant_txn_count_30d_prior",
]

CATEGORICAL_FEATURES: list[str] = [
    "payment_method",
    "merchant_category",
    "device_type",
]

MODEL_FEATURES: list[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# §7.3: strictly forbidden from any model's feature_list
FORBIDDEN_FEATURES: set[str] = {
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

CATEGORY_DEFAULT_TICKET: dict[str, float] = {
    "E-Commerce": 4000.0,
    "Grocery": 1700.0,
    "Travel": 15000.0,
    "Food Delivery": 650.0,
    "Electronics": 24000.0,
}


def _to_utc(val: Any) -> datetime:
    if isinstance(val, pd.Timestamp):
        dt = val.to_pydatetime()
    elif isinstance(val, datetime):
        dt = val
    else:
        s = str(val).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _extract_state(loc: Any) -> str | None:
    if isinstance(loc, dict):
        st = loc.get("state")
        return str(st) if st else None
    if isinstance(loc, str) and loc.strip():
        if loc.strip().startswith("{"):
            try:
                import ast

                parsed = ast.literal_eval(loc)
                if isinstance(parsed, dict) and parsed.get("state"):
                    return str(parsed["state"])
            except Exception:
                pass
        return loc.strip()
    return None


def compute_single_feature_row(
    *,
    txn: dict[str, Any],
    prior_customer_rows: list[dict[str, Any]],
    merchant_prior_total: int,
    merchant_prior_failed: int,
    cat_mean_amount: float | None = None,
) -> dict[str, Any]:
    """Single pure feature builder used by BOTH batch and online scoring paths."""
    now = _to_utc(txn["transaction_time"])
    ist_dt = now.astimezone(IST)
    amount = float(txn.get("transaction_amount") or 0.0)
    log_amount = math.log1p(max(0.0, amount))

    # Strict prior-only customer history (< now)
    prior = [r for r in prior_customer_rows if _to_utc(r["transaction_time"]) < now]
    prior.sort(key=lambda r: _to_utc(r["transaction_time"]))

    prior_amounts = [float(r.get("transaction_amount") or 0.0) for r in prior]
    if len(prior_amounts) >= 3:
        p_mean = statistics.mean(prior_amounts)
        p_std = statistics.stdev(prior_amounts) if len(prior_amounts) >= 2 else 0.0
    else:
        fallback = cat_mean_amount or CATEGORY_DEFAULT_TICKET.get(str(txn.get("merchant_category") or ""), 4000.0)
        p_mean = statistics.mean(prior_amounts) if prior_amounts else float(fallback)
        p_std = statistics.stdev(prior_amounts) if len(prior_amounts) >= 2 else 0.0

    amount_ratio = amount / max(0.01, p_mean)
    amount_zscore = (amount - p_mean) / max(1.0, p_std) if p_std > 0 else 0.0

    t_10m = now - timedelta(minutes=10)
    t_1h = now - timedelta(hours=1)
    t_24h = now - timedelta(hours=24)
    t_7d = now - timedelta(days=7)

    cnt_10m = 0
    cnt_1h = 0
    cnt_24h = 0
    amt_1h = 0.0
    failed_24h = 0
    devices_7d: set[str] = set()
    seen_devices: set[str] = set()
    device_prior_cnt = 0
    state_counter: Counter[str] = Counter()

    cur_device = str(txn.get("device_id") or "")
    for p in prior:
        pt = _to_utc(p["transaction_time"])
        p_amt = float(p.get("transaction_amount") or 0.0)
        p_dev = str(p.get("device_id") or "")
        if p_dev:
            seen_devices.add(p_dev)
            if p_dev == cur_device:
                device_prior_cnt += 1
        if pt >= t_10m:
            cnt_10m += 1
        if pt >= t_1h:
            cnt_1h += 1
            amt_1h += p_amt
        if pt >= t_24h:
            cnt_24h += 1
            if p.get("transaction_status") == "FAILED":
                failed_24h += 1
        if pt >= t_7d and p_dev:
            devices_7d.add(p_dev)
        p_state = _extract_state(p.get("transaction_location"))
        if p_state:
            state_counter[p_state] += 1

    if prior:
        prev_row = prior[-1]
        prev_time = _to_utc(prev_row["transaction_time"])
        secs = max(0.0, (now - prev_time).total_seconds())
        secs_since_prev = math.log1p(min(secs, 30 * 86400.0))
        prev_state = _extract_state(prev_row.get("transaction_location"))
    else:
        secs = None
        secs_since_prev = 0.0
        prev_state = None

    cur_state = _extract_state(txn.get("transaction_location"))
    home_state = state_counter.most_common(1)[0][0] if state_counter else cur_state
    state_is_home = 1 if (not cur_state or not home_state or cur_state == home_state) else 0
    state_changed = 1 if (prev_state is not None and cur_state is not None and cur_state != prev_state) else 0
    geo_jump = 1 if (state_changed == 1 and secs is not None and secs <= 7200.0) else 0

    is_new_device = 1 if (cur_device and cur_device not in seen_devices) or (not prior) else 0
    # When no prior transactions exist, is_new_device=1 if we treat first seen as new, consistent across batch & online!
    if not prior and not cur_device:
        is_new_device = 0

    merch_fail_rate = (merchant_prior_failed / merchant_prior_total) if merchant_prior_total > 0 else 0.0

    acct_age = txn.get("account_age_days")
    prev_cnt = txn.get("previous_transaction_count")
    if acct_age is None or (isinstance(acct_age, float) and math.isnan(acct_age)):
        acct_age = 365
    if prev_cnt is None or (isinstance(prev_cnt, float) and math.isnan(prev_cnt)):
        prev_cnt = len(prior)

    return {
        "amount": round(amount, 6),
        "log_amount": round(log_amount, 6),
        "amount_ratio_to_cust_mean": round(amount_ratio, 6),
        "amount_zscore": round(amount_zscore, 6),
        "hour_ist": int(ist_dt.hour),
        "dow_ist": int(ist_dt.weekday()),
        "is_night": 1 if 0 <= ist_dt.hour <= 5 else 0,
        "is_weekend": 1 if ist_dt.weekday() >= 5 else 0,
        "account_age_days": int(acct_age),
        "previous_transaction_count": int(prev_cnt),
        "cust_txn_count_10m": int(cnt_10m),
        "cust_txn_count_1h": int(cnt_1h),
        "cust_txn_count_24h": int(cnt_24h),
        "cust_amount_sum_1h": round(amt_1h, 6),
        "cust_failed_count_24h": int(failed_24h),
        "secs_since_prev_txn": round(secs_since_prev, 6),
        "is_new_device": int(is_new_device),
        "cust_distinct_devices_7d": int(len(devices_7d)),
        "device_txn_count_prior": int(device_prior_cnt),
        "state_is_home": int(state_is_home),
        "state_changed_vs_prev": int(state_changed),
        "geo_jump_flag": int(geo_jump),
        "merchant_fail_rate_30d_prior": round(merch_fail_rate, 6),
        "merchant_txn_count_30d_prior": int(merchant_prior_total),
        "payment_method": str(txn.get("payment_method") or "UPI"),
        "merchant_category": str(txn.get("merchant_category") or "E-Commerce"),
        "device_type": str(txn.get("device_type") or "ANDROID"),
    }


def batch_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Compute leakage-safe features over a DataFrame in chronological order."""
    if frame.empty:
        out = frame.copy()
        for col in MODEL_FEATURES:
            out[col] = pd.Series(dtype="float64" if col in NUMERIC_FEATURES else "object")
        return out

    data = frame.copy()
    data["_orig_order"] = range(len(data))
    data["transaction_time"] = pd.to_datetime(data["transaction_time"], utc=True)
    data = data.sort_values("transaction_time").reset_index(drop=True)

    # Pre-index customer and merchant histories in one chronological pass (O(N))
    from collections import deque

    cust_histories: dict[str, list[dict[str, Any]]] = {}
    merch_windows: dict[str, deque[tuple[datetime, bool]]] = {}
    computed_rows: list[dict[str, Any]] = []

    records = data.to_dict("records")
    for rec in records:
        cid = str(rec.get("customer_id") or "")
        mid = str(rec.get("merchant_id") or "")
        company_id = str(rec.get("company_id") or "")
        cust_key = (company_id, cid)
        merch_key = (company_id, mid)
        now = _to_utc(rec["transaction_time"])
        cutoff_30d = now - timedelta(days=30)

        # Prune merchant 30d window strictly before `now`
        mw = merch_windows.setdefault(merch_key, deque())
        while mw and mw[0][0] < cutoff_30d:
            mw.popleft()
        prior_m = [item for item in mw if item[0] < now]
        m_total = len(prior_m)
        m_failed = sum(1 for _, is_f in prior_m if is_f)

        prior_cust = cust_histories.get(cust_key, [])
        feats = compute_single_feature_row(
            txn=rec,
            prior_customer_rows=prior_cust,
            merchant_prior_total=m_total,
            merchant_prior_failed=m_failed,
        )
        computed_rows.append(feats)

        # Append current transaction AFTER computing its features
        cust_histories.setdefault(cust_key, []).append(
            {
                "transaction_time": now,
                "transaction_amount": rec.get("transaction_amount"),
                "transaction_status": rec.get("transaction_status"),
                "device_id": rec.get("device_id"),
                "transaction_location": rec.get("transaction_location"),
            }
        )
        mw.append((now, rec.get("transaction_status") == "FAILED"))

    feat_df = pd.DataFrame(computed_rows)
    for col in MODEL_FEATURES:
        data[col] = feat_df[col]
    data = data.sort_values("_orig_order").drop(columns=["_orig_order"]).reset_index(drop=True)
    return data


def online_features(db: Database, txn_doc: dict[str, Any]) -> pd.DataFrame:
    """Compute leakage-safe features for a single transaction from MongoDB prior history."""
    now = _to_utc(txn_doc["transaction_time"])
    cid = str(txn_doc.get("customer_id") or "")
    mid = txn_doc.get("merchant_id")
    company_id = txn_doc.get("company_id")
    cust_match: dict[str, Any] = {"customer_id": cid, "transaction_time": {"$lt": now}}
    if company_id:
        cust_match["company_id"] = company_id

    prior_cust = list(
        db["transactions"]
        .find(
            cust_match,
            {
                "transaction_time": 1,
                "transaction_amount": 1,
                "transaction_status": 1,
                "device_id": 1,
                "transaction_location": 1,
            },
        )
        .sort("transaction_time", 1)
    )

    m_total = 0
    m_failed = 0
    if mid:
        cutoff_30d = now - timedelta(days=30)
        merchant_match: dict[str, Any] = {"merchant_id": mid, "transaction_time": {"$gte": cutoff_30d, "$lt": now}}
        if company_id:
            merchant_match["company_id"] = company_id
        m_docs = db["transactions"].find(
            merchant_match,
            {"transaction_status": 1},
        )
        for m in m_docs:
            m_total += 1
            if m.get("transaction_status") == "FAILED":
                m_failed += 1

    feats = compute_single_feature_row(
        txn=txn_doc,
        prior_customer_rows=prior_cust,
        merchant_prior_total=m_total,
        merchant_prior_failed=m_failed,
    )
    return pd.DataFrame([feats])[MODEL_FEATURES]


def assert_feature_bundle_safe(feature_names: list[str]) -> None:
    invalid = []
    for feature in feature_names:
        if feature in FORBIDDEN_FEATURES or feature.startswith("latest_prediction"):
            invalid.append(feature)
    if invalid:
        raise ValueError(f"Forbidden model features: {sorted(invalid)}")
