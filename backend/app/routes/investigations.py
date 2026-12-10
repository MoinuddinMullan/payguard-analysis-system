from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database
from fastapi import Body
from bson import ObjectId
from app.utils.timeutils import utc_now
from app.services.audit_service import log_audit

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


@router.patch("/{case_id}")
def update_case(
    case_id: str,
    payload: dict[str, Any] = Body(...),
    current_user: dict[str, Any] = Depends(require_permission("cases:write")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    case = db["investigation_cases"].find_one({"case_id": case_id})
    if not case:
        from app.utils.errors import NotFoundError
        raise NotFoundError("Investigation case not found.")
    updates: dict[str, Any] = {"updated_at": utc_now()}
    allowed_statuses = {"OPEN", "UNDER_REVIEW", "CONFIRMED_FRAUD", "FALSE_POSITIVE", "CLOSED"}
    if "status" in payload:
        if payload["status"] not in allowed_statuses:
            from app.utils.errors import ValidationAppError
            raise ValidationAppError("Invalid case status.", [{"field": "status", "message": "Unsupported status"}])
        updates["status"] = payload["status"]
    if "disposition" in payload:
        if payload["disposition"] not in {"CONFIRMED_FRAUD", "FALSE_POSITIVE"}:
            from app.utils.errors import ValidationAppError
            raise ValidationAppError("Invalid disposition.", [{"field": "disposition", "message": "Unsupported disposition"}])
        updates["disposition"] = payload["disposition"]
        updates["disposition_at"] = utc_now()
        updates["disposition_by"] = current_user["id"]
    if "note" in payload and str(payload["note"]).strip():
        notes = case.get("notes", [])
        if len(notes) < 200:
            notes.append({
                "note_id": str(ObjectId()),
                "author_id": current_user["id"],
                "author_name": current_user["full_name"],
                "type": "note",
                "note": str(payload["note"]).strip()[:5000],
                "created_at": utc_now(),
            })
            updates["notes"] = notes
    db["investigation_cases"].update_one({"case_id": case_id}, {"$set": updates})
    updated = db["investigation_cases"].find_one({"case_id": case_id})
    result = dict(updated, id=str(updated["_id"]))
    result.pop("_id", None)
    log_audit(
        db,
        actor=current_user,
        action="case.status_changed" if "status" in payload else "case.disposition_set" if "disposition" in payload else "case.note_added",
        entity_type="investigation_case",
        entity_id=case_id,
        before_summary={"status": case.get("status"), "disposition": case.get("disposition")},
        after_summary={key: value for key, value in updates.items() if key not in {"updated_at", "notes"}},
    )
    return result
