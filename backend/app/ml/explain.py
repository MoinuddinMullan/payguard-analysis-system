"""Per-prediction explainability using XGBoost native pred_contribs (D-24)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb


def explain_prediction(bundle: dict[str, Any], X_row: pd.DataFrame) -> list[dict[str, Any]] | None:
    """Return top-5 contributing source features for XGBoost via pred_contribs; None for others."""
    metadata = bundle.get("metadata") or {}
    if metadata.get("model_name") != "XGBoost":
        return None

    pipeline = bundle.get("pipeline")
    if pipeline is None:
        return None
    pre = pipeline.named_steps.get("preprocess")
    clf = pipeline.named_steps.get("classifier")
    if pre is None or clf is None or not hasattr(clf, "get_booster"):
        return None

    X_trans = pre.transform(X_row)
    names = list(pre.get_feature_names_out())
    booster = clf.get_booster()
    contribs = booster.predict(xgb.DMatrix(X_trans), pred_contribs=True)
    # Last column is bias term
    row_contribs = contribs[0][:-1]

    grouped: dict[str, float] = {}
    for name, val in zip(names, row_contribs):
        clean = name.split("__", 1)[-1]
        source = clean
        for cat in ("payment_method", "merchant_category", "device_type"):
            if clean.startswith(f"{cat}_"):
                source = cat
                break
        grouped[source] = grouped.get(source, 0.0) + float(val)

    ranked = sorted(grouped.items(), key=lambda item: -abs(item[1]))[:5]
    return [
        {
            "feature": feat,
            "contribution": round(val, 5),
            "direction": "increases_risk" if val >= 0 else "decreases_risk",
        }
        for feat, val in ranked
    ]
