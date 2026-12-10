from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/fraud", tags=["fraud"])


@router.get("/alerts")
def list_alerts(
    current_user: dict[str, Any] = Depends(require_permission("fraud:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    items = [dict(doc, id=str(doc["_id"])) for doc in db["fraud_alerts"].find({}).sort("created_at", -1).limit(100)]
    for item in items:
        item.pop("_id", None)
    return {"items": items, "total": db["fraud_alerts"].count_documents({})}


@router.get("/predictions")
def predictions(
    current_user: dict[str, Any] = Depends(require_permission("fraud:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    items = [dict(doc, id=str(doc["_id"])) for doc in db["fraud_predictions"].find({}).sort("predicted_at", -1).limit(100)]
    for item in items:
        item.pop("_id", None)
    return {"items": items, "total": db["fraud_predictions"].count_documents({})}
