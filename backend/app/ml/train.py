"""Supervised & anomaly ML training pipeline, calibration, CV, and experiment runner (§7.4–§7.6)."""

from __future__ import annotations

import hashlib
import time
from typing import Any

import numpy as np
import pandas as pd
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.under_sampling import RandomUnderSampler
from pymongo.database import Database
from sklearn.calibration import CalibratedClassifierCV
from sklearn.cluster import DBSCAN
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier, LocalOutlierFactor, NearestNeighbors
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from app.data_gen.generator import dataset_fingerprint
from app.database.mongodb import close_client, get_db
from app.ml.evaluate import (
    compute_anomaly_benchmark,
    compute_supervised_metrics,
    extract_feature_importance,
    find_optimal_threshold,
)
from app.ml.feature_engineering import MODEL_FEATURES, assert_feature_bundle_safe, batch_features
from app.ml.model_registry import register_model_artifact
from app.ml.preprocessing import build_preprocessor
from app.schemas.enums import ExperimentStatus, ModelStatus, NotificationCategory, Role, Severity
from app.security.tenant import get_demo_company_id
from app.services.audit_service import log_audit
from app.services.notification_service import notify
from app.utils.errors import ConflictError, ValidationAppError
from app.utils.ids import next_id
from app.utils.timeutils import utc_now

SUPERVISED_MODEL_NAMES = [
    "Logistic Regression",
    "Decision Tree",
    "Random Forest",
    "XGBoost",
    "K-Nearest Neighbors",
]

ANOMALY_MODEL_NAMES = [
    "Isolation Forest",
    "Local Outlier Factor",
    "DBSCAN",
]


def load_training_dataframe(
    db: Database,
    *,
    dataset: str = "synthetic_demo",
    use_analyst_labels: bool = False,
) -> pd.DataFrame:
    """Load labelled transactions strictly from the Demo company (M-06)."""
    query: dict[str, Any] = {"is_fraud": {"$in": [True, False]}}
    demo_cid = get_demo_company_id(db)
    if demo_cid:
        query["company_id"] = demo_cid
    if dataset == "synthetic_demo":
        query["data_source"] = "synthetic_demo"
    elif dataset == "all_labelled":
        pass
    elif dataset.startswith("IMP-"):
        query["import_batch_id"] = dataset
    elif dataset != "all":
        query["data_source"] = dataset

    if not use_analyst_labels:
        query["label_source"] = {"$ne": "analyst_confirmed"}

    docs = list(
        db["transactions"].find(
            query,
            {
                "_id": 0,
                "transaction_id": 1,
                "customer_id": 1,
                "merchant_id": 1,
                "merchant_category": 1,
                "device_id": 1,
                "device_type": 1,
                "transaction_amount": 1,
                "transaction_time": 1,
                "payment_method": 1,
                "transaction_status": 1,
                "transaction_location": 1,
                "account_age_days": 1,
                "previous_transaction_count": 1,
                "is_fraud": 1,
                "label_source": 1,
                "data_source": 1,
            },
        )
    )
    if not docs:
        raise ValidationAppError(
            f"No labelled transactions found for dataset '{dataset}'.",
            [{"field": "dataset", "message": "No labelled rows available"}],
        )
    return pd.DataFrame(docs)


