from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/models", tags=["models"])


@router.get("")
def models(
    current_user: dict[str, Any] = Depends(require_permission("models:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    metrics = [dict(doc, id=str(doc["_id"])) for doc in db["model_metrics"].find({}).sort("created_at", -1).limit(100)]
    experiments = [dict(doc, id=str(doc["_id"])) for doc in db["experiments"].find({}).sort("created_at", -1).limit(100)]
    for item in metrics + experiments:
        item.pop("_id", None)
    return {"metrics": metrics, "experiments": experiments, "items": metrics}
