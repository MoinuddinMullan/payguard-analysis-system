"""Deterministic synthetic transaction generator with independent fraud & failure processes (§7.1)."""

from __future__ import annotations

import hashlib
import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

from app.data_gen.profiles import (
    DEVICE_TYPES,
    DEVICE_WEIGHTS,
    MERCHANTS,
    METHOD_TO_PROVIDERS,
    METHOD_WEIGHTS,
    METHODS,
    STATE_CITIES,
    STATE_CODES,
    STATES,
)

UTC = timezone.utc
IST = ZoneInfo("Asia/Kolkata")

# IST diurnal sampling weights (hours 0..23); peaks at 11-14 and 19-22 IST
_IST_HOUR_WEIGHTS = [
    1.2, 0.8, 0.6, 0.5, 0.6, 1.0,
    2.2, 3.8, 5.2, 6.8, 8.2, 9.6,
    10.2, 9.8, 8.8, 7.6, 7.4, 7.8,
    8.5, 10.4, 11.2, 10.6, 7.5, 3.6,
]

_METHOD_LIMITS = {
    "UPI": 100000.0,
    "WALLET": 50000.0,
    "DEBIT_CARD": 250000.0,
    "CREDIT_CARD": 500000.0,
    "NET_BANKING": 500000.0,
}

_ELECTRONICS_AND_TRAVEL = [m for m in MERCHANTS if m["category"] in ("Electronics", "Travel")]


