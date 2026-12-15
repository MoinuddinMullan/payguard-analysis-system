"""Fraud scoring, append-only predictions, alert deduplication/escalation, and FLAGGED holds (§6.4.2)."""

from __future__ import annotations

import csv
import io
import re
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.ml.predict import map_risk_level, predict_transaction, score_with_bundles
from app.schemas.enums import (
    AlertSource,
    AlertStatus,
    CaseStatus,
    NotificationCategory,
    PredictionType,
    Priority,
    Role,
    Severity,
    TransactionStatus,
)
from app.services.audit_service import log_audit
from app.services.notification_service import notify
from app.services.settings_service import ensure_default_settings
from app.utils.csv_safe import sanitize_csv_cell
from app.utils.errors import NotFoundError
from app.utils.ids import next_id
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import parse_ist_date_bounds, to_iso_z, utc_now

_SEVERITY_RANK = {
    Severity.INFO.value: 0,
    Severity.MEDIUM.value: 1,
    Severity.HIGH.value: 2,
    Severity.CRITICAL.value: 3,
}


def _create_or_escalate_alert_and_case(
    db: Database,
    *,
    txn_doc: dict[str, Any],
    prediction_oid: Any,
    alert_source: str,
    severity: str,
    risk_score: int | None,
    anomaly_score: float | None,
    model_name: str,
    model_version: str,
    settings_doc: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    now = utc_now()
    txn_id = txn_doc["transaction_id"]
    company_id = txn_doc.get("company_id")
    alert_id = next_id(db, "ALT")
    alert_doc = {
        "company_id": company_id,
        "alert_id": alert_id,
        "transaction_id": txn_id,
        "prediction_id": prediction_oid,
        "alert_source": alert_source,
        "severity": severity,
        "risk_score": risk_score,
        "anomaly_score": anomaly_score,
        "model_name": model_name,
        "model_version": model_version,
        "status": AlertStatus.OPEN.value,
        "assigned_to": None,
        "case_id": None,
        "created_at": now,
        "updated_at": now,
    }
    created_new = False
    try:
        db["fraud_alerts"].insert_one(alert_doc)
        created_new = True
    except DuplicateKeyError:
        existing = db["fraud_alerts"].find_one({"transaction_id": txn_id})
        if existing:
            old_rank = _SEVERITY_RANK.get(existing.get("severity", "MEDIUM"), 1)
            new_rank = _SEVERITY_RANK.get(severity, 1)
            updates: dict[str, Any] = {"updated_at": now}
            if new_rank > old_rank:
                updates["severity"] = severity
            if risk_score is not None:
                updates["risk_score"] = risk_score
                updates["model_name"] = model_name
                updates["model_version"] = model_version
            if anomaly_score is not None:
                updates["anomaly_score"] = anomaly_score
            db["fraud_alerts"].update_one({"_id": existing["_id"]}, {"$set": updates})
            existing.update(updates)
            return existing, db["investigation_cases"].find_one({"alert_id": existing["alert_id"]})
        return None, None

    if not created_new:
        return alert_doc, None

    # Apply FLAGGED hold on SUCCESS or PENDING (never on FAILED; D-26)
    cur_status = txn_doc.get("transaction_status")
    if alert_source in (AlertSource.SUPERVISED.value, AlertSource.MANUAL.value) and cur_status in (
        TransactionStatus.SUCCESS.value,
        TransactionStatus.PENDING.value,
    ):
        db["transactions"].update_one(
            {"transaction_id": txn_id, "transaction_status": {"$in": [TransactionStatus.SUCCESS.value, TransactionStatus.PENDING.value]}},
            {
                "$set": {
                    "status_before_flag": cur_status,
                    "transaction_status": TransactionStatus.FLAGGED.value,
                    "updated_at": now,
                }
            },
        )

    log_audit(
        db,
        actor=None,
        action="alert.created",
        entity_type="fraud_alert",
        entity_id=alert_id,
        company_id=company_id,
        after_summary={
            "transaction_id": txn_id,
            "severity": severity,
            "risk_score": risk_score,
            "alert_source": alert_source,
        },
    )

    # Auto-create investigation case if severity >= auto_create_min_severity
    cases_cfg = settings_doc.get("cases", {})
    min_sev = cases_cfg.get("auto_create_min_severity", Severity.HIGH.value)
    created_case = None
    if _SEVERITY_RANK.get(severity, 0) >= _SEVERITY_RANK.get(min_sev, 2):
        from app.services.investigation_service import ensure_case_for_alert

        created_case = ensure_case_for_alert(db, alert_doc=alert_doc, actor=None)
        if created_case:
            alert_doc["case_id"] = created_case["case_id"]

    if severity in (Severity.HIGH.value, Severity.CRITICAL.value):
        try:
            notify(
                db,
                category=NotificationCategory.CRITICAL_FRAUD.value,
                severity=severity,
                title=f"{severity} fraud alert on {txn_id}",
                message=f"Risk score {risk_score} flagged by {model_name} v{model_version}. Requires analyst review.",
                entity_type="fraud_alert",
                entity_id=alert_id,
                deep_link=f"/investigations?case={created_case['case_id']}" if created_case else f"/fraud-detection?search={txn_id}",
                dedupe_key=f"alert:{alert_id}",
                roles=[Role.ADMIN.value],
                company_id=company_id,
            )
        except Exception:
            pass

    return alert_doc, created_case


def persist_prediction_outputs(
    db: Database,
    *,
    txn_doc: dict[str, Any],
    outputs: dict[str, Any],
    eval_split: str,
    create_alert: bool,
    settings_doc: dict[str, Any],
) -> dict[str, Any]:
    now = utc_now()
    txn_id = txn_doc["transaction_id"]
    company_id = txn_doc.get("company_id")
    risk_cfg = settings_doc.get("risk", {})
    high_min = int(risk_cfg.get("high_min", 70))
    critical_min = int(risk_cfg.get("critical_min", 90))
    anom_enabled = bool(risk_cfg.get("anomaly_alerts_enabled", True))
    anom_pct_thr = float(risk_cfg.get("anomaly_alert_percentile", 99.5))

    sup = outputs.get("supervised")
    anom = outputs.get("anomaly")
    sup_doc = None
    anom_doc = None
    primary_pred_oid = None

    if sup:
        sup_doc = {
            "company_id": company_id,
            "transaction_id": txn_id,
            "model_id": sup["model_id"],
            "model_name": sup["model_name"],
            "model_version": sup["model_version"],
            "prediction_type": PredictionType.SUPERVISED.value,
            "fraud_probability": sup["fraud_probability"],
            "risk_score": sup["risk_score"],
            "risk_level": sup["risk_level"],
            "anomaly_score": None,
            "anomaly_percentile": None,
            "calibrated": sup["calibrated"],
            "threshold_snapshot": {
                "medium_min": int(risk_cfg.get("medium_min", 40)),
                "high_min": high_min,
                "critical_min": critical_min,
            },
            "top_factors": sup.get("top_factors"),
            "feature_snapshot": sup.get("feature_snapshot") or {},
            "eval_split": eval_split,
            "inference_ms": sup["inference_ms"],
            "predicted_at": now,
        }
        res = db["fraud_predictions"].insert_one(sup_doc)
        sup_doc["_id"] = res.inserted_id
        primary_pred_oid = res.inserted_id

    if anom:
        anom_doc = {
            "company_id": company_id,
            "transaction_id": txn_id,
            "model_id": anom["model_id"],
            "model_name": anom["model_name"],
            "model_version": anom["model_version"],
            "prediction_type": PredictionType.ANOMALY.value,
            "fraud_probability": None,
            "risk_score": None,
            "risk_level": None,
            "anomaly_score": anom["anomaly_score"],
            "anomaly_percentile": anom["anomaly_percentile"],
            "calibrated": False,
            "threshold_snapshot": {
                "medium_min": int(risk_cfg.get("medium_min", 40)),
                "high_min": high_min,
                "critical_min": critical_min,
            },
            "top_factors": None,
            "feature_snapshot": anom.get("feature_snapshot") or {},
            "eval_split": eval_split,
            "inference_ms": anom["inference_ms"],
            "predicted_at": now,
        }
        res_a = db["fraud_predictions"].insert_one(anom_doc)
        anom_doc["_id"] = res_a.inserted_id
        if primary_pred_oid is None:
            primary_pred_oid = res_a.inserted_id

    # Update derived cache on transaction (D-32)
    latest_cache = {
        "prediction_id": str(primary_pred_oid) if primary_pred_oid else None,
        "model_id": (sup or anom)["model_id"],
        "model_name": (sup or anom)["model_name"],
        "model_version": (sup or anom)["model_version"],
        "risk_score": sup["risk_score"] if sup else None,
        "risk_level": sup["risk_level"] if sup else None,
        "anomaly_score": anom["anomaly_score"] if anom else None,
        "predicted_at": now,
    }
    db["transactions"].update_one(
        {"transaction_id": txn_id},
        {"$set": {"latest_prediction": latest_cache, "updated_at": now}},
    )

    alert_doc = None
    case_doc = None
    if create_alert:
        if sup and sup["risk_score"] >= high_min:
            sev = Severity.CRITICAL.value if sup["risk_score"] >= critical_min else Severity.HIGH.value
            alert_doc, case_doc = _create_or_escalate_alert_and_case(
                db,
                txn_doc=txn_doc,
                prediction_oid=sup_doc["_id"],
                alert_source=AlertSource.SUPERVISED.value,
                severity=sev,
                risk_score=sup["risk_score"],
                anomaly_score=anom["anomaly_score"] if anom else None,
                model_name=sup["model_name"],
                model_version=sup["model_version"],
                settings_doc=settings_doc,
            )
        elif anom_enabled and anom and anom["anomaly_percentile"] >= anom_pct_thr:
            alert_doc, case_doc = _create_or_escalate_alert_and_case(
                db,
                txn_doc=txn_doc,
                prediction_oid=anom_doc["_id"],
                alert_source=AlertSource.ANOMALY.value,
                severity=Severity.MEDIUM.value,
                risk_score=sup["risk_score"] if sup else None,
                anomaly_score=anom["anomaly_score"],
                model_name=anom["model_name"],
                model_version=anom["model_version"],
                settings_doc=settings_doc,
            )

    return {
        "transaction_id": txn_id,
        "supervised_prediction": serialize_doc(sup_doc),
        "anomaly_prediction": serialize_doc(anom_doc),
        "latest_prediction": serialize_doc(latest_cache),
        "alert": serialize_doc(alert_doc),
        "case": serialize_doc(case_doc),
    }


def score_transaction_by_id(
    db: Database,
    transaction_id: str,
    *,
    company_id: str | None = None,
    model_id: str | None = "active",
    force: bool = False,
    create_alert: bool = True,
    eval_split: str = "live",
    actor: dict[str, Any] | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    txn_match: dict[str, Any] = {"transaction_id": transaction_id}
    if company_id:
        txn_match["company_id"] = company_id
    txn_doc = db["transactions"].find_one(txn_match)
    if not txn_doc:
        raise NotFoundError(f"Transaction {transaction_id} not found.")

    settings_doc = ensure_default_settings(db)
    target_sup_id = (
        settings_doc.get("models", {}).get("active_supervised_model_id")
        if (not model_id or model_id == "active")
        else model_id
    )

    if not force and target_sup_id:
        existing_sup = db["fraud_predictions"].find_one(
            {"transaction_id": transaction_id, "model_id": target_sup_id},
        )
        if existing_sup:
            existing_anom = db["fraud_predictions"].find_one(
                {"transaction_id": transaction_id, "prediction_type": PredictionType.ANOMALY.value}
            )
            existing_alert = db["fraud_alerts"].find_one({"transaction_id": transaction_id})
            existing_case = db["investigation_cases"].find_one({"transaction_id": transaction_id})
            return {
                "transaction_id": transaction_id,
                "cached": True,
                "supervised_prediction": serialize_doc(existing_sup),
                "anomaly_prediction": serialize_doc(existing_anom),
                "latest_prediction": serialize_doc(txn_doc.get("latest_prediction")),
                "alert": serialize_doc(existing_alert),
                "case": serialize_doc(existing_case),
            }

    outputs = predict_transaction(db, txn_doc, model_id=model_id)
    result = persist_prediction_outputs(
        db,
        txn_doc=txn_doc,
        outputs=outputs,
        eval_split=eval_split,
        create_alert=create_alert,
        settings_doc=settings_doc,
    )
    if actor:
        log_audit(
            db,
            actor=actor,
            action="fraud.predicted",
            entity_type="transaction",
            entity_id=transaction_id,
            after_summary={
                "model_id": (result.get("latest_prediction") or {}).get("model_id"),
                "risk_score": (result.get("latest_prediction") or {}).get("risk_score"),
            },
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )
    return result


def _build_alert_filter(
    *,
    severity: list[str] | None = None,
    model: str | None = None,
    status: list[str] | None = None,
    alert_source: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    clauses: list[dict[str, Any]] = []
    if severity:
        clauses.append({"severity": {"$in": severity}})
    if status:
        clauses.append({"status": {"$in": status}})
    if model and model.strip():
        clauses.append({"model_name": model.strip()})
    if alert_source and alert_source.strip():
        clauses.append({"alert_source": alert_source.strip()})
    if date_from or date_to:
        start_utc, end_utc, _, _ = parse_ist_date_bounds(date_from, date_to, range_key="custom")
        clauses.append({"created_at": {"$gte": start_utc, "$lte": end_utc}})
    if search and search.strip():
        safe = re.escape(search.strip())
        clauses.append(
            {
                "$or": [
                    {"alert_id": {"$regex": safe, "$options": "i"}},
                    {"transaction_id": {"$regex": safe, "$options": "i"}},
                ]
            }
        )
    if not clauses:
        return {}
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def list_alerts(
    db: Database,
    *,
    company_id: str | None = None,
    severity: list[str] | None = None,
    model: str | None = None,
    status: list[str] | None = None,
    alert_source: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    filt = _build_alert_filter(
        severity=severity,
        model=model,
        status=status,
        alert_source=alert_source,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    if company_id:
        filt = {"company_id": company_id, **filt} if not filt else {"$and": [{"company_id": company_id}, filt]}
    total = int(db["fraud_alerts"].count_documents(filt))
    docs = list(
        db["fraud_alerts"]
        .find(filt)
        .sort("created_at", DESCENDING)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    txn_ids = [d["transaction_id"] for d in docs if d.get("transaction_id")]
    txn_map: dict[str, dict[str, Any]] = {}
    if txn_ids:
        for t in db["transactions"].find(
            {"transaction_id": {"$in": txn_ids}},
            {
                "transaction_id": 1,
                "customer_id": 1,
                "merchant_name": 1,
                "transaction_amount": 1,
                "payment_method": 1,
                "transaction_status": 1,
                "transaction_time": 1,
            },
        ):
            txn_map[t["transaction_id"]] = t

    items = []
    for d in docs:
        s = serialize_doc(d)
        assert s is not None
        t = txn_map.get(d["transaction_id"]) or {}
        s["customer_id"] = t.get("customer_id")
        s["merchant_name"] = t.get("merchant_name")
        s["transaction_amount"] = t.get("transaction_amount")
        s["payment_method"] = t.get("payment_method")
        s["transaction_status"] = t.get("transaction_status")
        s["transaction_time"] = to_iso_z(t.get("transaction_time"))
        items.append(s)

    return paginated_response(items, page, page_size, total)


def get_alert_detail(db: Database, alert_id: str, *, company_id: str | None = None) -> dict[str, Any]:
    match: dict[str, Any] = {"alert_id": alert_id}
    if company_id:
        match["company_id"] = company_id
    alert = db["fraud_alerts"].find_one(match)
    if not alert:
        raise NotFoundError(f"Alert {alert_id} not found.")
    txn = db["transactions"].find_one({"transaction_id": alert["transaction_id"]})
    preds = [
        serialize_doc(p)
        for p in db["fraud_predictions"]
        .find({"transaction_id": alert["transaction_id"]})
        .sort("predicted_at", DESCENDING)
    ]
    case = db["investigation_cases"].find_one({"alert_id": alert_id})
    sup_pred = next((p for p in preds if p and p.get("prediction_type") == PredictionType.SUPERVISED.value), None)
    return {
        "alert": serialize_doc(alert),
        "transaction": serialize_doc(txn),
        "predictions": [p for p in preds if p],
        "top_factors": (sup_pred or {}).get("top_factors"),
        "case": serialize_doc(case),
    }


def export_alerts_csv(db: Database, **filter_kwargs: Any) -> str:
    company_id = filter_kwargs.pop("company_id", None)
    filt = _build_alert_filter(**filter_kwargs)
    if company_id:
        filt = {"company_id": company_id, **filt} if not filt else {"$and": [{"company_id": company_id}, filt]}
    docs = list(db["fraud_alerts"].find(filt).sort("created_at", DESCENDING).limit(50000))
    txn_ids = [d["transaction_id"] for d in docs]
    txn_map = {
        t["transaction_id"]: t
        for t in db["transactions"].find({"transaction_id": {"$in": txn_ids}}, {"transaction_id": 1, "customer_id": 1, "transaction_amount": 1, "merchant_name": 1})
    } if txn_ids else {}
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["alert_id", "transaction_id", "customer_id", "merchant_name", "amount_inr", "alert_source", "severity", "risk_score", "anomaly_score", "model_name", "model_version", "status", "case_id", "created_at"])
    for d in docs:
        t = txn_map.get(d["transaction_id"]) or {}
        writer.writerow([
            sanitize_csv_cell(d.get("alert_id")),
            sanitize_csv_cell(d.get("transaction_id")),
            sanitize_csv_cell(t.get("customer_id")),
            sanitize_csv_cell(t.get("merchant_name")),
            sanitize_csv_cell(t.get("transaction_amount")),
            sanitize_csv_cell(d.get("alert_source")),
            sanitize_csv_cell(d.get("severity")),
            sanitize_csv_cell(d.get("risk_score")),
            sanitize_csv_cell(d.get("anomaly_score")),
            sanitize_csv_cell(d.get("model_name")),
            sanitize_csv_cell(d.get("model_version")),
            sanitize_csv_cell(d.get("status")),
            sanitize_csv_cell(d.get("case_id")),
            sanitize_csv_cell(to_iso_z(d.get("created_at"))),
        ])
    return output.getvalue()


__all__ = [
    "export_alerts_csv",
    "get_alert_detail",
    "list_alerts",
    "map_risk_level",
    "persist_prediction_outputs",
    "score_transaction_by_id",
    "score_with_bundles",
]
