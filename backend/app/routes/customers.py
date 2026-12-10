from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("")
def customers(
    current_user: dict[str, Any] = Depends(require_permission("customers:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    stats: dict[str, dict[str, Any]] = {}
    for doc in db["transactions"].find({}):
        customer_id = doc.get("customer_id")
        if not customer_id:
            continue
        item = stats.setdefault(customer_id, {"customer_id": customer_id, "transactions": 0, "value": 0.0})
        item["transactions"] += 1
        item["value"] += float(doc.get("transaction_amount") or 0)
    items = sorted(stats.values(), key=lambda x: (-x["transactions"], x["customer_id"]))[:100]
    for item in items:
        item["value"] = round(item["value"], 2)
    return {"items": items, "total": len(stats)}
