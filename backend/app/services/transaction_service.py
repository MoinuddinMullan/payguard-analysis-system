"""Transaction explorer, detail timeline, CSV export, and API-key ingestion service (§6.3, §6.4.5)."""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timezone
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database

from app.schemas.enums import DataSource, MerchantCategory, PaymentMethod, TransactionStatus
from app.services.audit_service import log_audit
from app.services.import_service import (
    CARD_DATA_FIELDS,
    PAYMENT_METHOD_ALIASES,
    process_staged_csv,
    stage_csv_upload,
)
from app.services.settings_service import ensure_default_settings
from app.utils.csv_safe import sanitize_csv_cell
from app.utils.errors import ConflictError, NotFoundError, ValidationAppError
from app.utils.filters import CommonFilters, build_transaction_match
from app.utils.pagination import paginated_response, parse_sort
from app.utils.serialization import serialize_doc
from app.utils.timeutils import to_iso_z, utc_now

UTC = timezone.utc

SORT_WHITELIST = {
    "transaction_time": "transaction_time",
    "transaction_amount": "transaction_amount",
    "risk_score": "latest_prediction.risk_score",
    # Backward-compatible aliases
    "time": "transaction_time",
    "amount": "transaction_amount",
    "risk": "latest_prediction.risk_score",
}


