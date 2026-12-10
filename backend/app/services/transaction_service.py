from __future__ import annotations

import csv
import io
import re
from typing import Any

from pymongo.database import Database

from app.utils.errors import ConflictError, NotFoundError, ValidationAppError
from app.utils.pagination import paginated_response, parse_sort
from app.utils.serialization import serialize_doc

PAYMENT_METHOD_ALIASES = {
    "upi": "UPI",
    "credit card": "CREDIT_CARD",
    "cc": "CREDIT_CARD",
    "debit card": "DEBIT_CARD",
    "wallet": "WALLET",
    "net banking": "NET_BANKING",
    "netbanking": "NET_BANKING",
}
CARD_DATA_FIELDS = re.compile(
    r"^(card_?(number|no)|cardnumber|pan|cvv|cvc|pin|otp|credit_?card_?number)$",
    re.IGNORECASE,
)


def list_transactions(
    db: Database,
    *,
    page: int,
    page_size: int,
    sort: str | None,
    search: str | None,
    status: list[str] | None,
    payment_method: list[str] | None,
    merchant_id: str | None,
    customer_id: str | None,
) -> dict[str, Any]:
    filt: dict[str, Any] = {}
    if status:
        filt["transaction_status"] = {"$in": status}
    if payment_method:
        filt["payment_method"] = {"$in": payment_method}
    if merchant_id:
        filt["merchant_id"] = merchant_id
    if customer_id:
        filt["customer_id"] = customer_id
    if search:
        safe = re.escape(search.strip())
        filt["$or"] = [
            {"transaction_id": {"$regex": safe, "$options": "i"}},
            {"customer_id": {"$regex": safe, "$options": "i"}},
            {"merchant_name": {"$regex": safe, "$options": "i"}},
        ]

    sort_field, sort_direction = parse_sort(
        sort,
        {
            "time": "transaction_time",
            "amount": "transaction_amount",
            "risk": "latest_prediction.risk_score",
        },
        ("transaction_time", -1),
    )
    total = db["transactions"].count_documents(filt)
    docs = (
        db["transactions"]
        .find(filt)
        .sort(sort_field, sort_direction)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    items = [serialize_doc(doc) for doc in docs]
    return paginated_response(items, page, page_size, total)


def get_transaction(db: Database, transaction_id: str) -> dict[str, Any]:
    doc = db["transactions"].find_one({"transaction_id": transaction_id})
    if not doc:
        raise NotFoundError("Transaction not found.")
    return serialize_doc(doc) or {}


def export_transactions_csv(db: Database, *, filt: dict[str, Any]) -> str:
    fields = [
        "transaction_id",
        "customer_id",
        "merchant_id",
        "merchant_name",
        "merchant_category",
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
    writer.writerow(fields)
    for doc in db["transactions"].find(filt).sort("transaction_time", -1).limit(100000):
        row = []
        for field in fields:
            value = doc.get(field)
            if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
                value = "'" + value
            row.append(value if value is not None else "")
        writer.writerow(row)
    return output.getvalue()


def import_transactions_csv(db: Database, *, content: bytes, filename: str, uploaded_by: str) -> dict[str, Any]:
    if len(content) > 10 * 1024 * 1024:
        raise ValidationAppError("CSV exceeds the 10 MB upload limit.", [{"field": "file", "message": "Maximum 10 MB"}])
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationAppError("CSV must be UTF-8 encoded.", [{"field": "file", "message": "UTF-8 required"}]) from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationAppError("CSV has no header row.", [{"field": "file", "message": "Header required"}])
    for field in reader.fieldnames:
        if CARD_DATA_FIELDS.match(field.strip()):
            raise ValidationAppError(
                "Payment secret fields are not allowed.",
                [{"field": field, "message": "Card/PIN/CVV/OTP fields are prohibited"}],
            )

    accepted = 0
    rejected = 0
    duplicate = 0
    errors: list[dict[str, Any]] = []
    now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    batch_id = f"IMP-{re.sub(r'[^A-Za-z0-9]', '-', filename)[:40]}"

    for row_number, row in enumerate(reader, start=2):
        try:
            txn_id = (row.get("transaction_id") or "").strip()
            if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", txn_id):
                raise ValueError("transaction_id is invalid")
            amount = float(row.get("transaction_amount") or "")
            if amount < 0:
                raise ValueError("transaction_amount must be >= 0")
            status = (row.get("transaction_status") or "").strip().upper()
            if status not in {"SUCCESS", "FAILED", "PENDING", "FLAGGED"}:
                raise ValueError("unknown transaction_status")
            method_raw = (row.get("payment_method") or "").strip().lower()
            method = PAYMENT_METHOD_ALIASES.get(method_raw, method_raw.upper().replace(" ", "_"))
            if method not in {"UPI", "CREDIT_CARD", "DEBIT_CARD", "WALLET", "NET_BANKING"}:
                raise ValueError("unknown payment_method")
            timestamp = __import__("datetime").datetime.fromisoformat(
                (row.get("transaction_time") or "").replace("Z", "+00:00")
            )
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=__import__("datetime").timezone.utc)
            if db["transactions"].find_one({"transaction_id": txn_id}):
                duplicate += 1
                continue
            doc = {
                "transaction_id": txn_id,
                "customer_id": (row.get("customer_id") or "").strip(),
                "merchant_id": (row.get("merchant_id") or "").strip(),
                "merchant_name": (row.get("merchant_name") or "").strip(),
                "merchant_category": (row.get("merchant_category") or "").strip(),
                "device_id": (row.get("device_id") or "").strip(),
                "device_type": (row.get("device_type") or "").strip(),
                "transaction_amount": round(amount, 2),
                "currency": "INR",
                "transaction_time": timestamp.astimezone(__import__("datetime").timezone.utc),
                "payment_method": method,
                "provider_name": (row.get("provider_name") or "").strip() or None,
                "transaction_status": status,
                "failure_reason": (row.get("failure_reason") or "").strip() or None,
                "data_source": "imported",
                "import_batch_id": batch_id,
                "is_fraud": None,
                "label_source": None,
                "latest_prediction": None,
                "created_at": now,
                "updated_at": now,
            }
            db["transactions"].insert_one(doc)
            accepted += 1
        except Exception as exc:
            rejected += 1
            if len(errors) < 50:
                errors.append({"row": row_number, "message": str(exc)})

    db["import_batches"].insert_one(
        {
            "batch_id": batch_id,
            "filename": filename,
            "uploaded_by": uploaded_by,
            "status": "COMPLETED" if rejected == 0 else "COMPLETED",
            "rows_total": accepted + rejected + duplicate,
            "rows_accepted": accepted,
            "rows_rejected": rejected,
            "rows_duplicate": duplicate,
            "errors_sample": errors,
            "data_source": "imported",
            "started_at": now,
            "finished_at": now,
        }
    )
    return {
        "batch_id": batch_id,
        "rows_total": accepted + rejected + duplicate,
        "rows_accepted": accepted,
        "rows_rejected": rejected,
        "rows_duplicate": duplicate,
        "errors": errors,
    }
