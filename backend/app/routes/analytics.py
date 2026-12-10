from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _transactions(db: Database) -> list[dict[str, Any]]:
    return list(db["transactions"].find({}))


@router.get("/overview")
def overview(
    current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    docs = _transactions(db)
    total = len(docs)
    success = sum(d.get("transaction_status") == "SUCCESS" for d in docs)
    failed = sum(d.get("transaction_status") == "FAILED" for d in docs)
    pending = sum(d.get("transaction_status") == "PENDING" for d in docs)
    flagged = sum(d.get("transaction_status") == "FLAGGED" for d in docs)
    eligible = success + failed
    fraud_alerts = sum(d.get("latest_prediction") is not None for d in docs)
    reasons: dict[str, int] = {}
    for doc in docs:
        if doc.get("transaction_status") == "FAILED":
            reason = doc.get("failure_reason") or "Unspecified"
            reasons[reason] = reasons.get(reason, 0) + 1
    return {
        "total_transactions": total,
        "successful_payments": success,
        "failed_payments": failed,
        "pending_payments": pending,
        "flagged_payments": flagged,
        "success_rate": round(success / eligible * 100, 2) if eligible else None,
        "failure_rate": round(failed / eligible * 100, 2) if eligible else None,
        "total_transaction_value": round(sum(float(d.get("transaction_amount") or 0) for d in docs), 2),
        "failed_payment_value": round(
            sum(float(d.get("transaction_amount") or 0) for d in docs if d.get("transaction_status") == "FAILED"),
            2,
        ),
        "potential_fraud_alerts": db["fraud_alerts"].count_documents({}),
        "failure_reasons": [{"reason": key, "count": value} for key, value in sorted(reasons.items(), key=lambda p: -p[1])],
        "data_scope": "excludes pending and flagged from success/failure rate",
    }


@router.get("/failures")
def failures(
    current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    docs = [d for d in _transactions(db) if d.get("transaction_status") == "FAILED"]
    reasons: dict[str, int] = {}
    methods: dict[str, dict[str, int]] = {}
    for doc in docs:
        reason = doc.get("failure_reason") or "Unspecified"
        reasons[reason] = reasons.get(reason, 0) + 1
        method = doc.get("payment_method") or "UNKNOWN"
        bucket = methods.setdefault(method, {"total": 0, "failed": 0})
        bucket["failed"] += 1
    return {
        "failed_payments": len(docs),
        "failed_payment_value": round(sum(float(d.get("transaction_amount") or 0) for d in docs), 2),
        "failure_reasons": [{"reason": k, "count": v} for k, v in sorted(reasons.items(), key=lambda p: -p[1])],
        "payment_methods": [{"payment_method": k, "failed": v["failed"]} for k, v in methods.items()],
    }
