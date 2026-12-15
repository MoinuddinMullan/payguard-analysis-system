"""Filter-options metadata route scoped per tenant."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.enums import DataSource, FailureReason, MerchantCategory, PaymentMethod, TransactionStatus
from app.security.permissions import require_authenticated
from app.security.tenant import TenantScope, apply_tenant_match, get_tenant_scope
from app.services.settings_service import ensure_default_settings
from app.utils.timeutils import to_iso_z

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/filter-options")
def get_filter_options(
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_authenticated()),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    risk_cfg = settings_doc.get("risk", {})
    medium_min = int(risk_cfg.get("medium_min", 40))
    high_min = int(risk_cfg.get("high_min", 70))
    critical_min = int(risk_cfg.get("critical_min", 90))

    t_match = apply_tenant_match({}, scope.company_id)

    merchants = [
        {
            "merchant_id": m.get("merchant_id"),
            "merchant_name": m.get("merchant_name"),
            "category": m.get("category"),
        }
        for m in db["merchants"].find(t_match, {"_id": 0, "merchant_id": 1, "merchant_name": 1, "category": 1}).sort("merchant_id", ASCENDING)
    ]

    providers = sorted([str(p) for p in db["transactions"].distinct("provider_name", t_match) if p])
    states = sorted([str(s) for s in db["transactions"].distinct("transaction_location.state", t_match) if s])
    sources_present = sorted([str(s) for s in db["transactions"].distinct("data_source", t_match) if s])
    models = [
        {
            "model_id": m.get("model_id"),
            "model_name": m.get("model_name"),
            "version": m.get("version"),
            "status": m.get("status"),
            "model_family": m.get("model_family"),
        }
        for m in db["model_registry"].find({}, {"_id": 0}).sort("created_at", DESCENDING)
    ]

    earliest = list(db["transactions"].find(t_match, {"transaction_time": 1}).sort("transaction_time", ASCENDING).limit(1))
    latest = list(db["transactions"].find(t_match, {"transaction_time": 1}).sort("transaction_time", DESCENDING).limit(1))
    min_dt = to_iso_z(earliest[0]["transaction_time"]) if earliest else None
    max_dt = to_iso_z(latest[0]["transaction_time"]) if latest else None

    return {
        "merchants": merchants,
        "categories": [c.value for c in MerchantCategory],
        "payment_methods": [m.value for m in PaymentMethod],
        "statuses": [s.value for s in TransactionStatus],
        "failure_reasons": [r.value for r in FailureReason],
        "providers": providers,
        "states": states,
        "data_sources": [d.value for d in DataSource],
        "data_sources_present": sources_present,
        "contains_simulated_data": any(s in (DataSource.SYNTHETIC_DEMO.value, DataSource.SIMULATOR.value) for s in sources_present),
        "models": models,
        "risk_bands": {
            "medium_min": medium_min,
            "high_min": high_min,
            "critical_min": critical_min,
            "labels": {
                "LOW": f"Low (0–{medium_min - 1})",
                "MEDIUM": f"Medium ({medium_min}–{high_min - 1})",
                "HIGH": f"High ({high_min}–{critical_min - 1})",
                "CRITICAL": f"Critical ({critical_min}–100)",
            },
        },
        "data_range": {"min": min_dt, "max": max_dt},
    }