def _split_dataframe(
    frame: pd.DataFrame,
    test_strategy: str,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, bool]:
    """Return (train, val, test, leakage_warning)."""
    ordered = frame.sort_values("transaction_time").reset_index(drop=True)
    n = len(ordered)
    if test_strategy in ("time_based", "time_cv"):
        tr_end = int(n * 0.60)
        val_end = int(n * 0.75)
        train_df = ordered.iloc[:tr_end].copy()
        val_df = ordered.iloc[tr_end:val_end].copy()
        test_df = ordered.iloc[val_end:].copy()
        leakage_warning = False
    elif test_strategy == "stratified_cv":
        from sklearn.model_selection import train_test_split

        y_all = ordered["is_fraud"].astype(int)
        tr_val_idx, test_idx = train_test_split(
            ordered.index, test_size=0.20, stratify=y_all, random_state=random_state
        )
        tr_val = ordered.loc[tr_val_idx]
        tr_idx, val_idx = train_test_split(
            tr_val.index, test_size=0.1875, stratify=tr_val["is_fraud"].astype(int), random_state=random_state
        )
        train_df = ordered.loc[tr_idx].copy()
        val_df = ordered.loc[val_idx].copy()
        test_df = ordered.loc[test_idx].copy()
        leakage_warning = True
    else:
        raise ValidationAppError(
            f"Unsupported test_strategy '{test_strategy}'.",
            [{"field": "test_strategy", "message": "Allowed: time_based, time_cv, stratified_cv"}],
        )

    if int(train_df["is_fraud"].sum()) < 30 or int(test_df["is_fraud"].sum()) < 30:
        raise ValidationAppError(
            "Dataset split must contain at least 30 fraud positives in both train and test splits.",
            [{"field": "dataset", "message": f"Positives: train={int(train_df['is_fraud'].sum())}, test={int(test_df['is_fraud'].sum())}"}],
        )
    if int(val_df["is_fraud"].sum()) < 5:
        raise ValidationAppError(
            "Validation split must contain at least 5 fraud positives for calibration.",
            [{"field": "dataset", "message": f"Validation positives={int(val_df['is_fraud'].sum())}"}],
        )
    return train_df, val_df, test_df, leakage_warning


def _build_supervised_estimator(
    model_name: str,
    *,
    pos_count: int,
    neg_count: int,
    random_state: int = 42,
) -> tuple[Any, dict[str, Any], str]:
    scale_pos = round(max(1.0, neg_count / max(1, pos_count)), 2)

    if model_name == "Logistic Regression":
        pre = build_preprocessor(scale_numeric=True)
        clf = LogisticRegression(max_iter=1000, C=1.0, class_weight="balanced", random_state=random_state)
        return Pipeline([("preprocess", pre), ("classifier", clf)]), {"C": 1.0, "max_iter": 1000}, "class_weight=balanced"

    if model_name == "Decision Tree":
        pre = build_preprocessor(scale_numeric=False)
        clf = DecisionTreeClassifier(max_depth=8, min_samples_leaf=20, class_weight="balanced", random_state=random_state)
        return Pipeline([("preprocess", pre), ("classifier", clf)]), {"max_depth": 8, "min_samples_leaf": 20}, "class_weight=balanced"

    if model_name == "Random Forest":
        pre = build_preprocessor(scale_numeric=False)
        clf = RandomForestClassifier(
            n_estimators=200,
            max_depth=12,
            min_samples_leaf=5,
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=random_state,
        )
        return (
            Pipeline([("preprocess", pre), ("classifier", clf)]),
            {"n_estimators": 200, "max_depth": 12, "min_samples_leaf": 5},
            "class_weight=balanced_subsample",
        )

    if model_name == "XGBoost":
        pre = build_preprocessor(scale_numeric=False)
        clf = XGBClassifier(
            n_estimators=300,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            tree_method="hist",
            eval_metric="aucpr",
            scale_pos_weight=scale_pos,
            n_jobs=-1,
            random_state=random_state,
        )
        return (
            Pipeline([("preprocess", pre), ("classifier", clf)]),
            {"n_estimators": 300, "max_depth": 5, "learning_rate": 0.05, "scale_pos_weight": scale_pos},
            f"scale_pos_weight={scale_pos}",
        )

    if model_name == "K-Nearest Neighbors":
        pre = build_preprocessor(scale_numeric=True)
        # Undersample negatives inside training pipeline only (10:1 neg:pos)
        ratio = min(1.0, max(0.05, 0.10))
        rus = RandomUnderSampler(sampling_strategy=ratio, random_state=random_state)
        clf = KNeighborsClassifier(n_neighbors=25, weights="distance", n_jobs=-1)
        return (
            ImbPipeline([("preprocess", pre), ("sampler", rus), ("classifier", clf)]),
            {"n_neighbors": 25, "weights": "distance"},
            "RandomUnderSampler(10:1, train-only)",
        )

    raise ValueError(f"Unknown supervised model: {model_name}")