def build_explorer_query(
    db: Database,
    *,
    filters: CommonFilters | None = None,
    search: str | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
    customer_id: str | None = None,
    include_status: bool = True,
) -> dict[str, Any]:
    settings_doc = ensure_default_settings(db)
    clauses: list[dict[str, Any]] = []
    if filters is not None:
        eff_filters = filters
        if not include_status and filters.status is not None:
            # Copy without status filter for status-strip counts
            from dataclasses import replace

            eff_filters = replace(filters, status=None)
        base = build_transaction_match(eff_filters, settings_doc, include_time=True)
        if base:
            clauses.append(base)
    if customer_id and customer_id.strip():
        clauses.append({"customer_id": customer_id.strip()})
    if min_amount is not None or max_amount is not None:
        amt_cond: dict[str, Any] = {}
        if min_amount is not None:
            amt_cond["$gte"] = float(min_amount)
        if max_amount is not None:
            amt_cond["$lte"] = float(max_amount)
        clauses.append({"transaction_amount": amt_cond})
    if search and search.strip():
        safe = re.escape(search.strip())
        clauses.append(
            {
                "$or": [
                    {"transaction_id": {"$regex": safe, "$options": "i"}},
                    {"customer_id": {"$regex": safe, "$options": "i"}},
                    {"merchant_name": {"$regex": safe, "$options": "i"}},
                ]
            }
        )
    if not clauses:
        return {}
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def list_transactions(
    db: Database,
    *,
    page: int,
    page_size: int,
    sort: str | None,
    filters: CommonFilters | None = None,
    search: str | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
    customer_id: str | None = None,
) -> dict[str, Any]:
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise ValidationAppError(
            "min_amount cannot exceed max_amount.",
            [{"field": "min_amount", "message": "Must be <= max_amount"}],
        )

    filt = build_explorer_query(
        db,
        filters=filters,
        search=search,
        min_amount=min_amount,
        max_amount=max_amount,
        customer_id=customer_id,
        include_status=True,
    )
    sort_field, sort_direction = parse_sort(sort, SORT_WHITELIST, ("transaction_time", -1))
    total = db["transactions"].count_documents(filt)
    docs = (
        db["transactions"]
        .find(filt)
        .sort(sort_field, sort_direction)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    items = [serialize_doc(doc) for doc in docs]

    # Status strip counts (ignores selected status filter so user can toggle status chips)
    base_no_status = build_explorer_query(
        db,
        filters=filters,
        search=search,
        min_amount=min_amount,
        max_amount=max_amount,
        customer_id=customer_id,
        include_status=False,
    )
    status_counts = {
        "total": db["transactions"].count_documents(base_no_status),
        "SUCCESS": db["transactions"].count_documents({**base_no_status, "transaction_status": "SUCCESS"} if "$and" not in base_no_status and "$or" not in base_no_status else {"$and": [base_no_status, {"transaction_status": "SUCCESS"}]}),
        "FAILED": db["transactions"].count_documents({**base_no_status, "transaction_status": "FAILED"} if "$and" not in base_no_status and "$or" not in base_no_status else {"$and": [base_no_status, {"transaction_status": "FAILED"}]}),
        "PENDING": db["transactions"].count_documents({**base_no_status, "transaction_status": "PENDING"} if "$and" not in base_no_status and "$or" not in base_no_status else {"$and": [base_no_status, {"transaction_status": "PENDING"}]}),
        "FLAGGED": db["transactions"].count_documents({**base_no_status, "transaction_status": "FLAGGED"} if "$and" not in base_no_status and "$or" not in base_no_status else {"$and": [base_no_status, {"transaction_status": "FLAGGED"}]}),
    }

    resp = paginated_response(items, page, page_size, total)
    resp["status_counts"] = status_counts
    resp["scope"] = filters.to_scope_dict() if filters else {}
    return resp


def get_transaction_detail(db: Database, transaction_id: str, *, company_id: str | None = None) -> dict[str, Any]:
    """Return full transaction + stored-timestamp timeline + predictions + alert + case (§6.4.5)."""
    match: dict[str, Any] = {"transaction_id": transaction_id}
    if company_id:
        match["company_id"] = company_id
    doc = db["transactions"].find_one(match)
    if not doc:
        raise NotFoundError("Transaction not found.")

    txn = serialize_doc(doc)
    assert txn is not None

    predictions = [
        serialize_doc(p)
        for p in db["fraud_predictions"]
        .find({"transaction_id": transaction_id})
        .sort("predicted_at", DESCENDING)
    ]
    alert_doc = db["fraud_alerts"].find_one({"transaction_id": transaction_id})
    alert = serialize_doc(alert_doc)
    case_doc = db["investigation_cases"].find_one({"transaction_id": transaction_id})
    case = serialize_doc(case_doc)

    # Build timeline strictly from stored timestamps (§6.4.5 — never fabricate gateway steps)
    timeline: list[dict[str, Any]] = []
    if doc.get("transaction_time"):
        timeline.append(
            {
                "event": "Transaction Initiated",
                "timestamp": to_iso_z(doc["transaction_time"]),
                "detail": f"{doc.get('payment_method')} via {doc.get('provider_name') or 'Unspecified provider'} · ₹{float(doc.get('transaction_amount') or 0):,.2f}",
                "kind": "transaction",
            }
        )
    outcome_status = doc.get("status_before_flag") or doc.get("transaction_status")
    if outcome_status and doc.get("transaction_time"):
        reason_text = f" ({doc['failure_reason']})" if doc.get("failure_reason") else ""
        timeline.append(
            {
                "event": f"Payment Status: {outcome_status}{reason_text}",
                "timestamp": to_iso_z(doc.get("created_at") or doc["transaction_time"]),
                "detail": f"Recorded source: {doc.get('data_source')}",
                "kind": "status",
            }
        )

    for pred in reversed(predictions):
        if pred and pred.get("predicted_at"):
            if pred.get("prediction_type") == "unsupervised_anomaly":
                detail = f"{pred.get('model_name')} v{pred.get('model_version')} · Anomaly score {pred.get('anomaly_score')}"
            else:
                detail = f"{pred.get('model_name')} v{pred.get('model_version')} · Risk score {pred.get('risk_score')} ({pred.get('risk_level')})"
            timeline.append(
                {
                    "event": "ML Risk Evaluation",
                    "timestamp": pred["predicted_at"],
                    "detail": detail,
                    "kind": "prediction",
                }
            )

    if alert and alert.get("created_at"):
        timeline.append(
            {
                "event": f"Fraud Alert {alert.get('alert_id')} Created",
                "timestamp": alert["created_at"],
                "detail": f"Severity {alert.get('severity')} · Source {alert.get('alert_source')}",
                "kind": "alert",
            }
        )

    if case and case.get("created_at"):
        timeline.append(
            {
                "event": f"Investigation Case {case.get('case_id')} Opened",
                "timestamp": case["created_at"],
                "detail": f"Priority {case.get('priority')} · Status {case.get('status')}",
                "kind": "case",
            }
        )
        if case.get("disposition_at"):
            timeline.append(
                {
                    "event": f"Disposition Recorded: {case.get('disposition')}",
                    "timestamp": case["disposition_at"],
                    "detail": "Analyst human decision",
                    "kind": "disposition",
                }
            )

    timeline.sort(key=lambda item: item.get("timestamp") or "")
    return {
        **txn,
        "transaction": txn,
        "timeline": timeline,
        "predictions": [p for p in predictions if p is not None],
        "alert": alert,
        "case": case,
    }


def export_transactions_csv(db: Database, *, filt: dict[str, Any]) -> str:
    fields = [
        "transaction_id",
        "customer_id",
        "merchant_id",
        "merchant_name",
        "merchant_category",
        "device_id",
        "device_type",
        "transaction_amount",
        "currency",
        "transaction_time",
        "payment_method",
        "provider_name",
        "transaction_status",
        "failure_reason",
        "data_source",
    ]
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(fields + ["risk_score", "risk_level"])
    for doc in db["transactions"].find(filt).sort("transaction_time", -1).limit(100000):
        row = []
        for field in fields:
            val = doc.get(field)
            if isinstance(val, datetime):
                val = to_iso_z(val)
            row.append(sanitize_csv_cell(val))
        lp = doc.get("latest_prediction") or {}
        row.append(sanitize_csv_cell(lp.get("risk_score")))
        row.append(sanitize_csv_cell(lp.get("risk_level")))
        writer.writerow(row)
    return output.getvalue()


def ingest_single_transaction(
    db: Database,
    *,
    payload: dict[str, Any],
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    company_id = actor.get("company_id")
    for key in payload:
        if CARD_DATA_FIELDS.match(str(key).strip()):
            raise ValidationAppError(
                "Payment secret fields are not allowed.",
                [{"field": str(key), "message": "Card/PIN/CVV/OTP fields are prohibited"}],
            )

    txn_id = str(payload["transaction_id"]).strip()
    txn_match: dict[str, Any] = {"transaction_id": txn_id}
    if company_id:
        txn_match["company_id"] = company_id
    if db["transactions"].find_one(txn_match, {"_id": 1}):
        raise ConflictError(f"Transaction {txn_id} already exists.")

    method_raw = str(payload["payment_method"]).strip().lower()
    method = PAYMENT_METHOD_ALIASES.get(method_raw, method_raw.upper().replace(" ", "_"))
    if method not in {m.value for m in PaymentMethod}:
        raise ValidationAppError(
            "Unsupported payment_method.",
            [{"field": "payment_method", "message": "Invalid payment method"}],
        )

    status = str(payload["transaction_status"]).strip().upper()
    if status not in {s.value for s in TransactionStatus}:
        raise ValidationAppError(
            "Unsupported transaction_status.",
            [{"field": "transaction_status", "message": "Invalid transaction status"}],
        )

    try:
        t_raw = str(payload["transaction_time"]).strip()
        if t_raw.endswith("Z"):
            t_raw = t_raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(t_raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        dt_utc = dt.astimezone(UTC)
    except Exception as exc:
        raise ValidationAppError(
            "Invalid transaction_time.",
            [{"field": "transaction_time", "message": "ISO-8601 timestamp required"}],
        ) from exc

    now = utc_now()
    merch_cat = payload.get("merchant_category")
    if merch_cat and merch_cat not in {c.value for c in MerchantCategory}:
        merch_cat = None

    failure_reason = None
    if status == TransactionStatus.FAILED.value and payload.get("failure_reason"):
        failure_reason = re.sub(r"\s+", "_", str(payload["failure_reason"]).strip().upper())[:64]

    doc = {
        "company_id": company_id,
        "transaction_id": txn_id,
        "external_id": payload.get("external_id") or txn_id,
        "customer_id": str(payload["customer_id"]).strip(),
        "merchant_id": payload.get("merchant_id"),
        "merchant_name": payload.get("merchant_name") or payload.get("merchant_id") or "Ingested Merchant",
        "merchant_category": merch_cat,
        "device_id": payload.get("device_id") or "DEV-ING0-IN",
        "device_type": payload.get("device_type") or "ANDROID",
        "transaction_amount": round(float(payload["transaction_amount"]), 2),
        "currency": "INR",
        "transaction_time": dt_utc,
        "payment_method": method,
        "provider_name": payload.get("provider_name"),
        "transaction_status": status,
        "failure_reason": failure_reason,
        "latency_ms": payload.get("latency_ms"),
        "transaction_location": {
            "state": payload.get("state") or "Maharashtra",
            "city": payload.get("city"),
        },
        "account_age_days": payload.get("account_age_days"),
        "previous_transaction_count": payload.get("previous_transaction_count"),
        "is_fraud": payload.get("is_fraud"),
        "label_source": "imported_dataset" if payload.get("is_fraud") is not None else None,
        "latest_prediction": None,
        "data_source": DataSource.INGEST_API.value,
        "created_at": now,
        "updated_at": now,
    }
    db["transactions"].insert_one(doc)

    if doc["merchant_id"] and doc["merchant_name"]:
        db["merchants"].update_one(
            {"merchant_id": doc["merchant_id"], **({"company_id": company_id} if company_id else {})},
            {
                "$setOnInsert": {
                    "merchant_id": doc["merchant_id"],
                    "merchant_name": doc["merchant_name"],
                    "category": merch_cat or MerchantCategory.E_COMMERCE.value,
                    "is_active": True,
                    "onboarded_at": now,
                    "data_source": DataSource.IMPORTED.value,
                    "created_at": now,
                }
            },
            upsert=True,
        )

    # Score through active model if one is deployed
    try:
        from app.services.fraud_service import score_transaction_by_id

        score_transaction_by_id(db, txn_id, create_alert=True, company_id=company_id)
    except Exception:
        pass

    log_audit(
        db,
        actor=actor,
        action="transactions.ingest",
        entity_type="transaction",
        entity_id=txn_id,
        after_summary={"transaction_amount": doc["transaction_amount"], "payment_method": method},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    return get_transaction_detail(db, txn_id, company_id=company_id)


def import_transactions_csv_sync(
    db: Database,
    *,
    company_id: str | None = None,
    content: bytes,
    filename: str,
    uploaded_by: str,
) -> dict[str, Any]:
    """Synchronous CSV import helper (preserves compatibility with existing /import test)."""
    import tempfile
    from pathlib import Path
    from app.utils.ids import next_id

    if len(content) > 25 * 1024 * 1024:
        raise ValidationAppError("CSV exceeds upload limit.", [{"field": "file", "message": "Max 25 MB"}])
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tf:
        tf.write(content)
        tmp_path = Path(tf.name)
    batch_id = next_id(db, "IMP")
    res = process_staged_csv(
        db,
        company_id=company_id,
        batch_id=batch_id,
        staged_path=tmp_path,
        safe_filename=filename,
        uploaded_by=uploaded_by,
        data_source=DataSource.IMPORTED.value,
        score_after_import=False,
    )
    return {
        "batch_id": res["batch_id"],
        "rows_total": res["rows_total"],
        "rows_accepted": res["rows_accepted"],
        "rows_rejected": res["rows_rejected"],
        "rows_duplicate": res["rows_duplicate"],
        "errors": res["errors_sample"],
        "errors_file": res.get("errors_file"),
    }


__all__ = [
    "export_transactions_csv",
    "get_transaction_detail",
    "import_transactions_csv_sync",
    "ingest_single_transaction",
    "list_transactions",
    "stage_csv_upload",
]
