"""Rebuild transactions.latest_prediction derived cache from append-only fraud_predictions (D-32)."""

from __future__ import annotations

import sys

from pymongo import DESCENDING

from app.config import get_settings
from app.database.mongodb import close_client, get_db
from app.schemas.enums import PredictionType


def rebuild_cache(db, *, company_id: str | None = None) -> int:
    updated = 0
    query = {"company_id": company_id} if company_id else {}
    for txn in db["transactions"].find(query, {"transaction_id": 1, "company_id": 1}):
        tid = txn["transaction_id"]
        pred_query: dict[str, str] = {"transaction_id": tid}
        if txn.get("company_id"):
            pred_query["company_id"] = txn["company_id"]
        sup = list(
            db["fraud_predictions"]
            .find({**pred_query, "prediction_type": PredictionType.SUPERVISED.value})
            .sort("predicted_at", DESCENDING)
            .limit(1)
        )
        anom = list(
            db["fraud_predictions"]
            .find({**pred_query, "prediction_type": PredictionType.ANOMALY.value})
            .sort("predicted_at", DESCENDING)
            .limit(1)
        )
        s = sup[0] if sup else None
        a = anom[0] if anom else None
        if not s and not a:
            cache = None
        else:
            primary = s or a
            cache = {
                "prediction_id": str(primary["_id"]),
                "model_id": primary.get("model_id"),
                "model_name": primary.get("model_name"),
                "model_version": primary.get("model_version"),
                "risk_score": s.get("risk_score") if s else None,
                "risk_level": s.get("risk_level") if s else None,
                "anomaly_score": a.get("anomaly_score") if a else None,
                "predicted_at": primary.get("predicted_at"),
            }
        db["transactions"].update_one({"transaction_id": tid}, {"$set": {"latest_prediction": cache}})
        updated += 1
    return updated


def main() -> int:
    if not get_settings().MONGODB_URI:
        print("ERROR: MONGODB_URI is not configured in backend/.env")
        return 1
    db = get_db()
    try:
        n = rebuild_cache(db)
        print(f"Rebuilt latest_prediction cache for {n} transactions.")
        return 0
    finally:
        close_client()


if __name__ == "__main__":
    sys.exit(main())