def _train_single_supervised(
    *,
    model_name: str,
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    test_strategy: str,
    random_state: int,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if model_name == "K-Nearest Neighbors" and len(train_df) > 100_000:
        return None, {
            "status": ModelStatus.FAILED.value,
            "error": "Skipped: training rows > 100,000 limit for KNN.",
        }

    X_train, y_train = train_df[MODEL_FEATURES], train_df["is_fraud"].astype(int).to_numpy()
    X_val, y_val = val_df[MODEL_FEATURES], val_df["is_fraud"].astype(int).to_numpy()
    X_test, y_test = test_df[MODEL_FEATURES], test_df["is_fraud"].astype(int).to_numpy()

    pos_cnt = int(y_train.sum())
    neg_cnt = int(len(y_train) - pos_cnt)
    pipe, hyperparams, imb_strategy = _build_supervised_estimator(
        model_name, pos_count=pos_cnt, neg_count=neg_cnt, random_state=random_state
    )

    t0 = time.perf_counter()
    if model_name == "XGBoost":
        # Fit preprocessor on train only, transform val for early stopping
        pre = pipe.named_steps["preprocess"]
        clf = pipe.named_steps["classifier"]
        X_tr_t = pre.fit_transform(X_train, y_train)
        X_va_t = pre.transform(X_val)
        clf.set_params(early_stopping_rounds=30)
        clf.fit(X_tr_t, y_train, eval_set=[(X_va_t, y_val)], verbose=False)
    else:
        pipe.fit(X_train, y_train)
    train_secs = time.perf_counter() - t0

    # Calibrate on validation split ONLY (§7.4)
    calibrated = False
    calibrator = None
    try:
        cal_method = "isotonic" if int(y_val.sum()) >= 100 else "sigmoid"
        calibrator = CalibratedClassifierCV(FrozenEstimator(pipe), method=cal_method)
        calibrator.fit(X_val, y_val)
        calibrated = True
    except Exception:
        calibrator = None

    predictor = calibrator or pipe
    val_probs = predictor.predict_proba(X_val)[:, 1]
    threshold = find_optimal_threshold(y_val, val_probs)

    t_inf0 = time.perf_counter()
    test_probs = predictor.predict_proba(X_test)[:, 1]
    inf_total_ms = (time.perf_counter() - t_inf0) * 1000.0
    inf_ms_per_1k = inf_total_ms / max(1, len(X_test)) * 1000.0

    metrics = compute_supervised_metrics(
        y_test=y_test,
        probs=test_probs,
        threshold=threshold,
        training_seconds=train_secs,
        inference_ms_per_1k=inf_ms_per_1k,
    )
    metrics["feature_importance"] = extract_feature_importance(pipe, model_name, X_val, y_val)
    metrics["hyperparameters"] = hyperparams
    metrics["imbalance_strategy"] = imb_strategy
    metrics["calibrated"] = calibrated
    metrics["sanity_gate_warning"] = bool(metrics["roc_auc"] > 0.99)

    if test_strategy == "time_cv":
        # 4 expanding-window CV summary over train+val
        from sklearn.metrics import average_precision_score

        tv = pd.concat([train_df, val_df], ignore_index=True)
        fold_prs = []
        for k in range(1, 5):
            cut = int(len(tv) * (0.4 + 0.12 * k))
            nxt = min(len(tv), cut + int(len(tv) * 0.12))
            if tv.iloc[:cut]["is_fraud"].sum() >= 20 and tv.iloc[cut:nxt]["is_fraud"].sum() >= 5:
                f_pipe, _, _ = _build_supervised_estimator(
                    model_name,
                    pos_count=int(tv.iloc[:cut]["is_fraud"].sum()),
                    neg_count=int(cut - tv.iloc[:cut]["is_fraud"].sum()),
                    random_state=random_state,
                )
                f_pipe.fit(tv.iloc[:cut][MODEL_FEATURES], tv.iloc[:cut]["is_fraud"].astype(int))
                fp = f_pipe.predict_proba(tv.iloc[cut:nxt][MODEL_FEATURES])[:, 1]
                fold_prs.append(float(average_precision_score(tv.iloc[cut:nxt]["is_fraud"].astype(int), fp)))
        if fold_prs:
            metrics["cv_pr_auc_mean"] = round(float(np.mean(fold_prs)), 6)
            metrics["cv_pr_auc_std"] = round(float(np.std(fold_prs)), 6)

    bundle = {
        "pipeline": pipe,
        "calibrator": calibrator,
        "calibrated": calibrated,
        "feature_list": list(MODEL_FEATURES),
        "decision_threshold": threshold,
        "normalizer": None,
        "metadata": {
            "model_name": model_name,
            "model_family": "supervised",
        },
    }
    return bundle, metrics


def _train_single_anomaly(
    *,
    model_name: str,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    random_state: int,
) -> tuple[dict[str, Any] | None, dict[str, Any], bool]:
    """Fit anomaly detector on training split WITHOUT labels (§7.5)."""
    X_train = train_df[MODEL_FEATURES]
    X_test = test_df[MODEL_FEATURES]
    y_test = test_df["is_fraud"].astype(int).to_numpy()
    pre = build_preprocessor(scale_numeric=True, robust=True)

    if model_name == "Isolation Forest":
        t0 = time.perf_counter()
        pipe = Pipeline([
            ("preprocess", pre),
            ("detector", IsolationForest(n_estimators=200, contamination=0.02, random_state=random_state, n_jobs=-1)),
        ])
        pipe.fit(X_train)
        train_secs = time.perf_counter() - t0
        train_raw = -pipe.score_samples(X_train)
        lo, hi = float(np.quantile(train_raw, 0.005)), float(np.quantile(train_raw, 0.999))
        sorted_scores = np.sort(train_raw)

        t_inf0 = time.perf_counter()
        test_raw = -pipe.score_samples(X_test)
        inf_ms_per_1k = (time.perf_counter() - t_inf0) * 1000.0 / max(1, len(X_test)) * 1000.0
        test_norm = np.clip((test_raw - lo) / max(1e-9, hi - lo), 0.0, 1.0)
        flagged = pipe.predict(X_test) == -1
        metrics = compute_anomaly_benchmark(
            y_test=y_test,
            anomaly_scores=test_norm,
            flagged_mask=flagged,
            training_seconds=train_secs,
            inference_ms_per_1k=inf_ms_per_1k,
        )
        metrics["hyperparameters"] = {"n_estimators": 200, "contamination": 0.02}
        metrics["imbalance_strategy"] = "unsupervised (labels excluded)"
        bundle = {
            "pipeline": pipe,
            "calibrator": None,
            "calibrated": False,
            "feature_list": list(MODEL_FEATURES),
            "decision_threshold": None,
            "normalizer": {"min": lo, "max": hi, "sorted_scores": sorted_scores},
            "metadata": {"model_name": model_name, "model_family": "anomaly"},
        }
        return bundle, metrics, True

    if model_name == "Local Outlier Factor":
        sample_df = X_train.iloc[: min(15000, len(X_train))]
        t0 = time.perf_counter()
        pipe = Pipeline([
            ("preprocess", pre),
            ("detector", LocalOutlierFactor(n_neighbors=20, contamination=0.02, novelty=True, n_jobs=-1)),
        ])
        pipe.fit(sample_df)
        train_secs = time.perf_counter() - t0
        train_raw = -pipe.score_samples(sample_df)
        lo, hi = float(np.quantile(train_raw, 0.005)), float(np.quantile(train_raw, 0.999))
        sorted_scores = np.sort(train_raw)

        t_inf0 = time.perf_counter()
        test_raw = -pipe.score_samples(X_test)
        inf_ms_per_1k = (time.perf_counter() - t_inf0) * 1000.0 / max(1, len(X_test)) * 1000.0
        test_norm = np.clip((test_raw - lo) / max(1e-9, hi - lo), 0.0, 1.0)
        flagged = pipe.predict(X_test) == -1
        metrics = compute_anomaly_benchmark(
            y_test=y_test,
            anomaly_scores=test_norm,
            flagged_mask=flagged,
            training_seconds=train_secs,
            inference_ms_per_1k=inf_ms_per_1k,
        )
        metrics["hyperparameters"] = {"n_neighbors": 20, "novelty": True, "sample_rows": len(sample_df)}
        metrics["imbalance_strategy"] = "unsupervised (labels excluded)"
        bundle = {
            "pipeline": pipe,
            "calibrator": None,
            "calibrated": False,
            "feature_list": list(MODEL_FEATURES),
            "decision_threshold": None,
            "normalizer": {"min": lo, "max": hi, "sorted_scores": sorted_scores},
            "metadata": {"model_name": model_name, "model_family": "anomaly"},
        }
        return bundle, metrics, True

    if model_name == "DBSCAN":
        # Offline analysis only on <= 10,000 rows, PCA <= 10 dims; NOT deployable
        sample_df = test_df.iloc[: min(8000, len(test_df))]
        X_s = sample_df[MODEL_FEATURES]
        y_s = sample_df["is_fraud"].astype(int).to_numpy()
        t0 = time.perf_counter()
        X_proc = pre.fit_transform(X_s)
        n_comp = min(10, X_proc.shape[1])
        X_pca = PCA(n_components=n_comp, random_state=random_state).fit_transform(X_proc)
        # k-distance heuristic (97th percentile of 10-NN distance)
        nn = NearestNeighbors(n_neighbors=10).fit(X_pca)
        dists, _ = nn.kneighbors(X_pca)
        eps_val = float(np.quantile(dists[:, -1], 0.97))
        eps_val = max(0.3, eps_val)
        labels = DBSCAN(eps=eps_val, min_samples=10, n_jobs=-1).fit_predict(X_pca)
        train_secs = time.perf_counter() - t0
        flagged = labels == -1
        scores = flagged.astype(float)
        metrics = compute_anomaly_benchmark(
            y_test=y_s,
            anomaly_scores=scores,
            flagged_mask=flagged,
            training_seconds=train_secs,
            inference_ms_per_1k=0.0,
        )
        metrics["hyperparameters"] = {"eps": round(eps_val, 4), "min_samples": 10, "pca_dims": n_comp, "sample_rows": len(sample_df)}
        metrics["imbalance_strategy"] = "offline clustering (no predict; NOT_DEPLOYABLE)"
        return None, metrics, False

    raise ValueError(f"Unknown anomaly model: {model_name}")


def execute_training_experiment(
    *,
    experiment_id: str,
    dataset: str,
    test_strategy: str,
    primary_metric: str,
    models_requested: list[str],
    use_analyst_labels: bool,
    actor: dict[str, Any] | None,
    db: Database | None = None,
    random_state: int = 42,
) -> dict[str, Any]:
    """Run training experiment end-to-end (picklable top-level entry for ProcessPoolExecutor)."""
    own_client = db is None
    if db is None:
        db = get_db()

    try:
        assert_feature_bundle_safe(MODEL_FEATURES)
        db["experiments"].update_one(
            {"experiment_id": experiment_id},
            {"$set": {"status": ExperimentStatus.RUNNING.value, "progress": 5, "current_step": "Loading dataset", "started_at": utc_now()}},
        )

        raw_df = load_training_dataframe(db, dataset=dataset, use_analyst_labels=use_analyst_labels)
        fp = hashlib.sha256(f"{dataset}:{len(raw_df)}:{int(raw_df['is_fraud'].sum())}".encode()).hexdigest()[:16]
        data_sources = sorted(raw_df["data_source"].dropna().astype(str).unique().tolist()) if "data_source" in raw_df.columns else [dataset]
        synthetic_warn = any(s in ("synthetic_demo", "simulator") for s in data_sources)

        db["experiments"].update_one(
            {"experiment_id": experiment_id},
            {"$set": {"progress": 15, "current_step": "Engineering leakage-safe features"}},
        )
        featured_df = batch_features(raw_df)
        train_df, val_df, test_df, leakage_warning = _split_dataframe(featured_df, test_strategy, random_state=random_state)

        rows_meta = {"total": len(featured_df), "train": len(train_df), "validation": len(val_df), "test": len(test_df)}
        class_bal = {
            "train_positive_rate": round(float(train_df["is_fraud"].mean()), 6),
            "test_positive_rate": round(float(test_df["is_fraud"].mean()), 6),
        }

        total_models = max(1, len(models_requested))
        results_summary: list[dict[str, Any]] = []
        succeeded = 0

        for idx, model_name in enumerate(models_requested, start=1):
            pct = 20 + int((idx - 1) / total_models * 75)
            db["experiments"].update_one(
                {"experiment_id": experiment_id},
                {"$set": {"progress": pct, "current_step": f"Training {model_name} ({idx}/{total_models})"}},
            )
            now = utc_now()
            try:
                if model_name in SUPERVISED_MODEL_NAMES:
                    bundle, metrics = _train_single_supervised(
                        model_name=model_name,
                        train_df=train_df,
                        val_df=val_df,
                        test_df=test_df,
                        test_strategy=test_strategy,
                        random_state=random_state,
                    )
                    if bundle is None:
                        results_summary.append({"model_name": model_name, "model_id": None, "status": "FAILED", "error": metrics.get("error")})
                        continue
                    reg = register_model_artifact(
                        db,
                        model_name=model_name,
                        model_family="supervised",
                        experiment_id=experiment_id,
                        bundle=bundle,
                        feature_list=MODEL_FEATURES,
                        deployable=True,
                        status=ModelStatus.READY.value,
                    )
                    m_doc = {
                        "experiment_id": experiment_id,
                        "model_id": reg["model_id"],
                        "model_name": model_name,
                        "model_family": "supervised",
                        "model_version": reg["version"],
                        "dataset_name": dataset,
                        "dataset_fingerprint": fp,
                        "data_sources": data_sources,
                        "rows": rows_meta,
                        "class_balance": class_bal,
                        "target_variable": "is_fraud",
                        "test_strategy": test_strategy,
                        "leakage_warning": leakage_warning,
                        "primary_metric": primary_metric,
                        "random_state": random_state,
                        "benchmark_only": False,
                        "synthetic_data_warning": synthetic_warn,
                        "status": ModelStatus.READY.value,
                        "error": None,
                        "created_by": actor["id"] if actor else "system:seed",
                        "created_at": now,
                        "completed_at": utc_now(),
                        **metrics,
                    }
                    db["model_metrics"].insert_one(m_doc)
                    results_summary.append({"model_name": model_name, "model_id": reg["model_id"], "status": "READY", "error": None})
                    succeeded += 1

                elif model_name in ANOMALY_MODEL_NAMES:
                    bundle, metrics, deployable = _train_single_anomaly(
                        model_name=model_name,
                        train_df=train_df,
                        test_df=test_df,
                        random_state=random_state,
                    )
                    reg_status = ModelStatus.READY.value if deployable else ModelStatus.NOT_DEPLOYABLE.value
                    reg = register_model_artifact(
                        db,
                        model_name=model_name,
                        model_family="anomaly",
                        experiment_id=experiment_id,
                        bundle=bundle,
                        feature_list=MODEL_FEATURES,
                        deployable=deployable,
                        status=reg_status,
                    )
                    m_doc = {
                        "experiment_id": experiment_id,
                        "model_id": reg["model_id"],
                        "model_name": model_name,
                        "model_family": "anomaly",
                        "model_version": reg["version"],
                        "dataset_name": dataset,
                        "dataset_fingerprint": fp,
                        "data_sources": data_sources,
                        "rows": rows_meta,
                        "class_balance": class_bal,
                        "target_variable": "is_fraud",
                        "test_strategy": test_strategy,
                        "leakage_warning": leakage_warning,
                        "primary_metric": primary_metric,
                        "random_state": random_state,
                        "synthetic_data_warning": synthetic_warn,
                        "status": reg_status,
                        "error": None,
                        "created_by": actor["id"] if actor else "system:seed",
                        "created_at": now,
                        "completed_at": utc_now(),
                        **metrics,
                    }
                    db["model_metrics"].insert_one(m_doc)
                    results_summary.append({"model_name": model_name, "model_id": reg["model_id"], "status": reg_status, "error": None})
                    succeeded += 1
                else:
                    results_summary.append({"model_name": model_name, "model_id": None, "status": "FAILED", "error": f"Unknown model {model_name}"})
            except Exception as exc:
                results_summary.append({"model_name": model_name, "model_id": None, "status": "FAILED", "error": str(exc)})

        final_status = ExperimentStatus.COMPLETED.value if succeeded > 0 else ExperimentStatus.FAILED.value
        db["experiments"].update_one(
            {"experiment_id": experiment_id},
            {
                "$set": {
                    "status": final_status,
                    "progress": 100,
                    "current_step": "Completed" if succeeded > 0 else "Failed",
                    "results": results_summary,
                    "finished_at": utc_now(),
                }
            },
        )

        log_audit(
            db,
            actor=actor,
            action="model.train_completed" if succeeded > 0 else "model.train_failed",
            entity_type="experiment",
            entity_id=experiment_id,
            after_summary={"status": final_status, "models_succeeded": succeeded},
        )
        try:
            notify(
                db,
                category=NotificationCategory.ML_MODEL.value,
                severity=Severity.INFO.value if succeeded > 0 else Severity.HIGH.value,
                title=f"ML training {experiment_id} {final_status.lower()}",
                message=f"Trained {succeeded}/{len(models_requested)} models on {dataset} ({test_strategy}).",
                entity_type="experiment",
                entity_id=experiment_id,
                deep_link=f"/ml-lab?experiment={experiment_id}",
                dedupe_key=f"experiment:{experiment_id}",
                roles=[Role.ADMIN.value],
            )
        except Exception:
            pass

        return {"experiment_id": experiment_id, "status": final_status, "results": results_summary}

    except Exception as exc:
        db["experiments"].update_one(
            {"experiment_id": experiment_id},
            {"$set": {"status": ExperimentStatus.FAILED.value, "progress": 100, "current_step": f"Failed: {exc}", "finished_at": utc_now()}},
        )
        log_audit(
            db,
            actor=actor,
            action="model.train_failed",
            entity_type="experiment",
            entity_id=experiment_id,
            after_summary={"error": str(exc)},
        )
        return {"experiment_id": experiment_id, "status": ExperimentStatus.FAILED.value, "error": str(exc)}
    finally:
        if own_client:
            close_client()


# Keep CLI helper compatible with existing scripts/train_model.py
def train_logistic_regression(csv_path: str, model_directory: str, random_state: int = 42) -> dict[str, Any]:
    frame = pd.read_csv(csv_path)
    if "is_fraud" not in frame.columns:
        raise ValueError("is_fraud target is missing")
    assert_feature_bundle_safe(MODEL_FEATURES)
    featured = batch_features(frame)
    train_df, val_df, test_df, _ = _split_dataframe(featured, "time_based", random_state=random_state)
    bundle, metrics = _train_single_supervised(
        model_name="Logistic Regression",
        train_df=train_df,
        val_df=val_df,
        test_df=test_df,
        test_strategy="time_based",
        random_state=random_state,
    )
    import joblib
    from pathlib import Path

    directory = Path(model_directory)
    directory.mkdir(parents=True, exist_ok=True)
    artifact = directory / "logistic-regression.joblib"
    joblib.dump(bundle, artifact)
    sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
    return {
        "model_name": "Logistic Regression",
        "model_family": "supervised",
        "test_strategy": "time_based",
        "target_variable": "is_fraud",
        "rows": {"total": len(featured), "train": len(train_df), "validation": len(val_df), "test": len(test_df)},
        **metrics,
        "feature_list": MODEL_FEATURES,
        "synthetic_data_warning": True,
        "artifact_sha256": sha,
        "artifact_path": str(artifact),
    }


def start_experiment_async(
    db: Database,
    *,
    dataset: str,
    test_strategy: str,
    primary_metric: str,
    models: list[str],
    use_analyst_labels: bool,
    actor: dict[str, Any],
    run_sync: bool = False,
) -> dict[str, Any]:
    if db["experiments"].find_one({"status": {"$in": [ExperimentStatus.QUEUED.value, ExperimentStatus.RUNNING.value]}}):
        raise ConflictError("Another model training experiment is already running.")

    valid_models = set(SUPERVISED_MODEL_NAMES) | set(ANOMALY_MODEL_NAMES)
    selected = [m for m in models if m in valid_models]
    if not selected:
        raise ValidationAppError(
            "Select at least one supported model.",
            [{"field": "models", "message": f"Allowed: {sorted(valid_models)}"}],
        )

    exp_id = next_id(db, "EXP")
    now = utc_now()
    doc = {
        "experiment_id": exp_id,
        "status": ExperimentStatus.QUEUED.value,
        "progress": 0,
        "current_step": "Queued",
        "config": {
            "dataset": dataset,
            "target": "is_fraud",
            "test_strategy": test_strategy,
            "primary_metric": primary_metric,
            "models": selected,
            "use_analyst_labels": use_analyst_labels,
        },
        "results": [],
        "created_by": actor["id"],
        "created_at": now,
        "started_at": None,
        "finished_at": None,
    }
    db["experiments"].insert_one(doc)
    log_audit(
        db,
        actor=actor,
        action="model.train_started",
        entity_type="experiment",
        entity_id=exp_id,
        after_summary={"dataset": dataset, "test_strategy": test_strategy, "models": selected},
    )

    if run_sync:
        execute_training_experiment(
            experiment_id=exp_id,
            dataset=dataset,
            test_strategy=test_strategy,
            primary_metric=primary_metric,
            models_requested=selected,
            use_analyst_labels=use_analyst_labels,
            actor=actor,
            db=db,
        )
    else:
        from app.config import get_settings
        from app.jobs.runner import submit_ml_job

        if get_settings().MONGODB_URI:
            try:
                # Only use ProcessPoolExecutor when child process can connect to real MongoDB
                from app.database.mongodb import ping_db

                ok, _ = ping_db(db)
                if ok and hasattr(db, "client"):
                    submit_ml_job(
                        execute_training_experiment,
                        experiment_id=exp_id,
                        dataset=dataset,
                        test_strategy=test_strategy,
                        primary_metric=primary_metric,
                        models_requested=selected,
                        use_analyst_labels=use_analyst_labels,
                        actor=actor,
                    )
                    return {"experiment_id": exp_id, "status": ExperimentStatus.QUEUED.value}
            except Exception:
                pass
        # Fallback for in-memory DB / test mode: run via IO thread executor sharing the injected db
        from app.jobs.runner import submit_io_job

        submit_io_job(
            execute_training_experiment,
            experiment_id=exp_id,
            dataset=dataset,
            test_strategy=test_strategy,
            primary_metric=primary_metric,
            models_requested=selected,
            use_analyst_labels=use_analyst_labels,
            actor=actor,
            db=db,
        )
    return {"experiment_id": exp_id, "status": ExperimentStatus.QUEUED.value}
