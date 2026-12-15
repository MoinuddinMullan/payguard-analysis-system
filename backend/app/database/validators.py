"""MongoDB JSON-Schema validators for PayGuard collections (Master Prompt §5.1–§5.3)."""

from __future__ import annotations

from typing import Any

from app.schemas.enums import (
    AccountStatus,
    AlertSource,
    AlertStatus,
    CaseStatus,
    ConnectionStatus,
    DataSource,
    DeviceType,
    Disposition,
    ExperimentStatus,
    LabelSource,
    MerchantCategory,
    ModelStatus,
    NotificationCategory,
    PaymentMethod,
    PredictionType,
    Priority,
    ReportType,
    RiskLevel,
    Role,
    Severity,
    TransactionStatus,
)


def _ev(enum_cls: type) -> list[str]:
    return [e.value for e in enum_cls]


COLLECTION_VALIDATORS: dict[str, dict[str, Any]] = {
    "users": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["full_name", "username", "username_lower", "password_hash", "role", "is_active", "created_at"],
            "properties": {
                "full_name": {"bsonType": "string", "minLength": 1},
                "username": {"bsonType": "string", "minLength": 2, "maxLength": 60},
                "username_lower": {"bsonType": "string", "minLength": 2, "maxLength": 60},
                "email": {"bsonType": ["string", "null"]},
                "company_id": {"bsonType": ["string", "null"]},
                "company_name": {"bsonType": ["string", "null"]},
                "password_hash": {"bsonType": "string", "minLength": 10},
                "role": {"enum": _ev(Role)},
                "status": {"enum": _ev(AccountStatus)},
                "is_demo": {"bsonType": "bool"},
                "is_active": {"bsonType": "bool"},
                "must_change_password": {"bsonType": "bool"},
            },
        }
    },
    "company_connections": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["company_id", "status", "pii_salt", "created_at"],
            "properties": {
                "company_id": {"bsonType": "string", "minLength": 1},
                "gateway": {"bsonType": ["string", "null"]},
                "credentials_encrypted": {"bsonType": ["string", "null"]},
                "credentials_last4": {"bsonType": ["string", "null"]},
                "status": {"enum": _ev(ConnectionStatus)},
                "consecutive_failures": {"bsonType": "int", "minimum": 0},
                "push_key_prefix": {"bsonType": ["string", "null"]},
                "push_key_hash": {"bsonType": ["string", "null"]},
                "push_key_last4": {"bsonType": ["string", "null"]},
                "pii_salt": {"bsonType": "string", "minLength": 16},
            },
        }
    },
    "transactions": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "company_id",
                "transaction_id",
                "customer_id",
                "transaction_amount",
                "currency",
                "transaction_time",
                "payment_method",
                "transaction_status",
                "data_source",
                "created_at",
            ],
            "properties": {
                "company_id": {"bsonType": "string", "minLength": 1, "maxLength": 32},
                "transaction_id": {"bsonType": "string", "minLength": 1, "maxLength": 64},
                "external_id": {"bsonType": ["string", "null"]},
                "customer_id": {"bsonType": "string", "minLength": 1, "maxLength": 64},
                "merchant_id": {"bsonType": ["string", "null"]},
                "merchant_category": {"enum": _ev(MerchantCategory) + [None]},
                "device_type": {"enum": _ev(DeviceType) + [None]},
                "transaction_amount": {"bsonType": ["double", "int"], "minimum": 0},
                "currency": {"enum": ["INR"]},
                "transaction_time": {"bsonType": "date"},
                "payment_method": {"enum": _ev(PaymentMethod)},
                "transaction_status": {"enum": _ev(TransactionStatus)},
                "failure_reason": {"bsonType": ["string", "null"]},
                "is_fraud": {"bsonType": ["bool", "null"]},
                "label_source": {"enum": _ev(LabelSource) + [None]},
                "data_source": {"enum": _ev(DataSource)},
            },
        }
    },
    "fraud_predictions": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["company_id", "transaction_id", "model_id", "model_name", "model_version", "prediction_type", "predicted_at"],
            "properties": {
                "company_id": {"bsonType": "string", "minLength": 1},
                "transaction_id": {"bsonType": "string"},
                "model_id": {"bsonType": "string"},
                "prediction_type": {"enum": _ev(PredictionType)},
                "fraud_probability": {"bsonType": ["double", "int", "null"], "minimum": 0, "maximum": 1},
                "risk_score": {"bsonType": ["int", "null"], "minimum": 0, "maximum": 100},
                "risk_level": {"enum": _ev(RiskLevel) + [None]},
                "anomaly_score": {"bsonType": ["double", "int", "null"], "minimum": 0, "maximum": 1},
            },
        }
    },
    "fraud_alerts": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["company_id", "alert_id", "transaction_id", "alert_source", "severity", "status", "created_at"],
            "properties": {
                "company_id": {"bsonType": "string", "minLength": 1},
                "alert_id": {"bsonType": "string"},
                "transaction_id": {"bsonType": "string"},
                "alert_source": {"enum": _ev(AlertSource)},
                "severity": {"enum": [Severity.MEDIUM.value, Severity.HIGH.value, Severity.CRITICAL.value]},
                "status": {"enum": _ev(AlertStatus)},
            },
        }
    },
    "investigation_cases": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["company_id", "case_id", "alert_id", "transaction_id", "priority", "status", "created_at"],
            "properties": {
                "company_id": {"bsonType": "string", "minLength": 1},
                "case_id": {"bsonType": "string"},
                "alert_id": {"bsonType": "string"},
                "transaction_id": {"bsonType": "string"},
                "priority": {"enum": _ev(Priority)},
                "status": {"enum": _ev(CaseStatus)},
                "disposition": {"enum": _ev(Disposition) + [None]},
                "notes": {"bsonType": "array", "maxItems": 200},
            },
        }
    },
    "model_metrics": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["experiment_id", "model_id", "model_name", "model_family", "model_version", "status", "created_at"],
            "properties": {
                "experiment_id": {"bsonType": "string"},
                "model_id": {"bsonType": "string"},
                "model_family": {"enum": ["supervised", "anomaly"]},
                "status": {"enum": _ev(ModelStatus)},
            },
        }
    },
    "notifications": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["notification_id", "recipient_user_id", "category", "severity", "title", "is_read", "created_at"],
            "properties": {
                "company_id": {"bsonType": ["string", "null"]},
                "notification_id": {"bsonType": "string"},
                "category": {"enum": _ev(NotificationCategory)},
                "severity": {"enum": _ev(Severity)},
                "is_read": {"bsonType": "bool"},
            },
        }
    },
    "reports": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["report_id", "report_type", "title", "generated_by", "status", "generated_at"],
            "properties": {
                "company_id": {"bsonType": ["string", "null"]},
                "report_id": {"bsonType": "string"},
                "report_type": {"enum": _ev(ReportType)},
                "status": {"enum": ["PENDING", "COMPLETED", "FAILED"]},
            },
        }
    },
    "audit_logs": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["actor_name", "actor_role", "action", "entity_type", "created_at"],
            "properties": {
                "company_id": {"bsonType": ["string", "null"]},
                "action": {"bsonType": "string"},
                "entity_type": {"bsonType": "string"},
            },
        }
    },
    "app_settings": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["risk", "cases", "sla_hours"],
        }
    },
    "merchants": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["company_id", "merchant_id", "merchant_name", "category", "is_active", "created_at"],
            "properties": {
                "company_id": {"bsonType": "string", "minLength": 1},
                "merchant_id": {"bsonType": "string"},
                "merchant_name": {"bsonType": "string"},
                "category": {"enum": _ev(MerchantCategory)},
                "is_active": {"bsonType": "bool"},
            },
        }
    },
    "import_batches": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["company_id", "batch_id", "filename", "uploaded_by", "status", "started_at"],
            "properties": {
                "company_id": {"bsonType": "string", "minLength": 1},
            },
        }
    },
    "model_registry": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["model_id", "model_name", "model_family", "version", "status", "created_at"],
            "properties": {
                "model_family": {"enum": ["supervised", "anomaly"]},
                "status": {"enum": _ev(ModelStatus)},
            },
        }
    },
    "experiments": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["experiment_id", "status", "progress", "created_at"],
            "properties": {
                "status": {"enum": _ev(ExperimentStatus)},
                "progress": {"bsonType": ["int", "double"], "minimum": 0, "maximum": 100},
            },
        }
    },
    "revoked_tokens": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["jti", "expires_at", "revoked_at"],
        }
    },
    "counters": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["seq"],
        }
    },
}
