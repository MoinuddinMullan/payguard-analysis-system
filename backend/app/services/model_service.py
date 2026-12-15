"""Model Lab listing, comparison, datasets summary, and experiment orchestration (§6.3 & §7.6)."""

from __future__ import annotations

import csv
import io
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database

from app.ml.model_registry import deploy_model
from app.ml.train import (
    ANOMALY_MODEL_NAMES,
    SUPERVISED_MODEL_NAMES,
    start_experiment_async,
)
from app.schemas.enums import ModelStatus
from app.services.settings_service import ensure_default_settings
from app.utils.csv_safe import sanitize_csv_cell
from app.utils.errors import NotFoundError, ValidationAppError
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import to_iso_z


def list_models_overview(db: Database) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    models_cfg = settings_doc.get("models") or {}
    active_sup_id = models_cfg.get("active_supervised_model_id")
    active_anom_id = models_cfg.get("active_anomaly_model_id")

    reg_docs = [serialize_doc(d) for d in db["model_registry"].find({}).sort("created_at", DESCENDING)]
    metrics_docs = [serialize_doc(d) for d in db["model_metrics"].find({}).sort("created_at", DESCENDING)]
    exp_docs = [serialize_doc(d) for d in db["experiments"].find({}).sort("created_at", DESCENDING).limit(25)]

    metrics_by_model_id = {m["model_id"]: m for m in metrics_docs if m and m.get("model_id")}

    supervised: list[dict[str, Any]] = []
    anomaly: list[dict[str, Any]] = []
    for r in reg_docs:
        if not r:
            continue
        m = metrics_by_model_id.get(r["model_id"]) or {}
        enriched = {
            **r,
            "is_active": r["model_id"] in (active_sup_id, active_anom_id),
            "pr_auc": m.get("pr_auc"),
            "roc_auc": m.get("roc_auc"),
            "f1_score": m.get("f1_score"),
            "precision": m.get("precision"),
            "recall": m.get("recall"),
            "hyperparameters": m.get("hyperparameters"),
            "benchmark_only": m.get("benchmark_only", r["model_family"] == "anomaly"),
        }
        if r["model_family"] == "supervised":
            supervised.append(enriched)
        else:
            anomaly.append(enriched)

    return {
        "supervised": supervised,
        "anomaly": anomaly,
        "active_supervised_model_id": active_sup_id,
        "active_anomaly_model_id": active_anom_id,
        "supported_supervised": SUPERVISED_MODEL_NAMES,
        "supported_anomaly": ANOMALY_MODEL_NAMES,
        "metrics": [m for m in metrics_docs if m],
        "items": [m for m in metrics_docs if m],
        "experiments": [e for e in exp_docs if e],
    }


def get_active_models(db: Database) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    models_cfg = settings_doc.get("models") or {}
    sup_id = models_cfg.get("active_supervised_model_id")
    anom_id = models_cfg.get("active_anomaly_model_id")
    sup = serialize_doc(db["model_registry"].find_one({"model_id": sup_id})) if sup_id else None
    anom = serialize_doc(db["model_registry"].find_one({"model_id": anom_id})) if anom_id else None
    return {"active_supervised": sup, "active_anomaly": anom}


def compare_models(
    db: Database,
    *,
    family: str | None = None,
    experiment_id: str | None = None,
) -> dict[str, Any]:
    filt: dict[str, Any] = {}
    if family:
        if family not in ("supervised", "anomaly"):
            raise ValidationAppError("family must be 'supervised' or 'anomaly'.", [{"field": "family", "message": "Invalid family"}])
        filt["model_family"] = family
    if experiment_id:
        filt["experiment_id"] = experiment_id

    metrics = [serialize_doc(d) for d in db["model_metrics"].find(filt).sort("created_at", DESCENDING)]
    metrics = [m for m in metrics if m is not None]
    if not experiment_id and metrics:
        # Default to latest experiment for each family unless experiment_id specified
        latest_exp = metrics[0]["experiment_id"]
        metrics = [m for m in metrics if m["experiment_id"] == latest_exp]

    return {"experiment_id": metrics[0]["experiment_id"] if metrics else experiment_id, "items": metrics}


