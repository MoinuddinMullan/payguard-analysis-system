from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone

import pandas as pd

from app.data_gen.profiles import DEVICE_TYPES, MERCHANTS, METHODS, PROVIDERS, STATES

UTC = timezone.utc


def generate_demo_transactions(size: int = 30000, days: int = 60, seed: int = 42, end_date: str | None = None, fraud_rate: float = 0.018, failure_rate: float = 0.048) -> pd.DataFrame:
    if size < 100:
        raise ValueError("size must be at least 100")
    if days < 1:
        raise ValueError("days must be at least 1")

    rng = random.Random(seed)
    end = pd.Timestamp(end_date).tz_localize("Asia/Kolkata") if end_date else pd.Timestamp.now(tz="Asia/Kolkata").normalize()
    start = end - pd.Timedelta(days=days)
    customer_count = max(1, round(size / 2.9))
    customers = [f"CUST-{index:04d}" for index in range(1, customer_count + 1)]

    rows: list[dict] = []
    first_fraud_pending = True
    for index in range(1, size + 1):
        customer_id = rng.choice(customers)
        merchant = rng.choice(MERCHANTS)
        method = rng.choice(METHODS)
        state = rng.choice(STATES)
        device_type = rng.choices(DEVICE_TYPES, weights=[62, 22, 16], k=1)[0]

        seconds = rng.randint(0, max(1, int((end - start).total_seconds())))
        transaction_time = start + timedelta(seconds=seconds)
        hour = transaction_time.hour
        if rng.random() < 0.25:
            hour = rng.choice([11, 12, 13, 19, 20, 21, 22])
            transaction_time = transaction_time.replace(hour=hour)

        amount_scale = merchant["avg_ticket"]
        amount = round(min(rng.lognormvariate(__import__('math').log(amount_scale), 0.75), 500000), 2)

        is_fraud = rng.random() < fraud_rate
        if is_fraud:
            amount *= rng.choice([1.0, 1.5, 2.5, 4.0])
            amount = round(min(amount, 500000), 2)

        status_roll = rng.random()
        if is_fraud:
            fraud_failure_probability = min(0.04, failure_rate * 0.9)
            if first_fraud_pending:
                status = "FAILED"
                first_fraud_pending = False
            else:
                status = "FAILED" if status_roll < fraud_failure_probability else ("PENDING" if status_roll < fraud_failure_probability + 0.012 else "SUCCESS")
        else:
            status = "FAILED" if status_roll < failure_rate else ("PENDING" if status_roll < failure_rate + 0.007 else "SUCCESS")

        failure_reason = None
        if status == "FAILED" and rng.random() > 0.03:
            failure_reason = rng.choice(["NETWORK_ERROR", "TIMEOUT", "INSUFFICIENT_FUNDS", "BANK_SERVER_ERROR", "LIMIT_EXCEEDED", "INVALID_DETAILS"])

        provider = PROVIDERS[0] if method in {"CREDIT_CARD", "DEBIT_CARD"} else (PROVIDERS[1] if method == "UPI" else PROVIDERS[2])
        utc_time = transaction_time.tz_convert(UTC).to_pydatetime()
        rows.append({
            "transaction_id": f"TXN-{984000 + index:06d}",
            "customer_id": customer_id,
            "merchant_id": merchant["merchant_id"],
            "merchant_name": merchant["merchant_name"],
            "merchant_category": merchant["category"],
            "device_id": f"DEV-{rng.getrandbits(16):04X}-{rng.choice(['MH','KA','DL','TN','TG','WB','GJ','UP','RJ','KL'])}",
            "device_type": device_type,
            "transaction_amount": amount,
            "currency": "INR",
            "transaction_time": utc_time,
            "payment_method": method,
            "provider_name": provider,
            "transaction_status": status,
            "failure_reason": failure_reason,
            "latency_ms": rng.randint(60, 1800) if rng.random() < 0.8 else None,
            "transaction_location": {"state": state, "city": None},
            "account_age_days": max(1, int(rng.lognormvariate(4.8, 1.1))),
            "previous_transaction_count": rng.randint(0, 250),
            "is_fraud": is_fraud,
            "label_source": "synthetic_generator",
            "data_source": "synthetic_demo",
            "created_at": utc_time,
            "updated_at": utc_time,
        })

    frame = pd.DataFrame(rows).sort_values("transaction_time").reset_index(drop=True)
    frame["transaction_id"] = [f"TXN-{984000 + index:06d}" for index in range(1, len(frame) + 1)]
    self_check_demo(frame)
    return frame


def self_check_demo(frame: pd.DataFrame) -> dict:
    if frame["transaction_id"].duplicated().any():
        raise ValueError("Duplicate transaction IDs")
    if (frame["transaction_amount"] < 0).any():
        raise ValueError("Negative transaction amount")
    if not frame.loc[frame["transaction_status"] != "FAILED", "failure_reason"].isna().all():
        raise ValueError("failure_reason present outside FAILED")

    fraud_rate = float(frame["is_fraud"].mean())
    failure_rate = float((frame["transaction_status"] == "FAILED").mean())
    fraud_by_status = frame.groupby("transaction_status", observed=True)["is_fraud"].mean()

    if not 0.013 <= fraud_rate <= 0.023:
        raise ValueError(f"Fraud rate outside tolerance: {fraud_rate:.4f}")
    if not 0.041 <= failure_rate <= 0.055:
        raise ValueError(f"Failure rate outside tolerance: {failure_rate:.4f}")

    for status in ("FAILED", "SUCCESS"):
        rate = float(fraud_by_status.get(status, 0.0))
        if not 0.005 <= rate <= 0.05:
            raise ValueError(f"Fraud rate by {status} outside tolerance: {rate:.4f}")

    return {"fraud_rate": fraud_rate, "failure_rate": failure_rate}


def dataset_fingerprint(frame: pd.DataFrame) -> str:
    payload = frame.to_csv(index=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
