"""Single-transaction inference using active supervised & anomaly bundles (§7.7)."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
from pymongo.database import Database

from app.ml.explain import explain_prediction
from app.ml.feature_engineering import MODEL_FEATURES, online_features
from app.ml.model_registry import load_model_bundle
from app.schemas.enums import RiskLevel
from app.services.settings_service import ensure_default_settings
from app.utils.errors import ConflictError


def map_risk_level(risk_score: int, risk_cfg: dict[str, Any]) -> str:
    if risk_score >= int(risk_cfg.get("critical_min", 90)):
        return RiskLevel.CRITICAL.value
    if risk_score >= int(risk_cfg.get("high_min", 70)):
        return RiskLevel.HIGH.value
    if risk_score >= int(risk_cfg.get("medium_min", 40)):
        return RiskLevel.MEDIUM.value
    return RiskLevel.LOW.value


def score_with_bundles(
    *,
    X_df: pd.DataFrame,
    sup_reg: dict[str, Any] | None,
    sup_bundle: dict[str, Any] | None,
    anom_reg: dict[str, Any] | None,
    anom_bundle: dict[str, Any] | None,
    risk_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Run scoring on a 1-row feature DataFrame using loaded model bundles."""
    sup_out: dict[str, Any] | None = None
    anom_out: dict[str, Any] | None = None
    snapshot = {k: (None if pd.isna(v) else v) for k, v in X_df.iloc[0].to_dict().items()}

    if sup_reg and sup_bundle:
        t0 = time.perf_counter()
        predictor = sup_bundle.get("calibrator") or sup_bundle["pipeline"]
        prob = float(np.clip(predictor.predict_proba(X_df[MODEL_FEATURES])[:, 1][0], 0.0, 1.0))
        risk_score = int(round(prob * 100.0))
        risk_level = map_risk_level(risk_score, risk_cfg)
        top_factors = explain_prediction(sup_bundle, X_df[MODEL_FEATURES])
        inf_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        sup_out = {
            "model_id": sup_reg["model_id"],
            "model_name": sup_reg["model_name"],
            "model_version": sup_reg["version"],
            "fraud_probability": round(prob, 6),
            "risk_score": risk_score,
            "risk_level": risk_level,
            "calibrated": bool(sup_bundle.get("calibrated", False)),
            "top_factors": top_factors,
            "inference_ms": inf_ms,
            "feature_snapshot": snapshot,
        }

    if anom_reg and anom_bundle:
        t0 = time.perf_counter()
        pipe = anom_bundle["pipeline"]
        raw_score = float(-pipe.score_samples(X_df[MODEL_FEATURES])[0])
        norm = anom_bundle.get("normalizer") or {}
        lo = float(norm.get("min", raw_score - 1.0))
        hi = float(norm.get("max", raw_score + 1.0))
        anom_score = float(np.clip((raw_score - lo) / max(1e-9, hi - lo), 0.0, 1.0))
        train_sorted = norm.get("sorted_scores")
        if train_sorted is not None and len(train_sorted) > 0:
            pct = float(np.searchsorted(train_sorted, raw_score, side="right") / len(train_sorted) * 100.0)
        else:
            pct = round(anom_score * 100.0, 2)
        inf_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        anom_out = {
            "model_id": anom_reg["model_id"],
            "model_name": anom_reg["model_name"],
            "model_version": anom_reg["version"],
            "anomaly_score": round(anom_score, 6),
            "anomaly_percentile": round(min(100.0, max(0.0, pct)), 2),
            "inference_ms": inf_ms,
            "feature_snapshot": snapshot,
        }

    return {"supervised": sup_out, "anomaly": anom_out}


def predict_transaction(
    db: Database,
    txn_doc: dict[str, Any],
    *,
    model_id: str | None = None,
) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    risk_cfg = settings_doc.get("risk", {})
    models_cfg = settings_doc.get("models", {})

    sup_id = model_id if (model_id and model_id != "active") else models_cfg.get("active_supervised_model_id")
    anom_id = None if (model_id and model_id != "active") else models_cfg.get("active_anomaly_model_id")

    sup_reg = sup_bundle = None
    anom_reg = anom_bundle = None

    if sup_id:
        reg, bnd = load_model_bundle(db, sup_id)
        if reg["model_family"] == "supervised":
            sup_reg, sup_bundle = reg, bnd
        else:
            anom_reg, anom_bundle = reg, bnd

    if anom_id and anom_reg is None:
        try:
            anom_reg, anom_bundle = load_model_bundle(db, anom_id)
        except Exception:
            anom_reg = anom_bundle = None

    if sup_bundle is None and anom_bundle is None:
        raise ConflictError(
            "No active deployed model is available for scoring. Deploy a model in ML Model Lab first.",
            code="NO_ACTIVE_MODEL",
        )

    X_df = online_features(db, txn_doc)
    return score_with_bundles(
        X_df=X_df,
        sup_reg=sup_reg,
        sup_bundle=sup_bundle,
        anom_reg=anom_reg,
        anom_bundle=anom_bundle,
        risk_cfg=risk_cfg,
    )
