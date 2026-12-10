"""MongoDB index definitions and idempotent database initializer (Master Prompt §5.4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database

from app.database.validators import COLLECTION_VALIDATORS


@dataclass(frozen=True)
class IndexSpec:
    keys: list[tuple[str, int]]
    unique: bool = False
    expire_after_seconds: int | None = None
    name: str | None = None


COLLECTION_INDEXES: dict[str, list[IndexSpec]] = {
    "users": [
        IndexSpec([("email", ASCENDING)], unique=True, name="uniq_email"),
        IndexSpec([("role", ASCENDING)], name="idx_role"),
    ],
    "transactions": [
        IndexSpec([("transaction_id", ASCENDING)], unique=True, name="uniq_transaction_id"),
        IndexSpec([("transaction_time", ASCENDING)], name="idx_txn_time"),
        IndexSpec([("customer_id", ASCENDING), ("transaction_time", ASCENDING)], name="idx_cust_time"),
        IndexSpec([("merchant_id", ASCENDING), ("transaction_time", ASCENDING)], name="idx_merch_time"),
        IndexSpec([("transaction_status", ASCENDING), ("transaction_time", ASCENDING)], name="idx_status_time"),
        IndexSpec([("payment_method", ASCENDING), ("transaction_time", ASCENDING)], name="idx_method_time"),
        IndexSpec([("provider_name", ASCENDING), ("transaction_time", ASCENDING)], name="idx_provider_time"),
        IndexSpec([("merchant_category", ASCENDING), ("transaction_time", ASCENDING)], name="idx_cat_time"),
        IndexSpec([("data_source", ASCENDING), ("transaction_time", ASCENDING)], name="idx_source_time"),
        IndexSpec([("transaction_location.state", ASCENDING), ("transaction_time", ASCENDING)], name="idx_state_time"),
        IndexSpec([("device_id", ASCENDING)], name="idx_device_id"),
        IndexSpec([("import_batch_id", ASCENDING)], name="idx_import_batch"),
        IndexSpec([("latest_prediction.risk_score", ASCENDING), ("transaction_time", ASCENDING)], name="idx_risk_time"),
    ],
    "fraud_predictions": [
        IndexSpec([("transaction_id", ASCENDING), ("predicted_at", DESCENDING)], name="idx_pred_txn_time"),
        IndexSpec([("model_id", ASCENDING), ("predicted_at", ASCENDING)], name="idx_pred_model_time"),
        IndexSpec([("risk_score", ASCENDING)], name="idx_pred_risk_score"),
    ],
    "fraud_alerts": [
        IndexSpec([("alert_id", ASCENDING)], unique=True, name="uniq_alert_id"),
        IndexSpec([("transaction_id", ASCENDING)], unique=True, name="uniq_alert_txn_id"),
        IndexSpec([("status", ASCENDING), ("created_at", DESCENDING)], name="idx_alert_status_created"),
        IndexSpec([("severity", ASCENDING), ("created_at", DESCENDING)], name="idx_alert_sev_created"),
        IndexSpec([("assigned_to", ASCENDING)], name="idx_alert_assigned"),
    ],
    "investigation_cases": [
        IndexSpec([("case_id", ASCENDING)], unique=True, name="uniq_case_id"),
        IndexSpec([("alert_id", ASCENDING)], unique=True, name="uniq_case_alert_id"),
        IndexSpec([("status", ASCENDING), ("priority", ASCENDING), ("created_at", ASCENDING)], name="idx_case_queue"),
        IndexSpec([("assigned_analyst_id", ASCENDING)], name="idx_case_analyst"),
    ],
    "model_metrics": [
        IndexSpec([("experiment_id", ASCENDING), ("model_name", ASCENDING)], unique=True, name="uniq_exp_model"),
        IndexSpec([("model_family", ASCENDING), ("created_at", DESCENDING)], name="idx_metrics_family_time"),
    ],
    "model_registry": [
        IndexSpec([("model_id", ASCENDING)], unique=True, name="uniq_model_id"),
        IndexSpec([("model_name", ASCENDING), ("version", ASCENDING)], unique=True, name="uniq_model_name_ver"),
        IndexSpec([("status", ASCENDING)], name="idx_model_status"),
    ],
    "experiments": [
        IndexSpec([("experiment_id", ASCENDING)], unique=True, name="uniq_experiment_id"),
        IndexSpec([("created_at", DESCENDING)], name="idx_exp_created"),
    ],
    "notifications": [
        IndexSpec([("recipient_user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)], name="idx_notif_user_read_time"),
        IndexSpec([("recipient_user_id", ASCENDING), ("dedupe_key", ASCENDING)], unique=True, name="uniq_notif_user_dedupe"),
        IndexSpec([("notification_id", ASCENDING)], unique=True, name="uniq_notification_id"),
    ],
    "reports": [
        IndexSpec([("report_id", ASCENDING)], unique=True, name="uniq_report_id"),
        IndexSpec([("generated_at", DESCENDING)], name="idx_report_gen_at"),
    ],
    "audit_logs": [
        IndexSpec([("created_at", DESCENDING)], name="idx_audit_created"),
        IndexSpec([("actor_user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_audit_actor_time"),
        IndexSpec([("entity_type", ASCENDING), ("entity_id", ASCENDING)], name="idx_audit_entity"),
    ],
    "merchants": [
        IndexSpec([("merchant_id", ASCENDING)], unique=True, name="uniq_merchant_id"),
        IndexSpec([("category", ASCENDING)], name="idx_merchant_cat"),
    ],
    "import_batches": [
        IndexSpec([("batch_id", ASCENDING)], unique=True, name="uniq_batch_id"),
    ],
    "revoked_tokens": [
        IndexSpec([("jti", ASCENDING)], unique=True, name="uniq_jti"),
        IndexSpec([("expires_at", ASCENDING)], expire_after_seconds=0, name="ttl_expires_at"),
    ],
}


def ensure_collections_and_indexes(db: Database) -> dict[str, Any]:
    """Idempotently create collections, apply JSON-Schema validators, and ensure all indexes."""
    existing = set(db.list_collection_names())
    created: list[str] = []
    updated: list[str] = []

    for coll_name, validator in COLLECTION_VALIDATORS.items():
        if coll_name not in existing:
            db.create_collection(
                coll_name,
                validator=validator,
                validationLevel="moderate",
                validationAction="error",
            )
            created.append(coll_name)
        else:
            db.command(
                "collMod",
                coll_name,
                validator=validator,
                validationLevel="moderate",
                validationAction="error",
            )
            updated.append(coll_name)

    index_counts: dict[str, int] = {}
    for coll_name, specs in COLLECTION_INDEXES.items():
        models = []
        for spec in specs:
            kwargs: dict[str, Any] = {"unique": spec.unique}
            if spec.name:
                kwargs["name"] = spec.name
            if spec.expire_after_seconds is not None:
                kwargs["expireAfterSeconds"] = spec.expire_after_seconds
            models.append(IndexModel(spec.keys, **kwargs))
        if models:
            db[coll_name].create_indexes(models)
        index_counts[coll_name] = len(models)

    return {"created": created, "updated": updated, "indexes_ensured": index_counts}
