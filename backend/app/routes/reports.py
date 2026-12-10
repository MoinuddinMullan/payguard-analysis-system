from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def reports(
    current_user: dict[str, Any] = Depends(require_permission("reports:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    items = [dict(doc, id=str(doc["_id"])) for doc in db["reports"].find({}).sort("generated_at", -1).limit(100)]
    for item in items:
        item.pop("_id", None)
    return {"items": items, "total": len(items)}
