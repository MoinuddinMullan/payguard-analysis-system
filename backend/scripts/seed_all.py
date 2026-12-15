"""Complete idempotent PayGuard database + ML seed script (§7.8)."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING

from app.config import get_settings
from app.data_gen.generator import generate_demo_transactions
from app.data_gen.profiles import MERCHANTS
from app.database.indexes import COLLECTION_INDEXES, ensure_collections_and_indexes
from app.database.mongodb import close_client, get_db
from app.ml.feature_engineering import MODEL_FEATURES, batch_features
from app.ml.model_registry import deploy_model, load_model_bundle
from app.ml.predict import map_risk_level
from app.ml.train import ANOMALY_MODEL_NAMES, SUPERVISED_MODEL_NAMES, execute_training_experiment
from app.schemas.enums import ExperimentStatus, NotificationCategory, PredictionType, Role, Severity
from app.services.audit_service import log_audit
from app.services.fraud_service import persist_prediction_outputs
from app.services.notification_service import notify
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users
from app.utils.ids import next_id
from app.utils.timeutils import utc_now

PAYGUARD_COLLECTIONS = list(COLLECTION_INDEXES.keys())


def seed_database(
    db: Any,
    *,
    size: int = 30000,
    days: int = 60,
    seed: int = 42,
    end_date: str | None = None,
    skip_ml: bool = False,
    reset: bool = False,
    yes_i_am_sure: bool = False,
) -> dict[str, Any]:
    ensure_collections_and_indexes(db)

    if reset:
        has_data = db["transactions"].count_documents({}) > 0 or db["users"].count_documents({}) > 0
        if has_data and not yes_i_am_sure:
            raise RuntimeError("Database already contains data. Pass --yes-i-am-sure with --reset to clear PayGuard collections.")
        for coll in PAYGUARD_COLLECTIONS:
            db[coll].delete_many({})
        ensure_collections_and_indexes(db)

    if not reset and db["transactions"].count_documents({"data_source": "synthetic_demo"}) > 0:
        raise RuntimeError("Database already contains synthetic_demo transactions. Use --reset --yes-i-am-sure to reseed.")

    settings_doc = ensure_default_settings(db)
    creds = seed_default_users(db)
    demo_user = db["users"].find_one({"is_demo": True}) or {}
    demo_cid = str(demo_user.get("company_id") or next_id(db, "CMP"))

    now = utc_now()
    for merchant in MERCHANTS:
        db["merchants"].update_one(
            {"company_id": demo_cid, "merchant_id": merchant["merchant_id"]},
            {
                "$setOnInsert": {
                    "company_id": demo_cid,
                    "merchant_name": merchant["merchant_name"],
                    "category": merchant["category"],
                    "is_active": True,
                    "onboarded_at": now,
                    "data_source": "synthetic_demo",
                    "created_at": now,
                }
            },
            upsert=True,
        )

    import math

    frame = generate_demo_transactions(size=size, days=days, seed=seed, end_date=end_date)
    records = frame.to_dict("records")
    for rec in records:
        for k, v in list(rec.items()):
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                rec[k] = None
        if hasattr(rec["transaction_time"], "to_pydatetime"):
            rec["transaction_time"] = rec["transaction_time"].to_pydatetime()
        if hasattr(rec["created_at"], "to_pydatetime"):
            rec["created_at"] = rec["created_at"].to_pydatetime()
        if hasattr(rec["updated_at"], "to_pydatetime"):
            rec["updated_at"] = rec["updated_at"].to_pydatetime()
        rec["company_id"] = demo_cid
        rec["external_id"] = rec["transaction_id"]
        rec["ingested_at"] = rec["created_at"]
        rec["latest_prediction"] = None

    for i in range(0, len(records), 2000):
        db["transactions"].insert_many(records[i : i + 2000], ordered=False)

    # Advance TXN counter beyond seeded TXN-984000+size
    db["counters"].update_one(
        {"_id": "TXN"},
        {"$max": {"seq": 984000 + len(records)}},
        upsert=True,
    )

    ml_summary: dict[str, Any] = {"skipped": skip_ml}
    if not skip_ml:
        exp_id = next_id(db, "EXP")
        all_models = SUPERVISED_MODEL_NAMES + ANOMALY_MODEL_NAMES
        db["experiments"].insert_one(
            {
                "experiment_id": exp_id,
                "status": ExperimentStatus.QUEUED.value,
                "progress": 0,
                "current_step": "Queued by seed_all",
                "config": {
                    "dataset": "synthetic_demo",
                    "target": "is_fraud",
                    "test_strategy": "time_based",
                    "primary_metric": "pr_auc",
                    "models": all_models,
                    "use_analyst_labels": False,
                },
                "results": [],
                "created_by": "system:seed",
                "created_at": utc_now(),
                "started_at": None,
                "finished_at": None,
            }
        )
        execute_training_experiment(
            experiment_id=exp_id,
            dataset="synthetic_demo",
            test_strategy="time_based",
            primary_metric="pr_auc",
            models_requested=all_models,
            use_analyst_labels=False,
            actor=None,
            db=db,
            random_state=seed,
        )

        # Deploy best PR-AUC supervised model & Isolation Forest
        sup_metrics = list(
            db["model_metrics"].find({"experiment_id": exp_id, "model_family": "supervised"}).sort("pr_auc", DESCENDING)
        )
        best_sup_id = sup_metrics[0]["model_id"] if sup_metrics else None
        if best_sup_id:
            deploy_model(db, model_id=best_sup_id, note="Auto-deployed best PR-AUC model during seed", actor=None)

        anom_metric = db["model_metrics"].find_one({"experiment_id": exp_id, "model_name": "Isolation Forest"})
        best_anom_id = anom_metric["model_id"] if anom_metric else None
        if best_anom_id:
            deploy_model(db, model_id=best_anom_id, note="Auto-deployed Isolation Forest during seed", actor=None)

        # Chronologically score all seeded transactions with eval_split recorded (D-27)
        settings_doc = ensure_default_settings(db)
        risk_cfg = settings_doc.get("risk", {})
        sup_reg, sup_bundle = load_model_bundle(db, best_sup_id) if best_sup_id else (None, None)
        anom_reg, anom_bundle = load_model_bundle(db, best_anom_id) if best_anom_id else (None, None)

        featured_df = batch_features(frame)
        n = len(featured_df)
        tr_end = int(n * 0.60)
        val_end = int(n * 0.75)

        if sup_bundle and sup_reg:
            import numpy as np

            predictor = sup_bundle.get("calibrator") or sup_bundle["pipeline"]
            probs = np.clip(predictor.predict_proba(featured_df[MODEL_FEATURES])[:, 1], 0.0, 1.0)
            anom_scores = None
            anom_pcts = None
            if anom_bundle and anom_reg:
                raw_a = -anom_bundle["pipeline"].score_samples(featured_df[MODEL_FEATURES])
                norm = anom_bundle.get("normalizer") or {}
                lo = float(norm.get("min", 0.0))
                hi = float(norm.get("max", 1.0))
                anom_scores = np.clip((raw_a - lo) / max(1e-9, hi - lo), 0.0, 1.0)
                sorted_sc = norm.get("sorted_scores")
                if sorted_sc is not None and len(sorted_sc) > 0:
                    anom_pcts = np.searchsorted(sorted_sc, raw_a, side="right") / len(sorted_sc) * 100.0
                else:
                    anom_pcts = anom_scores * 100.0

            high_min = int(risk_cfg.get("high_min", 70))
            anom_enabled = bool(risk_cfg.get("anomaly_alerts_enabled", True))
            anom_pct_thr = float(risk_cfg.get("anomaly_alert_percentile", 99.5))

            pred_batch: list[dict[str, Any]] = []
            scored_now = utc_now()
            alerts_created = 0

            for idx, rec in enumerate(records):
                txn_id = rec["transaction_id"]
                eval_split = "train" if idx < tr_end else ("validation" if idx < val_end else "test")
                p = float(probs[idx])
                r_score = int(round(p * 100.0))
                r_level = map_risk_level(r_score, risk_cfg)
                a_score = float(anom_scores[idx]) if anom_scores is not None else None
                a_pct = float(anom_pcts[idx]) if anom_pcts is not None else None

                should_alert = (r_score >= high_min) or (anom_enabled and a_pct is not None and a_pct >= anom_pct_thr)
                if should_alert:
                    # Use full service path for alert/FLAGGED/case creation
                    outputs = {
                        "supervised": {
                            "model_id": sup_reg["model_id"],
                            "model_name": sup_reg["model_name"],
                            "model_version": sup_reg["version"],
                            "fraud_probability": round(p, 6),
                            "risk_score": r_score,
                            "risk_level": r_level,
                            "calibrated": bool(sup_bundle.get("calibrated", False)),
                            "top_factors": None,
                            "inference_ms": 0.1,
                            "feature_snapshot": {},
                        },
                        "anomaly": (
                            {
                                "model_id": anom_reg["model_id"],
                                "model_name": anom_reg["model_name"],
                                "model_version": anom_reg["version"],
                                "anomaly_score": round(a_score, 6),
                                "anomaly_percentile": round(a_pct, 2),
                                "inference_ms": 0.1,
                                "feature_snapshot": {},
                            }
                            if anom_reg and a_score is not None
                            else None
                        ),
                    }
                    persist_prediction_outputs(
                        db,
                        txn_doc=rec,
                        outputs=outputs,
                        eval_split=eval_split,
                        create_alert=True,
                        settings_doc=settings_doc,
                    )
                    alerts_created += 1
                else:
                    # Fast batch insert of prediction + transaction latest_prediction update
                    sup_doc = {
                        "company_id": demo_cid,
                        "transaction_id": txn_id,
                        "model_id": sup_reg["model_id"],
                        "model_name": sup_reg["model_name"],
                        "model_version": sup_reg["version"],
                        "prediction_type": PredictionType.SUPERVISED.value,
                        "fraud_probability": round(p, 6),
                        "risk_score": r_score,
                        "risk_level": r_level,
                        "anomaly_score": None,
                        "anomaly_percentile": None,
                        "calibrated": bool(sup_bundle.get("calibrated", False)),
                        "threshold_snapshot": {
                            "medium_min": int(risk_cfg.get("medium_min", 40)),
                            "high_min": high_min,
                            "critical_min": int(risk_cfg.get("critical_min", 90)),
                        },
                        "top_factors": None,
                        "feature_snapshot": {},
                        "eval_split": eval_split,
                        "inference_ms": 0.05,
                        "predicted_at": scored_now,
                    }
                    pred_batch.append(sup_doc)
                    latest_cache = {
                        "prediction_id": None,
                        "model_id": sup_reg["model_id"],
                        "model_name": sup_reg["model_name"],
                        "model_version": sup_reg["version"],
                        "risk_score": r_score,
                        "risk_level": r_level,
                        "anomaly_score": round(a_score, 6) if a_score is not None else None,
                        "predicted_at": scored_now,
                    }
                    db["transactions"].update_one(
                        {"transaction_id": txn_id},
                        {"$set": {"latest_prediction": latest_cache}},
                    )
                    if anom_reg and a_score is not None:
                        pred_batch.append(
                            {
                                "company_id": demo_cid,
                                "transaction_id": txn_id,
                                "model_id": anom_reg["model_id"],
                                "model_name": anom_reg["model_name"],
                                "model_version": anom_reg["version"],
                                "prediction_type": PredictionType.ANOMALY.value,
                                "fraud_probability": None,
                                "risk_score": None,
                                "risk_level": None,
                                "anomaly_score": round(a_score, 6),
                                "anomaly_percentile": round(a_pct, 2) if a_pct is not None else None,
                                "calibrated": False,
                                "threshold_snapshot": sup_doc["threshold_snapshot"],
                                "top_factors": None,
                                "feature_snapshot": {},
                                "eval_split": eval_split,
                                "inference_ms": 0.05,
                                "predicted_at": scored_now,
                            }
                        )

            for i in range(0, len(pred_batch), 2000):
                db["fraud_predictions"].insert_many(pred_batch[i : i + 2000], ordered=False)

            ml_summary = {
                "skipped": False,
                "experiment_id": exp_id,
                "deployed_supervised": best_sup_id,
                "deployed_anomaly": best_anom_id,
                "alerts_created": alerts_created,
                "metrics": [
                    {"model_name": m["model_name"], "pr_auc": m.get("pr_auc"), "roc_auc": m.get("roc_auc"), "f1": m.get("f1_score")}
                    for m in sup_metrics
                ],
            }

    notify(
        db,
        category=NotificationCategory.SYSTEM.value,
        severity=Severity.INFO.value,
        title="Synthetic demo workspace seeded",
        message=f"Seeded {len(records):,} synthetic transactions across {len(MERCHANTS)} merchants.",
        entity_type="system",
        entity_id="seed",
        deep_link="/overview",
        dedupe_key=f"seed:{len(records)}:{seed}",
        roles=[Role.ADMIN.value],
        company_id=demo_cid,
    )
    log_audit(
        db,
        actor=None,
        action="data.seeded",
        entity_type="transactions",
        entity_id="synthetic_demo",
        company_id=demo_cid,
        after_summary={"rows": len(records), "skip_ml": skip_ml, "seed": seed},
    )
    return {
        "transactions": len(records),
        "merchants": len(MERCHANTS),
        "demo_company_id": demo_cid,
        "credentials": creds,
        "ml": ml_summary,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed PayGuard synthetic demo data, ML models, alerts, and cases.")
    parser.add_argument("--size", default="30000")
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--end-date")
    parser.add_argument("--skip-ml", action="store_true")
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--yes-i-am-sure", action="store_true")
    args = parser.parse_args(argv)

    settings = get_settings()
    if not settings.MONGODB_URI:
        print("ERROR: MONGODB_URI is not configured in backend/.env")
        return 1

    size = 142850 if str(args.size).lower() == "full" else int(args.size)
    db = get_db()
    try:
        res = seed_database(
            db,
            size=size,
            days=args.days,
            seed=args.seed,
            end_date=args.end_date,
            skip_ml=args.skip_ml,
            reset=args.reset,
            yes_i_am_sure=args.yes_i_am_sure,
        )
        print(f"Seed OK: transactions={res['transactions']}, merchants={res['merchants']}, ml={res['ml']}")
        for c in res["credentials"]:
            if c["source"] == "generated":
                print(f"ONE-TIME PASSWORD [{c['role']}] {c['username']} -> {c['password']}")
        return 0
    finally:
        close_client()


if __name__ == "__main__":
    sys.exit(main())
