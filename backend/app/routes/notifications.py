from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    current_user: dict[str, Any] = Depends(require_permission("notifications:own")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    docs = db["notifications"].find({"recipient_user_id": current_user["id"]}).sort("created_at", -1).limit(100)
    items = [dict(doc, id=str(doc["_id"])) for doc in docs]
    for item in items:
        item.pop("_id", None)
    unread = sum(not item.get("is_read", False) for item in items)
    return {"items": items, "total": len(items), "unread": unread}
