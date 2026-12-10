from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/merchants", tags=["merchants"])


@router.get("")
def merchants(
    current_user: dict[str, Any] = Depends(require_permission("analytics:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    stats: dict[str, dict[str, Any]] = {}
    for doc in db["transactions"].find({}):
        merchant_id = doc.get("merchant_id")
        if not merchant_id:
            continue
        item = stats.setdefault(
            merchant_id,
            {"merchant_id": merchant_id, "merchant_name": doc.get("merchant_name"), "merchant_category": doc.get("merchant_category"), "transactions": 0, "successful": 0, "failed": 0, "value": 0.0},
        )
        item["transactions"] += 1
        item["successful"] += doc.get("transaction_status") == "SUCCESS"
        item["failed"] += doc.get("transaction_status") == "FAILED"
        item["value"] += float(doc.get("transaction_amount") or 0)
    items = sorted(stats.values(), key=lambda x: (-x["transactions"], x["merchant_id"]))[:100]
    for item in items:
        item["value"] = round(item["value"], 2)
        eligible = item["successful"] + item["failed"]
        item["success_rate"] = round(item["successful"] / eligible * 100, 2) if eligible else None
    return {"items": items, "total": len(stats), "active_merchants": db["merchants"].count_documents({"is_active": True})}
