"""MongoDB index definitions and idempotent database initializer (Multi-Company §6.1)."""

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
    partial_filter_expression: dict[str, Any] | None = None


COLLECTION_INDEXES: dict[str, list[IndexSpec]] = {
    "users": [
        IndexSpec([("username_lower", ASCENDING)], unique=True, name="uniq_username_lower"),
        IndexSpec(
            [("email", ASCENDING)],
            unique=True,
            name="uniq_email_partial",
            partial_filter_expression={"email": {"$type": "string"}},
        ),
        IndexSpec([("company_id", ASCENDING)], name="idx_user_company_id"),
        IndexSpec([("role", ASCENDING), ("status", ASCENDING)], name="idx_role_status"),
    ],
    "company_connections": [
        IndexSpec([("company_id", ASCENDING)], unique=True, name="uniq_conn_company_id"),
        IndexSpec([("push_key_prefix", ASCENDING)], name="idx_conn_push_prefix"),
        IndexSpec([("status", ASCENDING)], name="idx_conn_status"),
    ],
    "transactions": [
        IndexSpec([("transaction_id", ASCENDING)], unique=True, name="uniq_transaction_id"),
        IndexSpec(
            [("company_id", ASCENDING), ("external_id", ASCENDING)],
            unique=True,
            name="uniq_company_external_id",
            partial_filter_expression={"external_id": {"$type": "string"}},
        ),
        IndexSpec([("company_id", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_txn_time"),
        IndexSpec([("transaction_time", ASCENDING)], name="idx_txn_time"),
        IndexSpec([("company_id", ASCENDING), ("customer_id", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_cust_time"),
        IndexSpec([("company_id", ASCENDING), ("merchant_id", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_merch_time"),
        IndexSpec([("company_id", ASCENDING), ("transaction_status", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_status_time"),
        IndexSpec([("company_id", ASCENDING), ("payment_method", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_method_time"),
        IndexSpec([("company_id", ASCENDING), ("provider_name", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_provider_time"),
        IndexSpec([("company_id", ASCENDING), ("merchant_category", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_cat_time"),
        IndexSpec([("company_id", ASCENDING), ("data_source", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_source_time"),
        IndexSpec([("company_id", ASCENDING), ("transaction_location.state", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_state_time"),
        IndexSpec([("company_id", ASCENDING), ("device_id", ASCENDING)], name="idx_company_device_id"),
        IndexSpec([("company_id", ASCENDING), ("import_batch_id", ASCENDING)], name="idx_company_import_batch"),
        IndexSpec([("company_id", ASCENDING), ("latest_prediction.risk_score", ASCENDING), ("transaction_time", ASCENDING)], name="idx_company_risk_time"),
    ],
    "fraud_predictions": [
        IndexSpec([("company_id", ASCENDING), ("transaction_id", ASCENDING), ("predicted_at", DESCENDING)], name="idx_company_pred_txn_time"),
        IndexSpec([("company_id", ASCENDING), ("model_id", ASCENDING), ("predicted_at", ASCENDING)], name="idx_company_pred_model_time"),
        IndexSpec([("company_id", ASCENDING), ("risk_score", ASCENDING)], name="idx_company_pred_risk_score"),
    ],
    "fraud_alerts": [
        IndexSpec([("alert_id", ASCENDING)], unique=True, name="uniq_alert_id"),
        IndexSpec([("transaction_id", ASCENDING)], unique=True, name="uniq_alert_txn_id"),
        IndexSpec([("company_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)], name="idx_company_alert_status_created"),
        IndexSpec([("company_id", ASCENDING), ("severity", ASCENDING), ("created_at", DESCENDING)], name="idx_company_alert_sev_created"),
        IndexSpec([("company_id", ASCENDING), ("assigned_to", ASCENDING)], name="idx_company_alert_assigned"),
    ],
    "investigation_cases": [
        IndexSpec([("case_id", ASCENDING)], unique=True, name="uniq_case_id"),
        IndexSpec([("alert_id", ASCENDING)], unique=True, name="uniq_case_alert_id"),
        IndexSpec([("company_id", ASCENDING), ("status", ASCENDING), ("priority", ASCENDING), ("created_at", ASCENDING)], name="idx_company_case_queue"),
        IndexSpec([("company_id", ASCENDING), ("assigned_analyst_id", ASCENDING)], name="idx_company_case_analyst"),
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
        IndexSpec([("company_id", ASCENDING), ("recipient_user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)], name="idx_company_notif_user_read_time"),
        IndexSpec([("recipient_user_id", ASCENDING), ("dedupe_key", ASCENDING)], unique=True, name="uniq_notif_user_dedupe"),
        IndexSpec([("notification_id", ASCENDING)], unique=True, name="uniq_notification_id"),
    ],
    "reports": [
        IndexSpec([("report_id", ASCENDING)], unique=True, name="uniq_report_id"),
        IndexSpec([("company_id", ASCENDING), ("generated_at", DESCENDING)], name="idx_company_report_gen_at"),
    ],
    "audit_logs": [
        IndexSpec([("company_id", ASCENDING), ("created_at", DESCENDING)], name="idx_company_audit_created"),
        IndexSpec([("created_at", DESCENDING)], name="idx_audit_created"),
        IndexSpec([("actor_user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_audit_actor_time"),
        IndexSpec([("entity_type", ASCENDING), ("entity_id", ASCENDING)], name="idx_audit_entity"),
    ],
    "merchants": [
        IndexSpec([("company_id", ASCENDING), ("merchant_id", ASCENDING)], unique=True, name="uniq_company_merchant_id"),
        IndexSpec([("company_id", ASCENDING), ("category", ASCENDING)], name="idx_company_merchant_cat"),
    ],
    "import_batches": [
        IndexSpec([("batch_id", ASCENDING)], unique=True, name="uniq_batch_id"),
        IndexSpec([("company_id", ASCENDING), ("started_at", DESCENDING)], name="idx_company_import_started"),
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
            if spec.partial_filter_expression is not None:
                kwargs["partialFilterExpression"] = spec.partial_filter_expression
            models.append(IndexModel(spec.keys, **kwargs))
        if models:
            db[coll_name].create_indexes(models)
        index_counts[coll_name] = len(models)

    return {"created": created, "updated": updated, "indexes_ensured": index_counts}
