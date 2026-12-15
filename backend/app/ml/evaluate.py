"""Model evaluation, threshold selection, curves, and feature-importance extraction (§7.4–§7.5)."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from app.ml.feature_engineering import MODEL_FEATURES


def find_optimal_threshold(y_val: np.ndarray, val_probs: np.ndarray) -> float:
    """Choose decision threshold on validation split maximizing F1 (§7.4)."""
    precisions, recalls, thresholds = precision_recall_curve(y_val, val_probs)
    if len(thresholds) == 0:
        return 0.5
    f1s = 2 * (precisions[:-1] * recalls[:-1]) / np.maximum(precisions[:-1] + recalls[:-1], 1e-12)
    best_idx = int(np.argmax(f1s))
    return round(float(np.clip(thresholds[best_idx], 0.01, 0.99)), 4)


def _downsample_curve(xs: np.ndarray, ys: np.ndarray, max_points: int = 200) -> list[list[float]]:
    n = len(xs)
    if n == 0:
        return []
    if n <= max_points:
        return [[round(float(xs[i]), 5), round(float(ys[i]), 5)] for i in range(n)]
    indices = np.linspace(0, n - 1, num=max_points, dtype=int)
    return [[round(float(xs[i]), 5), round(float(ys[i]), 5)] for i in indices]


def compute_supervised_metrics(
    *,
    y_test: np.ndarray,
    probs: np.ndarray,
    threshold: float,
    training_seconds: float,
    inference_ms_per_1k: float,
) -> dict[str, Any]:
    preds = (probs >= threshold).astype(int)
    cm = confusion_matrix(y_test, preds, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))

    fpr, tpr, _ = roc_curve(y_test, probs)
    prec_c, rec_c, _ = precision_recall_curve(y_test, probs)

    return {
        "precision": round(float(precision_score(y_test, preds, zero_division=0)), 6),
        "recall": round(float(recall_score(y_test, preds, zero_division=0)), 6),
        "f1_score": round(float(f1_score(y_test, preds, zero_division=0)), 6),
        "roc_auc": round(float(roc_auc_score(y_test, probs)), 6),
        "pr_auc": round(float(average_precision_score(y_test, probs)), 6),
        "brier_score": round(float(brier_score_loss(y_test, probs)), 6),
        "decision_threshold": float(threshold),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "false_positive_count": fp,
        "false_negative_count": fn,
        "training_seconds": round(float(training_seconds), 4),
        "inference_ms_per_1k": round(float(inference_ms_per_1k), 4),
        "curves": {
            "roc": _downsample_curve(fpr, tpr, 200),
            "pr": _downsample_curve(rec_c, prec_c, 200),
        },
    }


def compute_anomaly_benchmark(
    *,
    y_test: np.ndarray,
    anomaly_scores: np.ndarray,
    flagged_mask: np.ndarray,
    training_seconds: float,
    inference_ms_per_1k: float,
) -> dict[str, Any]:
    k = max(1, int(flagged_mask.sum()))
    top_k_idx = np.argsort(-anomaly_scores)[:k]
    precision_at_k = float(y_test[top_k_idx].mean()) if len(top_k_idx) else 0.0
    share_flagged = float(flagged_mask.mean()) if len(flagged_mask) else 0.0

    preds = flagged_mask.astype(int)
    cm = confusion_matrix(y_test, preds, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    fpr, tpr, _ = roc_curve(y_test, anomaly_scores)
    prec_c, rec_c, _ = precision_recall_curve(y_test, anomaly_scores)

    return {
        "precision": round(precision_at_k, 6),
        "recall": round(float(recall_score(y_test, preds, zero_division=0)), 6),
        "f1_score": round(float(f1_score(y_test, preds, zero_division=0)), 6),
        "roc_auc": round(float(roc_auc_score(y_test, anomaly_scores)), 6),
        "pr_auc": round(float(average_precision_score(y_test, anomaly_scores)), 6),
        "brier_score": None,
        "decision_threshold": round(float(share_flagged), 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "false_positive_count": fp,
        "false_negative_count": fn,
        "training_seconds": round(float(training_seconds), 4),
        "inference_ms_per_1k": round(float(inference_ms_per_1k), 4),
        "curves": {
            "roc": _downsample_curve(fpr, tpr, 200),
            "pr": _downsample_curve(rec_c, prec_c, 200),
        },
        "benchmark_only": True,
        "precision_at_k": round(precision_at_k, 6),
        "share_flagged": round(share_flagged, 6),
    }


def _group_transformed_importance(transformed_names: list[str], raw_values: np.ndarray) -> list[dict[str, Any]]:
    grouped: dict[str, float] = {}
    for name, val in zip(transformed_names, raw_values):
        clean = name.split("__", 1)[-1]
        # Map one-hot column back to its source categorical feature
        source = clean
        for cat in ("payment_method", "merchant_category", "device_type"):
            if clean.startswith(f"{cat}_"):
                source = cat
                break
        grouped[source] = grouped.get(source, 0.0) + abs(float(val))
    total = sum(grouped.values()) or 1.0
    ranked = sorted(grouped.items(), key=lambda x: -x[1])[:20]
    return [{"feature": k, "importance": round(v / total, 6)} for k, v in ranked]


def extract_feature_importance(
    pipeline: Any,
    model_name: str,
    X_val: Any = None,
    y_val: Any = None,
) -> list[dict[str, Any]]:
    pre = pipeline.named_steps.get("preprocess")
    clf = pipeline.named_steps.get("classifier")
    if pre is None or clf is None:
        return []
    try:
        names = list(pre.get_feature_names_out())
    except Exception:
        names = list(MODEL_FEATURES)

    if model_name == "Logistic Regression" and hasattr(clf, "coef_"):
        return _group_transformed_importance(names, np.abs(clf.coef_[0]))
    if hasattr(clf, "feature_importances_"):
        return _group_transformed_importance(names, np.asarray(clf.feature_importances_))
    if X_val is not None and y_val is not None and len(X_val) > 0:
        sample_X = X_val.iloc[: min(2000, len(X_val))]
        sample_y = y_val[: min(2000, len(y_val))]
        res = permutation_importance(
            pipeline,
            sample_X,
            sample_y,
            n_repeats=3,
            random_state=42,
            scoring="average_precision",
        )
        ranked = sorted(zip(MODEL_FEATURES, res.importances_mean), key=lambda x: -abs(x[1]))[:20]
        return [{"feature": k, "importance": round(max(0.0, float(v)), 6)} for k, v in ranked]
    return []