def _pick_diurnal_ist_time(rng: random.Random, start_ist: datetime, days: int) -> datetime:
    day_offset = rng.randint(0, max(0, days - 1))
    base_day = (start_ist + timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
    # Slight weekend volume boost by resampling once on weekdays occasionally
    if base_day.weekday() < 5 and rng.random() < 0.10:
        day_offset = rng.randint(0, max(0, days - 1))
        base_day = (start_ist + timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
    hour = rng.choices(range(24), weights=_IST_HOUR_WEIGHTS, k=1)[0]
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    return base_day + timedelta(hours=hour, minutes=minute, seconds=second)


def _compute_status_and_reason(
    *,
    rng: random.Random,
    method: str,
    provider: str,
    amount: float,
    ist_dt: datetime,
    outage_start_ist: datetime,
    outage_end_ist: datetime,
    failure_rate: float,
    fraud_pattern: str | None,
    force_failed: bool = False,
) -> tuple[str, str | None]:
    # Card-testing attempts fail somewhat more often, but overall P(fraud|FAILED) stays <= 0.05
    if fraud_pattern == "card_testing_probe":
        fail_prob = 0.28
        pending_prob = 0.02
    else:
        fail_prob = failure_rate * 0.90
        if provider == "Demo NetBank Direct":
            fail_prob = max(fail_prob, 0.085)
            if outage_start_ist <= ist_dt <= outage_end_ist:
                fail_prob += 0.115
        elif method == "UPI" and 19 <= ist_dt.hour <= 22:
            fail_prob += 0.018
        if amount > 150000:
            fail_prob += 0.015
        fail_prob = min(0.28, fail_prob)
        pending_prob = 0.007

    roll = rng.random()
    if roll < fail_prob:
        status = "FAILED"
    elif roll < fail_prob + pending_prob:
        status = "PENDING"
    else:
        status = "SUCCESS"

    if status != "FAILED" and force_failed:
        status = "FAILED"
    if status != "FAILED":
        return status, None

    # ~3% of FAILED rows have unspecified failure_reason (spec Page 4)
    if rng.random() < 0.03:
        return status, None

    if provider == "Demo NetBank Direct":
        reason = rng.choices(
            ["BANK_SERVER_ERROR", "TIMEOUT", "INSUFFICIENT_FUNDS", "LIMIT_EXCEEDED"],
            weights=[46, 30, 16, 8],
            k=1,
        )[0]
    elif method == "UPI" and 19 <= ist_dt.hour <= 22:
        reason = rng.choices(
            ["NETWORK_ERROR", "INSUFFICIENT_FUNDS", "TIMEOUT", "BANK_SERVER_ERROR", "LIMIT_EXCEEDED"],
            weights=[44, 28, 14, 8, 6],
            k=1,
        )[0]
    elif amount > 80000:
        reason = rng.choices(
            ["LIMIT_EXCEEDED", "INSUFFICIENT_FUNDS", "BANK_SERVER_ERROR", "TIMEOUT", "INVALID_DETAILS"],
            weights=[35, 32, 14, 11, 8],
            k=1,
        )[0]
    elif method in ("CREDIT_CARD", "DEBIT_CARD"):
        reason = rng.choices(
            ["INSUFFICIENT_FUNDS", "INVALID_DETAILS", "NETWORK_ERROR", "TIMEOUT", "LIMIT_EXCEEDED", "BANK_SERVER_ERROR"],
            weights=[34, 18, 16, 12, 12, 8],
            k=1,
        )[0]
    else:
        reason = rng.choices(
            ["INSUFFICIENT_FUNDS", "NETWORK_ERROR", "TIMEOUT", "BANK_SERVER_ERROR", "LIMIT_EXCEEDED", "INVALID_DETAILS"],
            weights=[34, 22, 16, 14, 8, 6],
            k=1,
        )[0]
    return status, reason


def _latency_ms(rng: random.Random, provider: str, status: str) -> int | None:
    if rng.random() > 0.92:
        return None
    base = 180 if provider != "Demo NetBank Direct" else 420
    if status == "FAILED":
        base += rng.randint(250, 1400)
    elif status == "PENDING":
        base += rng.randint(400, 1800)
    else:
        base += rng.randint(30, 320)
    return min(5000, max(45, base))


def generate_demo_transactions(
    size: int = 30000,
    days: int = 60,
    seed: int = 42,
    end_date: str | None = None,
    fraud_rate: float = 0.018,
    failure_rate: float = 0.048,
) -> pd.DataFrame:
    if size < 100:
        raise ValueError("size must be at least 100")
    if days < 1:
        raise ValueError("days must be at least 1")

    rng = random.Random(seed)
    if end_date:
        end_ts = pd.Timestamp(end_date)
        if end_ts.tzinfo is None:
            end_ist_pd = end_ts.tz_localize("Asia/Kolkata")
        else:
            end_ist_pd = end_ts.tz_convert("Asia/Kolkata")
        # End of the requested IST day
        end_ist = end_ist_pd.to_pydatetime().replace(hour=23, minute=59, second=0, microsecond=0)
    else:
        now_ist = datetime.now(IST)
        end_ist = now_ist.replace(minute=0, second=0, microsecond=0)

    start_ist = end_ist - timedelta(days=days)
    # Deterministic outage window for Demo NetBank Direct: 4h on day (end - 5d)
    outage_day = max(start_ist + timedelta(days=1), end_ist - timedelta(days=5))
    outage_start_ist = outage_day.replace(hour=14, minute=0, second=0, microsecond=0)
    outage_end_ist = outage_day.replace(hour=18, minute=0, second=0, microsecond=0)

    customer_count = max(25, round(size / 2.92))
    customers: list[dict[str, Any]] = []
    for idx in range(1, customer_count + 1):
        home_state = rng.choice(STATES)
        code = STATE_CODES[home_state]
        num_devices = rng.choices([1, 2, 3], weights=[62, 28, 10], k=1)[0]
        devices = [
            (
                f"DEV-{rng.getrandbits(16):04X}-{code}",
                rng.choices(DEVICE_TYPES, weights=DEVICE_WEIGHTS, k=1)[0],
            )
            for _ in range(num_devices)
        ]
        # ~5% new accounts under 30 days
        if rng.random() < 0.05:
            account_age = rng.randint(1, 28)
        else:
            account_age = max(30, min(2000, int(rng.lognormvariate(5.1, 0.9))))
        pref_method = rng.choices(METHODS, weights=METHOD_WEIGHTS, k=1)[0]
        personal_scale = rng.lognormvariate(0.0, 0.45)
        customers.append(
            {
                "customer_id": f"CUST-{idx:04d}",
                "home_state": home_state,
                "devices": devices,
                "account_age_days": account_age,
                "pref_method": pref_method,
                "personal_scale": personal_scale,
                "prior_count_offset": rng.randint(0, 60) if account_age >= 30 else rng.randint(0, 4),
            }
        )

    rows: list[dict[str, Any]] = []
    has_failed_fraud = False

    def _emit_row(
        *,
        cust: dict[str, Any],
        merchant: dict[str, Any],
        method: str,
        device_id: str,
        device_type: str,
        state: str,
        amount: float,
        ist_dt: datetime,
        is_fraud: bool,
        fraud_pattern: str | None = None,
    ) -> None:
        nonlocal has_failed_fraud
        if ist_dt < start_ist:
            ist_dt = start_ist + timedelta(minutes=rng.randint(1, 60))
        if ist_dt > end_ist:
            ist_dt = end_ist - timedelta(minutes=rng.randint(1, 60))
        provider = rng.choice(METHOD_TO_PROVIDERS[method])
        status, reason = _compute_status_and_reason(
            rng=rng,
            method=method,
            provider=provider,
            amount=amount,
            ist_dt=ist_dt,
            outage_start_ist=outage_start_ist,
            outage_end_ist=outage_end_ist,
            failure_rate=failure_rate,
            fraud_pattern=fraud_pattern,
            force_failed=(is_fraud and not has_failed_fraud),
        )
        if is_fraud and status == "FAILED":
            has_failed_fraud = True
        latency = _latency_ms(rng, provider, status)
        utc_dt = ist_dt.astimezone(UTC)
        city = rng.choice(STATE_CITIES[state])
        rows.append(
            {
                "customer_id": cust["customer_id"],
                "merchant_id": str(merchant["merchant_id"]),
                "merchant_name": str(merchant["merchant_name"]),
                "merchant_category": str(merchant["category"]),
                "device_id": device_id,
                "device_type": device_type,
                "transaction_amount": round(max(1.0, min(500000.0, amount)), 2),
                "currency": "INR",
                "transaction_time": utc_dt,
                "payment_method": method,
                "provider_name": provider,
                "transaction_status": status,
                "failure_reason": reason,
                "latency_ms": latency,
                "transaction_location": {"state": state, "city": city},
                "account_age_days": cust["account_age_days"],
                "previous_transaction_count": cust["prior_count_offset"],
                "is_fraud": is_fraud,
                "label_source": "synthetic_generator",
                "data_source": "synthetic_demo",
                "created_at": utc_dt,
                "updated_at": utc_dt,
            }
        )

    # Reserve fraud events via realistic patterns (~1.8% total rows)
    target_fraud_rows = max(1, int(round(size * fraud_rate)))
    fraud_rows_emitted = 0

    while fraud_rows_emitted < target_fraud_rows and len(rows) < size - 15:
        pattern = rng.choices(
            ["velocity_burst", "new_device_spike", "geo_jump", "card_testing", "new_acct_high", "hard_fraud"],
            weights=[30, 24, 20, 6, 14, 6],
            k=1,
        )[0]
        cust = rng.choice(customers)
        base_ist = _pick_diurnal_ist_time(rng, start_ist, days)
        # Ensure we stay inside window
        if base_ist > end_ist - timedelta(hours=3):
            base_ist = end_ist - timedelta(hours=3)

        if pattern == "velocity_burst":
            burst_len = min(rng.randint(5, 8), max(2, target_fraud_rows - fraud_rows_emitted + 1))
            # Emit 1 legit baseline anchor slightly before if room, then escalating burst in <=10 min
            dev_id, dev_type = cust["devices"][0]
            base_amt = rng.uniform(1200, 3500) * cust["personal_scale"]
            for step in range(burst_len):
                if len(rows) >= size:
                    break
                t = base_ist + timedelta(seconds=step * rng.randint(40, 95))
                m = rng.choice(MERCHANTS)
                amt = base_amt * (1.35 ** step)
                _emit_row(
                    cust=cust,
                    merchant=m,
                    method=cust["pref_method"],
                    device_id=dev_id,
                    device_type=dev_type,
                    state=cust["home_state"],
                    amount=amt,
                    ist_dt=t,
                    is_fraud=True,
                )
                fraud_rows_emitted += 1

        elif pattern == "new_device_spike":
            m = rng.choice(MERCHANTS)
            other_state = rng.choice([s for s in STATES if s != cust["home_state"]])
            new_dev = f"DEV-{rng.getrandbits(16):04X}-{STATE_CODES[other_state]}"
            dev_type = rng.choice(DEVICE_TYPES)
            amt = float(m["avg_ticket"]) * cust["personal_scale"] * rng.uniform(3.2, 5.8)
            _emit_row(
                cust=cust,
                merchant=m,
                method=rng.choice(["CREDIT_CARD", "UPI", "NET_BANKING"]),
                device_id=new_dev,
                device_type=dev_type,
                state=cust["home_state"],
                amount=amt,
                ist_dt=base_ist,
                is_fraud=True,
            )
            fraud_rows_emitted += 1

        elif pattern == "geo_jump":
            dev_id, dev_type = cust["devices"][0]
            m1 = rng.choice(MERCHANTS)
            m2 = rng.choice(MERCHANTS)
            other_state = rng.choice([s for s in STATES if s != cust["home_state"]])
            # Legitimate prior txn in home state, then geo-jump within 30–95 mins
            if len(rows) < size - 1:
                _emit_row(
                    cust=cust,
                    merchant=m1,
                    method=cust["pref_method"],
                    device_id=dev_id,
                    device_type=dev_type,
                    state=cust["home_state"],
                    amount=float(m1["avg_ticket"]) * cust["personal_scale"],
                    ist_dt=base_ist,
                    is_fraud=False,
                )
            jump_t = base_ist + timedelta(minutes=rng.randint(25, 95))
            _emit_row(
                cust=cust,
                merchant=m2,
                method=rng.choice(METHODS),
                device_id=f"DEV-{rng.getrandbits(16):04X}-{STATE_CODES[other_state]}",
                device_type=rng.choice(DEVICE_TYPES),
                state=other_state,
                amount=float(m2["avg_ticket"]) * cust["personal_scale"] * rng.uniform(1.8, 3.8),
                ist_dt=jump_t,
                is_fraud=True,
            )
            fraud_rows_emitted += 1

        elif pattern == "card_testing":
            probe_count = min(rng.randint(3, 5), max(1, target_fraud_rows - fraud_rows_emitted))
            dev_id, dev_type = cust["devices"][0]
            for step in range(probe_count):
                if len(rows) >= size:
                    break
                t = base_ist + timedelta(seconds=step * rng.randint(25, 75))
                m = rng.choice(MERCHANTS)
                _emit_row(
                    cust=cust,
                    merchant=m,
                    method=rng.choice(["CREDIT_CARD", "DEBIT_CARD"]),
                    device_id=dev_id,
                    device_type=dev_type,
                    state=cust["home_state"],
                    amount=rng.uniform(1.0, 49.0),
                    ist_dt=t,
                    is_fraud=True,
                    fraud_pattern="card_testing_probe",
                )
                fraud_rows_emitted += 1
            if len(rows) < size and fraud_rows_emitted < target_fraud_rows:
                m = rng.choice(_ELECTRONICS_AND_TRAVEL)
                _emit_row(
                    cust=cust,
                    merchant=m,
                    method="CREDIT_CARD",
                    device_id=dev_id,
                    device_type=dev_type,
                    state=cust["home_state"],
                    amount=rng.uniform(28000, 95000),
                    ist_dt=base_ist + timedelta(minutes=6),
                    is_fraud=True,
                )
                fraud_rows_emitted += 1

        elif pattern == "new_acct_high":
            new_custs = [c for c in customers if c["account_age_days"] <= 14]
            c_target = rng.choice(new_custs) if new_custs else cust
            m = rng.choice(_ELECTRONICS_AND_TRAVEL)
            dev_id, dev_type = c_target["devices"][0]
            _emit_row(
                cust=c_target,
                merchant=m,
                method=rng.choice(["CREDIT_CARD", "UPI", "NET_BANKING"]),
                device_id=dev_id,
                device_type=dev_type,
                state=c_target["home_state"],
                amount=float(m["avg_ticket"]) * rng.uniform(1.8, 3.6),
                ist_dt=base_ist,
                is_fraud=True,
            )
            fraud_rows_emitted += 1

        else:  # hard_fraud (~6% without overt signature)
            m = rng.choice(MERCHANTS)
            dev_id, dev_type = cust["devices"][0]
            _emit_row(
                cust=cust,
                merchant=m,
                method=cust["pref_method"],
                device_id=dev_id,
                device_type=dev_type,
                state=cust["home_state"],
                amount=float(m["avg_ticket"]) * cust["personal_scale"] * rng.uniform(0.9, 1.5),
                ist_dt=base_ist,
                is_fraud=True,
            )
            fraud_rows_emitted += 1

    # Fill remaining rows with legitimate activity (including ~1.5% benign anomaly mimics)
    while len(rows) < size:
        cust = rng.choice(customers)
        m = rng.choice(MERCHANTS)
        ist_dt = _pick_diurnal_ist_time(rng, start_ist, days)
        method = cust["pref_method"] if rng.random() < 0.72 else rng.choices(METHODS, weights=METHOD_WEIGHTS, k=1)[0]
        dev_id, dev_type = rng.choice(cust["devices"])
        state = cust["home_state"]
        amt = rng.lognormvariate(math.log(float(m["avg_ticket"]) * cust["personal_scale"]), 0.65)
        amt = min(amt, _METHOD_LIMITS[method])

        # ~1.5% benign mimicry (new phone or traveller) so problem isn't trivially separable
        if rng.random() < 0.015:
            if rng.random() < 0.5:
                dev_id = f"DEV-{rng.getrandbits(16):04X}-{STATE_CODES[state]}"
                amt *= rng.uniform(2.0, 3.2)
            else:
                state = rng.choice([s for s in STATES if s != cust["home_state"]])

        _emit_row(
            cust=cust,
            merchant=m,
            method=method,
            device_id=dev_id,
            device_type=dev_type,
            state=state,
            amount=amt,
            ist_dt=ist_dt,
            is_fraud=False,
        )

    frame = pd.DataFrame(rows).sort_values("transaction_time").reset_index(drop=True)
    # Assign deterministic sequential IDs and compute chronological previous_transaction_count
    frame["transaction_id"] = [f"TXN-{984000 + i:06d}" for i in range(1, len(frame) + 1)]
    prior_counts = frame.groupby("customer_id").cumcount()
    frame["previous_transaction_count"] = frame["previous_transaction_count"] + prior_counts

    self_check_demo(frame)
    return frame


def self_check_demo(frame: pd.DataFrame) -> dict[str, Any]:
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

    max_status_fraud = 0.05 if len(frame) >= 1000 else 0.12
    min_status_fraud = 0.005 if len(frame) >= 1000 else 0.0
    for status in ("FAILED", "SUCCESS"):
        rate = float(fraud_by_status.get(status, 0.0))
        if not min_status_fraud <= rate <= max_status_fraud:
            raise ValueError(f"Fraud rate by {status} outside tolerance: {rate:.4f}")

    # No-shortcut check (§7.1): a model trained on transaction_status alone must score PR-AUC < 0.10
    status_dummies = pd.get_dummies(frame["transaction_status"], dtype=float)
    y = frame["is_fraud"].astype(int).to_numpy()
    if len(np.unique(y)) > 1:
        split = int(len(frame) * 0.75)
        clf = LogisticRegression(max_iter=200, random_state=42)
        clf.fit(status_dummies.iloc[:split], y[:split])
        probs = clf.predict_proba(status_dummies.iloc[split:])[:, 1]
        status_only_pr_auc = float(average_precision_score(y[split:], probs))
        if status_only_pr_auc >= 0.10:
            raise ValueError(
                f"No-shortcut check failed: status-only PR-AUC={status_only_pr_auc:.4f} >= 0.10"
            )
    else:
        status_only_pr_auc = 0.0

    return {
        "fraud_rate": round(fraud_rate, 6),
        "failure_rate": round(failure_rate, 6),
        "status_only_pr_auc": round(status_only_pr_auc, 6),
    }


def dataset_fingerprint(frame: pd.DataFrame) -> str:
    payload = frame.to_csv(index=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
