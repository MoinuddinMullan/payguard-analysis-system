from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.ml.feature_engineering import assert_feature_bundle_safe, batch_features


FEATURES = [
    "amount", "log_amount", "amount_ratio_to_cust_mean", "amount_zscore",
    "hour_ist", "dow_ist", "is_night", "is_weekend",
    "account_age_days", "previous_transaction_count",
    "cust_txn_count_10m", "cust_txn_count_1h", "cust_txn_count_24h",
    "cust_amount_sum_1h", "cust_failed_count_24h", "secs_since_prev_txn",
    "is_new_device", "cust_distinct_devices_7d", "device_txn_count_prior",
    "state_is_home", "state_changed_vs_prev", "geo_jump_flag",
    "merchant_fail_rate_30d_prior", "merchant_txn_count_30d_prior",
    "payment_method", "merchant_category", "device_type",
]


def train_logistic_regression(csv_path: str, model_directory: str, random_state: int = 42) -> dict[str, Any]:
    frame = pd.read_csv(csv_path)
    if "is_fraud" not in frame.columns:
        raise ValueError("is_fraud target is missing")
    assert_feature_bundle_safe(FEATURES)
    frame = batch_features(frame)
    frame = frame.sort_values("transaction_time").reset_index(drop=True)
    train_end = int(len(frame) * 0.60)
    validation_end = int(len(frame) * 0.75)
    train = frame.iloc[:train_end]
    test = frame.iloc[validation_end:]
    if train["is_fraud"].sum() < 30 or test["is_fraud"].sum() < 30:
        raise ValueError("Time split must contain at least 30 positives in train and test.")

    numeric = [name for name in FEATURES if name not in {"payment_method", "merchant_category", "device_type"}]
    categorical = ["payment_method", "merchant_category", "device_type"]
    preprocess = ColumnTransformer([
        ("numeric", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
        ("categorical", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical),
    ])
    model = Pipeline([
        ("preprocess", preprocess),
        ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=random_state)),
    ])

    started = time.perf_counter()
    model.fit(train[FEATURES], train["is_fraud"].astype(int))
    training_seconds = round(time.perf_counter() - started, 3)
    probabilities = model.predict_proba(test[FEATURES])[:, 1]
    predictions = (probabilities >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(test["is_fraud"].astype(int), predictions).ravel()
    metrics = {
        "model_name": "Logistic Regression",
        "model_family": "supervised",
        "test_strategy": "time_based",
        "target_variable": "is_fraud",
        "rows": {"total": len(frame), "train": len(train), "validation": validation_end - train_end, "test": len(test)},
        "precision": round(float(precision_score(test["is_fraud"], predictions, zero_division=0)), 6),
        "recall": round(float(recall_score(test["is_fraud"], predictions, zero_division=0)), 6),
        "f1_score": round(float(f1_score(test["is_fraud"], predictions, zero_division=0)), 6),
        "roc_auc": round(float(roc_auc_score(test["is_fraud"], probabilities)), 6),
        "pr_auc": round(float(average_precision_score(test["is_fraud"], probabilities)), 6),
        "brier_score": round(float(brier_score_loss(test["is_fraud"], probabilities)), 6),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "training_seconds": training_seconds,
        "feature_list": FEATURES,
        "synthetic_data_warning": True,
    }

    directory = Path(model_directory)
    directory.mkdir(parents=True, exist_ok=True)
    artifact = directory / "logistic-regression.joblib"
    joblib.dump(model, artifact)
    sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
    metrics["artifact_sha256"] = sha
    metrics["artifact_path"] = str(artifact)
    return metrics
