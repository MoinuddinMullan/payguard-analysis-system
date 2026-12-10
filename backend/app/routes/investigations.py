from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/investigations", tags=["investigations"])


@router.get("")
def cases(
    current_user: dict[str, Any] = Depends(require_permission("cases:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    items = [dict(doc, id=str(doc["_id"])) for doc in db["investigation_cases"].find({}).sort("created_at", -1).limit(100)]
    for item in items:
        item.pop("_id", None)
    return {"items": items, "total": db["investigation_cases"].count_documents({})}