def compare_models_csv(
    db: Database,
    *,
    family: str | None = None,
    experiment_id: str | None = None,
) -> str:
    data = compare_models(db, family=family, experiment_id=experiment_id)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "experiment_id",
        "model_id",
        "model_name",
        "model_family",
        "model_version",
        "dataset_name",
        "test_strategy",
        "precision",
        "recall",
        "f1_score",
        "roc_auc",
        "pr_auc",
        "brier_score",
        "training_seconds",
        "inference_ms_per_1k",
        "synthetic_data_warning",
    ])
    for m in data["items"]:
        writer.writerow([
            sanitize_csv_cell(m.get("experiment_id")),
            sanitize_csv_cell(m.get("model_id")),
            sanitize_csv_cell(m.get("model_name")),
            sanitize_csv_cell(m.get("model_family")),
            sanitize_csv_cell(m.get("model_version")),
            sanitize_csv_cell(m.get("dataset_name")),
            sanitize_csv_cell(m.get("test_strategy")),
            sanitize_csv_cell(m.get("precision")),
            sanitize_csv_cell(m.get("recall")),
            sanitize_csv_cell(m.get("f1_score")),
            sanitize_csv_cell(m.get("roc_auc")),
            sanitize_csv_cell(m.get("pr_auc")),
            sanitize_csv_cell(m.get("brier_score")),
            sanitize_csv_cell(m.get("training_seconds")),
            sanitize_csv_cell(m.get("inference_ms_per_1k")),
            sanitize_csv_cell(m.get("synthetic_data_warning")),
        ])
    return output.getvalue()


def list_experiments(db: Database, *, page: int = 1, page_size: int = 25) -> dict[str, Any]:
    total = int(db["experiments"].count_documents({}))
    docs = db["experiments"].find({}).sort("created_at", DESCENDING).skip((page - 1) * page_size).limit(page_size)
    return paginated_response([serialize_doc(d) for d in docs], page, page_size, total)


def get_experiment(db: Database, experiment_id: str) -> dict[str, Any]:
    doc = db["experiments"].find_one({"experiment_id": experiment_id})
    if not doc:
        raise NotFoundError(f"Experiment {experiment_id} not found.")
    out = serialize_doc(doc)
    assert out is not None
    return out


def list_selectable_datasets(db: Database) -> dict[str, Any]:
    datasets: list[dict[str, Any]] = []

    def _summarize(name: str, label: str, query: dict[str, Any]) -> dict[str, Any] | None:
        docs = list(
            db["transactions"].find(
                query,
                {"transaction_time": 1, "is_fraud": 1, "label_source": 1, "data_source": 1},
            )
        )
        if not docs:
            return None
        labelled = [d for d in docs if d.get("is_fraud") in (True, False)]
        positives = sum(1 for d in labelled if d.get("is_fraud") is True)
        times = [d["transaction_time"] for d in docs if d.get("transaction_time")]
        return {
            "name": name,
            "label": label,
            "rows": len(docs),
            "labelled_rows": len(labelled),
            "positives": positives,
            "trainable": positives >= 60,
            "time_range": {
                "min": to_iso_z(min(times)) if times else None,
                "max": to_iso_z(max(times)) if times else None,
            },
            "label_sources": sorted({str(d["label_source"]) for d in labelled if d.get("label_source")}),
            "data_sources": sorted({str(d["data_source"]) for d in docs if d.get("data_source")}),
        }

    syn = _summarize("synthetic_demo", "Synthetic Demo Dataset", {"data_source": "synthetic_demo"})
    if syn:
        datasets.append(syn)

    for batch in db["import_batches"].find({"status": "COMPLETED"}).sort("started_at", DESCENDING).limit(20):
        bid = batch.get("batch_id")
        if bid:
            item = _summarize(bid, f"Import {bid} ({batch.get('filename')})", {"import_batch_id": bid})
            if item:
                datasets.append(item)

    all_lbl = _summarize("all_labelled", "All Labelled Transactions", {"is_fraud": {"$in": [True, False]}})
    if all_lbl:
        datasets.append(all_lbl)

    return {"items": datasets}


__all__ = [
    "compare_models",
    "compare_models_csv",
    "deploy_model",
    "get_active_models",
    "get_experiment",
    "list_experiments",
    "list_models_overview",
    "list_selectable_datasets",
    "start_experiment_async",
]
