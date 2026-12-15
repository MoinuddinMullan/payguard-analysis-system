"""Investigation Center case workflow, state machine, SLA, notes, and label write-back (§6.4.3)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.schemas.enums import (
    AlertSource,
    AlertStatus,
    CaseStatus,
    Disposition,
    NotificationCategory,
    PredictionType,
    Priority,
    Severity,
    TransactionStatus,
)
from app.security.permissions import has_permission
from app.services.audit_service import log_audit
from app.services.notification_service import notify
from app.services.settings_service import ensure_default_settings
from app.utils.errors import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.utils.ids import next_id
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import ensure_utc, to_iso_z, utc_now

UTC = timezone.utc

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    CaseStatus.OPEN.value: {CaseStatus.UNDER_REVIEW.value},
    CaseStatus.UNDER_REVIEW.value: {
        CaseStatus.OPEN.value,
        CaseStatus.CONFIRMED_FRAUD.value,
        CaseStatus.FALSE_POSITIVE.value,
    },
    CaseStatus.CONFIRMED_FRAUD.value: {CaseStatus.CLOSED.value},
    CaseStatus.FALSE_POSITIVE.value: {CaseStatus.CLOSED.value},
    CaseStatus.CLOSED.value: {CaseStatus.UNDER_REVIEW.value},
}


def _priority_from_severity(severity: str) -> str:
    if severity == Severity.CRITICAL.value:
        return Priority.CRITICAL.value
    if severity == Severity.HIGH.value:
        return Priority.HIGH.value
    if severity == Severity.MEDIUM.value:
        return Priority.MEDIUM.value
    return Priority.LOW.value


def ensure_case_for_alert(
    db: Database,
    *,
    alert_doc: dict[str, Any],
    priority: str | None = None,
    assigned_analyst_id: str | None = None,
    actor: dict[str, Any] | None = None,
) -> dict[str, Any]:
    existing = db["investigation_cases"].find_one({"alert_id": alert_doc["alert_id"]})
    if existing:
        return existing

    settings_doc = ensure_default_settings(db)
    sla_cfg = settings_doc.get("sla_hours", {"CRITICAL": 1, "HIGH": 4, "MEDIUM": 24, "LOW": 72})
    prio = priority or _priority_from_severity(str(alert_doc.get("severity") or "MEDIUM"))
    if prio not in {p.value for p in Priority}:
        raise ValidationAppError("Invalid priority.", [{"field": "priority", "message": "Unsupported priority"}])

    now = utc_now()
    sla_hours = int(sla_cfg.get(prio, 24))
    case_id = next_id(db, "CASE")
    company_id = alert_doc.get("company_id")
    eff_assignee = assigned_analyst_id
    if eff_assignee is None and company_id:
        owner = db["users"].find_one({"company_id": company_id, "role": "company"}, {"_id": 1})
        if owner:
            eff_assignee = str(owner["_id"])
    case_doc = {
        "company_id": company_id,
        "case_id": case_id,
        "alert_id": alert_doc["alert_id"],
        "transaction_id": alert_doc["transaction_id"],
        "assigned_analyst_id": eff_assignee,
        "priority": prio,
        "status": CaseStatus.OPEN.value,
        "disposition": None,
        "disposition_at": None,
        "disposition_by": None,
        "notes": [],
        "sla_due_at": now + timedelta(hours=sla_hours),
        "created_by": actor["id"] if actor else "system",
        "created_at": now,
        "updated_at": now,
        "closed_at": None,
    }
    try:
        res = db["investigation_cases"].insert_one(case_doc)
        case_doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        existing = db["investigation_cases"].find_one({"alert_id": alert_doc["alert_id"]})
        if existing:
            return existing
        raise

    db["fraud_alerts"].update_one(
        {"alert_id": alert_doc["alert_id"]},
        {"$set": {"case_id": case_id, "assigned_to": eff_assignee, "updated_at": now}},
    )
    log_audit(
        db,
        actor=actor,
        action="case.created",
        entity_type="investigation_case",
        company_id=company_id,
        entity_id=case_id,
        after_summary={"alert_id": alert_doc["alert_id"], "transaction_id": alert_doc["transaction_id"], "priority": prio},
    )
    return case_doc


def create_case(
    db: Database,
    *,
    company_id: str | None = None,
    alert_id: str | None = None,
    transaction_id: str | None = None,
    priority: str | None = None,
    assigned_analyst_id: str | None = None,
    actor: dict[str, Any],
) -> dict[str, Any]:
    if not alert_id and not transaction_id:
        raise ValidationAppError("Provide alert_id or transaction_id.", [{"field": "alert_id", "message": "Required"}])

    alert_doc = None
    if alert_id:
        alert_match: dict[str, Any] = {"alert_id": alert_id}
        if company_id:
            alert_match["company_id"] = company_id
        alert_doc = db["fraud_alerts"].find_one(alert_match)
        if not alert_doc:
            raise NotFoundError(f"Alert {alert_id} not found.")
    elif transaction_id:
        txn_match: dict[str, Any] = {"transaction_id": transaction_id}
        if company_id:
            txn_match["company_id"] = company_id
        txn = db["transactions"].find_one(txn_match)
        if not txn:
            raise NotFoundError(f"Transaction {transaction_id} not found.")
        effective_company_id = company_id or txn.get("company_id")
        alert_doc = db["fraud_alerts"].find_one(
            {"transaction_id": transaction_id, **({"company_id": effective_company_id} if effective_company_id else {})}
        )
        if not alert_doc:
            lp = txn.get("latest_prediction") or {}
            risk_score = lp.get("risk_score")
            settings_doc = ensure_default_settings(db)
            crit_min = int(settings_doc.get("risk", {}).get("critical_min", 90))
            high_min = int(settings_doc.get("risk", {}).get("high_min", 70))
            sev = (
                Severity.CRITICAL.value
                if (risk_score is not None and int(risk_score) >= crit_min)
                else (Severity.HIGH.value if (risk_score is not None and int(risk_score) >= high_min) else Severity.MEDIUM.value)
            )
            now = utc_now()
            new_alert_id = next_id(db, "ALT")
            alert_doc = {
                "company_id": effective_company_id,
                "alert_id": new_alert_id,
                "transaction_id": transaction_id,
                "prediction_id": ObjectId(lp["prediction_id"]) if lp.get("prediction_id") else None,
                "alert_source": AlertSource.MANUAL.value,
                "severity": sev,
                "risk_score": risk_score,
                "anomaly_score": lp.get("anomaly_score"),
                "model_name": lp.get("model_name") or "manual",
                "model_version": lp.get("model_version") or "1.0",
                "status": AlertStatus.OPEN.value,
                "assigned_to": assigned_analyst_id,
                "case_id": None,
                "created_at": now,
                "updated_at": now,
            }
            try:
                db["fraud_alerts"].insert_one(alert_doc)
            except DuplicateKeyError:
                alert_doc = db["fraud_alerts"].find_one({"transaction_id": transaction_id})
                assert alert_doc is not None

            cur_st = txn.get("transaction_status")
            if cur_st in (TransactionStatus.SUCCESS.value, TransactionStatus.PENDING.value):
                db["transactions"].update_one(
                    {"transaction_id": transaction_id},
                    {"$set": {"status_before_flag": cur_st, "transaction_status": TransactionStatus.FLAGGED.value, "updated_at": now}},
                )

    assert alert_doc is not None
    case_doc = ensure_case_for_alert(
        db,
        alert_doc=alert_doc,
        priority=priority,
        assigned_analyst_id=assigned_analyst_id,
        actor=actor,
    )
    out = serialize_doc(case_doc)
    assert out is not None
    return out


def list_cases(
    db: Database,
    *,
    company_id: str | None = None,
    view: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    assignee: str | None = None,
    search: str | None = None,
    current_user: dict[str, Any],
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    clauses: list[dict[str, Any]] = []
    if company_id:
        clauses.append({"company_id": company_id})
    if view == "all_open":
        clauses.append({"status": {"$in": [CaseStatus.OPEN.value, CaseStatus.UNDER_REVIEW.value]}})
    elif view == "under_review":
        clauses.append({"status": CaseStatus.UNDER_REVIEW.value})
    elif view == "critical":
        clauses.append({"priority": Priority.CRITICAL.value, "status": {"$in": [CaseStatus.OPEN.value, CaseStatus.UNDER_REVIEW.value]}})
    if status:
        clauses.append({"status": status})
    if priority:
        clauses.append({"priority": priority})
    if assignee:
        if assignee == "me":
            clauses.append({"assigned_analyst_id": current_user["id"]})
        elif assignee == "unassigned":
            clauses.append({"assigned_analyst_id": None})
        else:
            clauses.append({"assigned_analyst_id": assignee})
    if search and search.strip():
        safe = re.escape(search.strip())
        clauses.append(
            {
                "$or": [
                    {"case_id": {"$regex": safe, "$options": "i"}},
                    {"transaction_id": {"$regex": safe, "$options": "i"}},
                    {"alert_id": {"$regex": safe, "$options": "i"}},
                ]
            }
        )

    filt = clauses[0] if len(clauses) == 1 else ({"$and": clauses} if clauses else {})
    total = int(db["investigation_cases"].count_documents(filt))
    open_count = int(
        db["investigation_cases"].count_documents(
            {"status": {"$in": [CaseStatus.OPEN.value, CaseStatus.UNDER_REVIEW.value]}, **({"company_id": company_id} if company_id else {})}
        )
    )

    docs = list(
        db["investigation_cases"]
        .find(filt)
        .sort([("created_at", DESCENDING)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    txn_ids = [d["transaction_id"] for d in docs]
    txn_map = {
        t["transaction_id"]: t
        for t in db["transactions"].find(
            {"transaction_id": {"$in": txn_ids}},
            {"transaction_id": 1, "transaction_amount": 1, "merchant_name": 1, "customer_id": 1, "latest_prediction": 1},
        )
    } if txn_ids else {}
    user_map = {
        str(u["_id"]): u["full_name"]
        for u in db["users"].find({}, {"full_name": 1})
    }

    items = []
    for d in docs:
        s = serialize_doc(d)
        assert s is not None
        t = txn_map.get(d["transaction_id"]) or {}
        s["transaction_amount"] = t.get("transaction_amount")
        s["merchant_name"] = t.get("merchant_name")
        s["customer_id"] = t.get("customer_id")
        s["risk_score"] = (t.get("latest_prediction") or {}).get("risk_score")
        s["assigned_analyst_name"] = user_map.get(d.get("assigned_analyst_id") or "")
        s["display_status"] = "Assigned" if (d.get("status") == CaseStatus.OPEN.value and d.get("assigned_analyst_id")) else d.get("status")
        items.append(s)

    resp = paginated_response(items, page, page_size, total)
    resp["open_count"] = open_count
    return resp


def get_case_detail(db: Database, case_id: str, *, company_id: str | None = None) -> dict[str, Any]:
    match: dict[str, Any] = {"case_id": case_id}
    if company_id:
        match["company_id"] = company_id
    case = db["investigation_cases"].find_one(match)
    if not case:
        raise NotFoundError(f"Investigation case {case_id} not found.")
    txn = db["transactions"].find_one({"transaction_id": case["transaction_id"]})
    alert = db["fraud_alerts"].find_one({"alert_id": case["alert_id"]})
    preds = [
        serialize_doc(p)
        for p in db["fraud_predictions"]
        .find({"transaction_id": case["transaction_id"]})
        .sort("predicted_at", DESCENDING)
    ]
    sup_pred = next((p for p in preds if p and p.get("prediction_type") == PredictionType.SUPERVISED.value), None)
    anom_pred = next((p for p in preds if p and p.get("prediction_type") == PredictionType.ANOMALY.value), None)

    customer_summary = None
    device_summary = None
    if txn:
        cid = txn.get("customer_id")
        t_time = ensure_utc(txn["transaction_time"])
        t_30d = t_time - timedelta(days=30)
        prior_30 = list(
            db["transactions"].find(
                {"customer_id": cid, "transaction_time": {"$gte": t_30d, "$lt": t_time}},
                {"transaction_status": 1, "device_id": 1, "transaction_location": 1, "transaction_time": 1},
            )
        )
        prior_failed = sum(1 for p in prior_30 if p.get("transaction_status") == "FAILED")
        customer_summary = {
            "customer_id": cid,
            "txns_30d": len(prior_30) + 1,
            "prior_failed_30d": prior_failed,
            "account_age_days": txn.get("account_age_days"),
        }
        prior_devices = {p.get("device_id") for p in prior_30 if p.get("device_id")}
        is_new_dev = bool(txn.get("device_id") and txn.get("device_id") not in prior_devices)
        cur_state = (txn.get("transaction_location") or {}).get("state")
        geo_jump_text = None
        if prior_30 and cur_state:
            prior_sorted = sorted(prior_30, key=lambda x: ensure_utc(x["transaction_time"]))
            last_p = prior_sorted[-1]
            prev_st = (last_p.get("transaction_location") or {}).get("state")
            gap_min = (t_time - ensure_utc(last_p["transaction_time"])).total_seconds() / 60.0
            if prev_st and prev_st != cur_state and gap_min <= 120:
                geo_jump_text = f"Region changed from {prev_st} to {cur_state} within {int(gap_min)} min"
        device_summary = {
            "device_id": txn.get("device_id"),
            "device_type": txn.get("device_type"),
            "is_new_device": is_new_dev,
            "state": cur_state,
            "geo_jump_note": geo_jump_text,
        }

    from app.services.transaction_service import get_transaction_detail

    txn_detail = get_transaction_detail(db, case["transaction_id"]) if txn else None
    analysts = [
        {"id": str(u["_id"]), "full_name": u["full_name"], "role": u["role"]}
        for u in db["users"].find({"is_active": True, "role": "admin"}, {"full_name": 1, "role": 1})
    ]

    case_out = serialize_doc(case)
    assert case_out is not None
    case_out["display_status"] = (
        "Assigned" if (case.get("status") == CaseStatus.OPEN.value and case.get("assigned_analyst_id")) else case.get("status")
    )
    return {
        "case": case_out,
        "alert": serialize_doc(alert),
        "transaction": serialize_doc(txn),
        "customer_summary": customer_summary,
        "device_summary": device_summary,
        "model_explanation": {
            "supervised": sup_pred,
            "anomaly": anom_pred,
            "caution": "Model contributing factors indicate statistical associations, not causal proof.",
        },
        "timeline": txn_detail.get("timeline", []) if txn_detail else [],
        "analysts": analysts,
    }


def update_case(
    db: Database,
    *,
    company_id: str | None = None,
    case_id: str,
    payload: dict[str, Any],
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    case_match: dict[str, Any] = {"case_id": case_id}
    if company_id:
        case_match["company_id"] = company_id
    case = db["investigation_cases"].find_one(case_match)
    if not case:
        raise NotFoundError("Investigation case not found.")

    # Optimistic concurrency check (§6.3)
    expected = payload.get("expected_updated_at")
    if expected:
        actual_iso = to_iso_z(case.get("updated_at"))
        if str(expected) != str(actual_iso):
            raise ConflictError(
                "Case was updated by another user. Refreshing latest state.",
                code="STALE_CASE_UPDATE",
                details=[{"expected_updated_at": expected, "actual_updated_at": actual_iso}],
            )

    now = utc_now()
    updates: dict[str, Any] = {"updated_at": now}
    before_summary: dict[str, Any] = {
        "status": case.get("status"),
        "priority": case.get("priority"),
        "assigned_analyst_id": case.get("assigned_analyst_id"),
        "disposition": case.get("disposition"),
    }
    audit_actions: list[str] = []

    if "assigned_analyst_id" in payload:
        new_assignee = payload["assigned_analyst_id"] or None
        if new_assignee != case.get("assigned_analyst_id"):
            updates["assigned_analyst_id"] = new_assignee
            db["fraud_alerts"].update_one(
                {"alert_id": case["alert_id"]},
                {"$set": {"assigned_to": new_assignee, "updated_at": now}},
            )
            audit_actions.append("case.assigned")

    if "priority" in payload and payload["priority"] is not None:
        prio = str(payload["priority"])
        if prio not in {p.value for p in Priority}:
            raise ValidationAppError("Invalid priority.", [{"field": "priority", "message": "Unsupported priority"}])
        if prio != case.get("priority"):
            settings_doc = ensure_default_settings(db)
            sla_h = int(settings_doc.get("sla_hours", {}).get(prio, 24))
            updates["priority"] = prio
            updates["sla_due_at"] = ensure_utc(case["created_at"]) + timedelta(hours=sla_h)
            audit_actions.append("case.priority_changed")

    # Disposition handling
    disposition = payload.get("disposition")
    requested_status = payload.get("status")
    if disposition is not None:
        if not has_permission(actor, "cases:disposition"):
            raise ForbiddenError("Missing required permission: cases:disposition")
        if disposition not in {d.value for d in Disposition}:
            raise ValidationAppError("Invalid disposition.", [{"field": "disposition", "message": "Allowed: CONFIRMED_FRAUD, FALSE_POSITIVE"}])
        reason = str(payload.get("reason") or payload.get("note") or "").strip()
        if len(reason) < 10:
            raise ValidationAppError(
                "A disposition reason of at least 10 characters is required.",
                [{"field": "reason", "message": "Minimum 10 characters required"}],
            )
        if requested_status is None:
            requested_status = disposition

    if requested_status is not None and requested_status != case.get("status"):
        cur_status = case.get("status")
        allowed = ALLOWED_TRANSITIONS.get(cur_status, set())
        if requested_status not in allowed:
            raise ConflictError(
                f"Invalid case transition from {cur_status} to {requested_status}.",
                code="INVALID_STATE_TRANSITION",
                details=[{"current_status": cur_status, "allowed_transitions": sorted(allowed)}],
            )
        if requested_status == CaseStatus.UNDER_REVIEW.value:
            # First move to UNDER_REVIEW requires an assignee (auto-assign actor if none)
            effective_assignee = updates.get("assigned_analyst_id", case.get("assigned_analyst_id"))
            if not effective_assignee:
                updates["assigned_analyst_id"] = actor["id"]
                db["fraud_alerts"].update_one(
                    {"alert_id": case["alert_id"]},
                    {"$set": {"assigned_to": actor["id"], "updated_at": now}},
                )
            if cur_status == CaseStatus.CLOSED.value:
                reopen_note = str(payload.get("reason") or payload.get("note") or "").strip()
                if not reopen_note:
                    raise ValidationAppError(
                        "Reopening a closed case requires a note.",
                        [{"field": "note", "message": "Required when reopening"}],
                    )
        updates["status"] = requested_status
        if requested_status == CaseStatus.CLOSED.value:
            updates["closed_at"] = now
        audit_actions.append("case.status_changed")

    notes = list(case.get("notes", []))
    if disposition is not None:
        reason_text = str(payload.get("reason") or payload.get("note") or "").strip()
        updates["disposition"] = disposition
        updates["disposition_at"] = now
        updates["disposition_by"] = actor["id"]
        if len(notes) < 200:
            notes.append(
                {
                    "note_id": str(ObjectId()),
                    "author_id": actor["id"],
                    "author_name": actor["full_name"],
                    "type": "disposition",
                    "note": f"[{disposition}] {reason_text}",
                    "created_at": now,
                }
            )
            updates["notes"] = notes

        # Mirror disposition to alert + write label back to transaction (D-25, D-26)
        alert_status = disposition
        db["fraud_alerts"].update_one(
            {"alert_id": case["alert_id"]},
            {"$set": {"status": alert_status, "updated_at": now}},
        )

        txn = db["transactions"].find_one({"transaction_id": case["transaction_id"]})
        if txn:
            txn_set: dict[str, Any] = {
                "is_fraud": disposition == Disposition.CONFIRMED_FRAUD.value,
                "label_source": "analyst_confirmed",
                "updated_at": now,
            }
            if disposition == Disposition.FALSE_POSITIVE.value and txn.get("transaction_status") == TransactionStatus.FLAGGED.value:
                txn_set["transaction_status"] = txn.get("status_before_flag") or TransactionStatus.SUCCESS.value
            db["transactions"].update_one({"transaction_id": case["transaction_id"]}, {"$set": txn_set})

        settings_doc = ensure_default_settings(db)
        if settings_doc.get("cases", {}).get("auto_close_after_disposition") and updates.get("status") != CaseStatus.CLOSED.value:
            updates["status"] = CaseStatus.CLOSED.value
            updates["closed_at"] = now

        audit_actions.append("case.disposition_set")

    elif payload.get("note") and str(payload["note"]).strip():
        if len(notes) >= 200:
            raise ValidationAppError("Maximum 200 notes per case reached.", [{"field": "note", "message": "Max 200 notes"}])
        notes.append(
            {
                "note_id": str(ObjectId()),
                "author_id": actor["id"],
                "author_name": actor["full_name"],
                "type": "note",
                "note": str(payload["note"]).strip()[:2000],
                "created_at": now,
            }
        )
        updates["notes"] = notes
        audit_actions.append("case.note_added")

    db["investigation_cases"].update_one({"case_id": case_id}, {"$set": updates})
    if "status" in updates and disposition is None:
        db["fraud_alerts"].update_one(
            {"alert_id": case["alert_id"]},
            {"$set": {"status": updates["status"], "updated_at": now}},
        )

    updated = db["investigation_cases"].find_one({"case_id": case_id})
    for act in audit_actions or ["case.updated"]:
        log_audit(
            db,
            actor=actor,
            action=act,
            entity_type="investigation_case",
            entity_id=case_id,
            before_summary=before_summary,
            after_summary={k: v for k, v in updates.items() if k not in {"updated_at", "notes", "sla_due_at"}},
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )

    assignee_id = updates.get("assigned_analyst_id") or case.get("assigned_analyst_id")
    if assignee_id and ("case.assigned" in audit_actions or "case.disposition_set" in audit_actions):
        try:
            notify(
                db,
                category=NotificationCategory.INVESTIGATION.value,
                severity=Severity.INFO.value,
                title=f"Case {case_id} updated",
                message=f"Status: {updated.get('status')}{' · ' + updated.get('disposition') if updated.get('disposition') else ''}",
                entity_type="investigation_case",
                entity_id=case_id,
                deep_link=f"/investigations?case={case_id}",
                dedupe_key=f"case:{case_id}:{int(now.timestamp())}",
                user_ids=[assignee_id],
            )
        except Exception:
            pass

    out = serialize_doc(updated)
    assert out is not None
    return out


def add_case_note(
    db: Database,
    *,
    company_id: str | None = None,
    case_id: str,
    note_text: str,
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    cleaned = note_text.strip()
    if not cleaned or len(cleaned) > 2000:
        raise ValidationAppError("Note must be 1–2000 characters.", [{"field": "note", "message": "Length 1–2000 required"}])
    case_match: dict[str, Any] = {"case_id": case_id}
    if company_id:
        case_match["company_id"] = company_id
    case = db["investigation_cases"].find_one(case_match)
    if not case:
        raise NotFoundError("Investigation case not found.")
    notes = list(case.get("notes", []))
    if len(notes) >= 200:
        raise ValidationAppError("Maximum 200 notes per case reached.", [{"field": "note", "message": "Max 200 notes"}])

    now = utc_now()
    note_doc = {
        "note_id": str(ObjectId()),
        "author_id": actor["id"],
        "author_name": actor["full_name"],
        "type": "note",
        "note": cleaned,
        "created_at": now,
    }
    notes.append(note_doc)
    db["investigation_cases"].update_one(
        {"case_id": case_id},
        {"$set": {"notes": notes, "updated_at": now}},
    )
    log_audit(
        db,
        actor=actor,
        action="case.note_added",
        entity_type="investigation_case",
        entity_id=case_id,
        after_summary={"note_length": len(cleaned)},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    fresh = db["investigation_cases"].find_one({"case_id": case_id})
    out = serialize_doc(fresh)
    assert out is not None
    return out
