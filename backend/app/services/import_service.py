"""CSV transaction upload, validation, error-CSV reporting, and batch import service (§6.4.1)."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from pymongo.database import Database

from app.config import get_settings
from app.jobs.runner import submit_io_job
from app.schemas.enums import (
    DataSource,
    DeviceType,
    MerchantCategory,
    NotificationCategory,
    PaymentMethod,
    Role,
    Severity,
    TransactionStatus,
)
from app.services.audit_service import log_audit
from app.utils.csv_safe import sanitize_csv_cell
from app.utils.errors import NotFoundError, PayloadTooLargeError, ValidationAppError
from app.utils.ids import next_id
from app.utils.pagination import paginated_response
from app.utils.serialization import serialize_doc
from app.utils.timeutils import utc_now

UTC = timezone.utc
IST = ZoneInfo("Asia/Kolkata")

CARD_DATA_FIELDS = re.compile(
    r"^(card_?(number|no|num)|cardnumber|pan|cvv|cvc|pin|otp|credit_?card_?number|debit_?card_?number|password|secret)$",
    re.IGNORECASE,
)

HEADER_ALIASES = {
    "txn_id": "transaction_id",
    "transactionid": "transaction_id",
    "cust_id": "customer_id",
    "customerid": "customer_id",
    "merch_id": "merchant_id",
    "merchantid": "merchant_id",
    "merchant": "merchant_name",
    "merchantname": "merchant_name",
    "category": "merchant_category",
    "amount": "transaction_amount",
    "txn_amount": "transaction_amount",
    "time": "transaction_time",
    "timestamp": "transaction_time",
    "created_time": "transaction_time",
    "method": "payment_method",
    "paymentmethod": "payment_method",
    "provider": "provider_name",
    "status": "transaction_status",
    "reason": "failure_reason",
    "fail_reason": "failure_reason",
    "fraud": "is_fraud",
    "payment_date": "transaction_time",
    "paid_at": "transaction_time",
    "date": "transaction_time",
    "value": "transaction_amount",
    "amount_inr": "transaction_amount",
    "order_id": "transaction_id",
    "payment_id": "transaction_id",
}

PAYMENT_METHOD_ALIASES = {
    "upi": PaymentMethod.UPI.value,
    "credit_card": PaymentMethod.CREDIT_CARD.value,
    "credit card": PaymentMethod.CREDIT_CARD.value,
    "cc": PaymentMethod.CREDIT_CARD.value,
    "debit_card": PaymentMethod.DEBIT_CARD.value,
    "debit card": PaymentMethod.DEBIT_CARD.value,
    "dc": PaymentMethod.DEBIT_CARD.value,
    "wallet": PaymentMethod.WALLET.value,
    "net_banking": PaymentMethod.NET_BANKING.value,
    "net banking": PaymentMethod.NET_BANKING.value,
    "netbanking": PaymentMethod.NET_BANKING.value,
}

REQUIRED_COLUMNS = {
    "transaction_amount",
    "transaction_time",
    "transaction_status",
}

STATUS_ALIASES = {
    "SUCCESS": "SUCCESS",
    "PAID": "SUCCESS",
    "COMPLETED": "SUCCESS",
    "WENT_THROUGH": "SUCCESS",
    "FAILED": "FAILED",
    "DECLINED": "FAILED",
    "PENDING": "PENDING",
    "IN_PROGRESS": "PENDING",
    "AUTHORIZED": "PENDING",
}

VALID_STATUSES = {s.value for s in TransactionStatus}
VALID_CATEGORIES = {c.value for c in MerchantCategory}
VALID_DEVICE_TYPES = {d.value for d in DeviceType}
ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")


def _normalize_header(col: str) -> str:
    norm = re.sub(r"\s+", "_", col.strip().lower())
    return HEADER_ALIASES.get(norm, norm)


def _sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)[:100]
    return cleaned or "upload.csv"


def _parse_bool(val: Any) -> bool | None:
    if val is None:
        return None
    s = str(val).strip().lower()
    if s == "":
        return None
    if s in ("true", "1", "yes", "y"):
        return True
    if s in ("false", "0", "no", "n"):
        return False
    raise ValueError("is_fraud must be true/false or 1/0")


def _parse_timestamp_to_utc(raw: str) -> tuple[datetime, bool]:
    text = raw.strip()
    if not text:
        raise ValueError("transaction_time is required")
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    naive_assumed_ist = False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
        naive_assumed_ist = True
    dt_utc = dt.astimezone(UTC)
    if dt_utc > utc_now() + __import__("datetime").timedelta(days=1):
        raise ValueError("transaction_time cannot be more than 1 day in the future")
    return dt_utc, naive_assumed_ist


def validate_csv_headers(fieldnames: list[str] | None) -> list[str]:
    if not fieldnames:
        raise ValidationAppError("CSV has no header row.", [{"field": "file", "message": "Header row required"}])
    normalized: list[str] = []
    for raw_col in fieldnames:
        stripped = raw_col.strip()
        if CARD_DATA_FIELDS.match(stripped) or CARD_DATA_FIELDS.match(re.sub(r"\s+", "_", stripped)):
            raise ValidationAppError(
                "Payment secret fields are not allowed.",
                [{"field": stripped, "message": "Card/PIN/CVV/OTP fields are prohibited"}],
            )
        normalized.append(_normalize_header(raw_col))

    missing = sorted(REQUIRED_COLUMNS - set(normalized))
    if missing:
        raise ValidationAppError(
            f"Missing required CSV columns: {', '.join(missing)}",
            [{"field": col, "message": "Required column missing"} for col in missing],
        )
    return normalized


async def stage_csv_upload(file: UploadFile) -> tuple[Path, str, list[str], int]:
    """Stream multipart CSV to disk while enforcing MAX_UPLOAD_MB and header checks."""
    settings = get_settings()
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise ValidationAppError("Only .csv uploads are accepted.", [{"field": "file", "message": "CSV file required"}])

    safe_name = _sanitize_filename(file.filename)
    stage_dir = settings.upload_dir_path / "staged"
    stage_dir.mkdir(parents=True, exist_ok=True)
    staged_path = stage_dir / f"{uuid.uuid4().hex}.csv"

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    total_bytes = 0
    try:
        with staged_path.open("wb") as out_f:
            while True:
                chunk = await file.read(1024 * 256)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise PayloadTooLargeError(f"CSV exceeds maximum {settings.MAX_UPLOAD_MB} MB upload limit.")
                out_f.write(chunk)

        if total_bytes == 0:
            raise ValidationAppError("Uploaded CSV file is empty.", [{"field": "file", "message": "Empty file"}])

        with staged_path.open("r", encoding="utf-8-sig", newline="") as in_f:
            reader = csv.reader(in_f)
            header = next(reader, None)
            normalized_headers = validate_csv_headers(header)
            row_count = sum(1 for _ in reader)
            if row_count > settings.MAX_UPLOAD_ROWS:
                raise ValidationAppError(
                    f"CSV exceeds maximum {settings.MAX_UPLOAD_ROWS} rows.",
                    [{"field": "file", "message": f"Row count {row_count} exceeds limit"}],
                )
    except UnicodeDecodeError as exc:
        staged_path.unlink(missing_ok=True)
        raise ValidationAppError("CSV must be UTF-8 encoded.", [{"field": "file", "message": "UTF-8 required"}]) from exc
    except Exception:
        staged_path.unlink(missing_ok=True)
        raise

    return staged_path, safe_name, normalized_headers, row_count


def process_staged_csv(
    db: Database,
    *,
    company_id: str | None,
    batch_id: str,
    staged_path: Path,
    safe_filename: str,
    uploaded_by: str,
    data_source: str = DataSource.IMPORTED.value,
    score_after_import: bool = False,
) -> dict[str, Any]:
    """Process staged CSV in chunks, write error CSV if any row fails, upsert merchants, optionally score."""
    settings = get_settings()
    started_at = utc_now()
    db["import_batches"].update_one(
        {"batch_id": batch_id},
        {
            "$set": {
                "batch_id": batch_id,
                "filename": safe_filename,
                "uploaded_by": uploaded_by,
                "status": "RUNNING",
                "data_source": data_source,
                "started_at": started_at,
            }
        },
        upsert=True,
    )

    accepted_docs: list[dict[str, Any]] = []
    accepted = 0
    rejected = 0
    duplicate = 0
    naive_ist_count = 0
    errors_sample: list[dict[str, Any]] = []
    all_errors: list[tuple[int, str, str, str]] = []
    seen_in_file: set[str] = set()
    merchants_to_upsert: dict[str, dict[str, Any]] = {}

    try:
        with staged_path.open("r", encoding="utf-8-sig", newline="") as f:
            raw_reader = csv.reader(f)
            raw_header = next(raw_reader, None)
            headers = validate_csv_headers(raw_header)

            candidate_rows: list[tuple[int, dict[str, str]]] = []
            for row_num, raw_vals in enumerate(raw_reader, start=2):
                if not any(v.strip() for v in raw_vals):
                    continue
                padded = raw_vals + [""] * max(0, len(headers) - len(raw_vals))
                row = {headers[i]: padded[i] for i in range(len(headers))}
                candidate_rows.append((row_num, row))

        # Check existing IDs in DB in chunks of 1000
        candidate_ids = [r.get("transaction_id", "").strip() for _, r in candidate_rows if r.get("transaction_id", "").strip()]
        existing_ids: set[str] = set()
        for i in range(0, len(candidate_ids), 1000):
            chunk_ids = candidate_ids[i : i + 1000]
            existing_match: dict[str, Any] = {"transaction_id": {"$in": chunk_ids}}
            if company_id:
                existing_match["company_id"] = company_id
            for d in db["transactions"].find(existing_match, {"transaction_id": 1}):
                existing_ids.add(d["transaction_id"])

        now = utc_now()
        for row_num, row in candidate_rows:
            try:
                txn_id = (row.get("transaction_id") or "").strip()
                if not txn_id:
                    canonical = "|".join([
                        str(row.get("transaction_time") or ""),
                        str(row.get("transaction_amount") or ""),
                        str(row.get("merchant_id") or row.get("merchant_name") or ""),
                        str(row.get("customer_id") or ""),
                        str(row.get("transaction_status") or ""),
                    ])
                    txn_id = f"TXN-IMP-{hashlib.sha256(canonical.encode('utf-8')).hexdigest()[:12].upper()}"
                if not ID_PATTERN.fullmatch(txn_id):
                    raise ValueError("transaction_id must match ^[A-Za-z0-9._:-]{1,64}$")

                if txn_id in seen_in_file or txn_id in existing_ids:
                    duplicate += 1
                    continue
                seen_in_file.add(txn_id)

                cust_id = (row.get("customer_id") or "").strip()
                if not cust_id:
                    cust_id = f"CUST-IMP-{hashlib.sha256(txn_id.encode('utf-8')).hexdigest()[:10].upper()}"
                if not ID_PATTERN.fullmatch(cust_id):
                    raise ValueError("customer_id is invalid")

                amt_str = (row.get("transaction_amount") or "").strip()
                try:
                    amount = float(amt_str)
                except ValueError as exc:
                    raise ValueError("transaction_amount must be numeric") from exc
                if amount < 0 or amount > 10_000_000:
                    raise ValueError("transaction_amount must be between 0 and 10,000,000")

                dt_utc, assumed_ist = _parse_timestamp_to_utc(row.get("transaction_time") or "")
                if assumed_ist:
                    naive_ist_count += 1

                method_raw = (row.get("payment_method") or "upi").strip().lower()
                method = PAYMENT_METHOD_ALIASES.get(method_raw, method_raw.upper().replace(" ", "_"))
                if method not in PAYMENT_METHOD_ALIASES.values():
                    raise ValueError(f"Unsupported payment_method '{row.get('payment_method')}'")

                status_raw = (row.get("transaction_status") or "").strip().upper().replace(" ", "_")
                status = STATUS_ALIASES.get(status_raw, status_raw)
                if status not in VALID_STATUSES:
                    raise ValueError(f"Unsupported transaction_status '{row.get('transaction_status')}'")

                raw_reason = (row.get("failure_reason") or "").strip()
                failure_reason: str | None = None
                if status == TransactionStatus.FAILED.value and raw_reason:
                    failure_reason = re.sub(r"\s+", "_", raw_reason.upper())[:64]

                merch_id = (row.get("merchant_id") or "").strip() or None
                merch_name = (row.get("merchant_name") or "").strip() or None
                merch_cat = (row.get("merchant_category") or "").strip() or None
                if merch_cat and merch_cat not in VALID_CATEGORIES:
                    merch_cat = None

                if merch_id and merch_name:
                    merchants_to_upsert[merch_id] = {
                        "merchant_id": merch_id,
                        "merchant_name": merch_name,
                        "category": merch_cat or MerchantCategory.E_COMMERCE.value,
                    }

                dev_id = (row.get("device_id") or "").strip() or "DEV-IMP0-IN"
                dev_type = (row.get("device_type") or "").strip().upper() or None
                if dev_type and dev_type not in VALID_DEVICE_TYPES:
                    dev_type = None

                state = (row.get("state") or row.get("transaction_location") or "").strip() or "Maharashtra"
                is_fraud = _parse_bool(row.get("is_fraud"))

                doc = {
                    "company_id": company_id,
                    "transaction_id": txn_id,
                    "external_id": txn_id,
                    "customer_id": cust_id,
                    "merchant_id": merch_id,
                    "merchant_name": merch_name or (merch_id or "Unspecified Merchant"),
                    "merchant_category": merch_cat,
                    "device_id": dev_id,
                    "device_type": dev_type,
                    "transaction_amount": round(amount, 2),
                    "currency": "INR",
                    "transaction_time": dt_utc,
                    "payment_method": method,
                    "provider_name": (row.get("provider_name") or "").strip() or None,
                    "transaction_status": status,
                    "failure_reason": failure_reason,
                    "latency_ms": int(row["latency_ms"]) if (row.get("latency_ms") or "").strip().isdigit() else None,
                    "transaction_location": {"state": state, "city": (row.get("city") or "").strip() or None},
                    "account_age_days": int(row["account_age_days"]) if (row.get("account_age_days") or "").strip().isdigit() else None,
                    "previous_transaction_count": (
                        int(row["previous_transaction_count"])
                        if (row.get("previous_transaction_count") or "").strip().isdigit()
                        else None
                    ),
                    "is_fraud": is_fraud,
                    "label_source": "imported_dataset" if is_fraud is not None else None,
                    "latest_prediction": None,
                    "data_source": data_source,
                    "import_batch_id": batch_id,
                    "created_at": now,
                    "updated_at": now,
                }
                accepted_docs.append(doc)
            except Exception as exc:
                rejected += 1
                err_msg = str(exc)
                raw_preview = str({k: v for k, v in row.items() if v})[:180]
                all_errors.append((row_num, "row", err_msg, raw_preview))
                if len(errors_sample) < 50:
                    errors_sample.append({"row": row_num, "field": "row", "message": err_msg})

        # Bulk insert in chunks of 2000
        for i in range(0, len(accepted_docs), 2000):
            chunk = accepted_docs[i : i + 2000]
            db["transactions"].insert_many(chunk, ordered=False)
            accepted += len(chunk)

        # Upsert unseen merchants
        for merch_id, m_doc in merchants_to_upsert.items():
            db["merchants"].update_one(
                {"merchant_id": merch_id, **({"company_id": company_id} if company_id else {})},
                {
                    "$setOnInsert": {
                        "merchant_id": merch_id,
                        "merchant_name": m_doc["merchant_name"],
                        "category": m_doc["category"],
                        "is_active": True,
                        "onboarded_at": now,
                        "data_source": data_source,
                        "created_at": now,
                    }
                },
                upsert=True,
            )

        errors_file_rel: str | None = None
        if all_errors:
            err_dir = settings.upload_dir_path / "import_errors"
            err_dir.mkdir(parents=True, exist_ok=True)
            err_path = err_dir / f"{batch_id}.csv"
            with err_path.open("w", encoding="utf-8", newline="") as ef:
                writer = csv.writer(ef)
                writer.writerow(["row_number", "field", "error", "original_value"])
                for rnum, fld, msg, orig in all_errors:
                    writer.writerow([
                        rnum,
                        sanitize_csv_cell(fld),
                        sanitize_csv_cell(msg),
                        sanitize_csv_cell(orig),
                    ])
            errors_file_rel = f"import_errors/{batch_id}.csv"

        if score_after_import and accepted_docs:
            try:
                from app.services.fraud_service import score_transaction_by_id

                for d in accepted_docs[:500]:
                    try:
                        score_transaction_by_id(db, d["transaction_id"], create_alert=True, company_id=company_id)
                    except Exception:
                        break
            except Exception:
                pass

        finished_at = utc_now()
        batch_record = {
            "batch_id": batch_id,
            "filename": safe_filename,
            "uploaded_by": uploaded_by,
            "status": "COMPLETED",
            "rows_total": accepted + rejected + duplicate,
            "rows_accepted": accepted,
            "rows_rejected": rejected,
            "rows_duplicate": duplicate,
            "naive_timestamps_assumed_ist": naive_ist_count,
            "errors_sample": errors_sample,
            "errors_file": errors_file_rel,
            "data_source": data_source,
            "started_at": started_at,
            "finished_at": finished_at,
        }
        db["import_batches"].update_one({"batch_id": batch_id}, {"$set": batch_record}, upsert=True)

        try:
            from app.services.notification_service import notify

            notify(
                db,
                category=NotificationCategory.DATA_IMPORT.value,
                severity=Severity.INFO.value,
                title=f"Dataset import {batch_id} completed",
                message=f"Accepted {accepted} rows, skipped {duplicate} duplicates, rejected {rejected} rows.",
                entity_type="import_batch",
                entity_id=batch_id,
                deep_link=f"/transactions?data_source={data_source}",
                dedupe_key=f"import:{batch_id}",
                roles=[Role.ADMIN.value],
            )
        except Exception:
            pass

        return batch_record
    except Exception as exc:
        db["import_batches"].update_one(
            {"batch_id": batch_id},
            {"$set": {"status": "FAILED", "error": str(exc), "finished_at": utc_now()}},
            upsert=True,
        )
        raise
    finally:
        staged_path.unlink(missing_ok=True)


def enqueue_csv_upload(
    db: Database,
    *,
    company_id: str | None = None,
    staged_path: Path,
    safe_filename: str,
    uploaded_by: str,
    data_source: str,
    score_after_import: bool,
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    if data_source not in (DataSource.IMPORTED.value, DataSource.ORIGINAL.value):
        staged_path.unlink(missing_ok=True)
        raise ValidationAppError(
            "data_source must be 'imported' or 'original'.",
            [{"field": "data_source", "message": "Allowed: imported, original"}],
        )
    batch_id = next_id(db, "IMP")
    now = utc_now()
    db["import_batches"].insert_one(
        {
            "batch_id": batch_id,
            "company_id": company_id,
            "filename": safe_filename,
            "uploaded_by": uploaded_by,
            "status": "QUEUED",
            "rows_total": 0,
            "rows_accepted": 0,
            "rows_rejected": 0,
            "rows_duplicate": 0,
            "errors_sample": [],
            "errors_file": None,
            "data_source": data_source,
            "started_at": now,
            "finished_at": None,
        }
    )
    log_audit(
        db,
        actor=actor,
        action="transactions.import",
        entity_type="import_batch",
        entity_id=batch_id,
        after_summary={"filename": safe_filename, "data_source": data_source, "status": "QUEUED"},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )
    submit_io_job(
        process_staged_csv,
        db,
        batch_id=batch_id,
        staged_path=staged_path,
        safe_filename=safe_filename,
        uploaded_by=uploaded_by,
        company_id=company_id,
        data_source=data_source,
        score_after_import=score_after_import,
    )
    return {"batch_id": batch_id, "status": "QUEUED", "filename": safe_filename}


def list_import_batches(db: Database, *, page: int = 1, page_size: int = 25, company_id: str | None = None) -> dict[str, Any]:
    match: dict[str, Any] = {"company_id": company_id} if company_id else {}
    total = db["import_batches"].count_documents(match)
    docs = (
        db["import_batches"]
        .find(match)
        .sort("started_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return paginated_response([serialize_doc(d) for d in docs], page, page_size, total)


def get_import_batch(db: Database, batch_id: str, *, company_id: str | None = None) -> dict[str, Any]:
    match: dict[str, Any] = {"batch_id": batch_id}
    if company_id:
        match["company_id"] = company_id
    doc = db["import_batches"].find_one(match)
    if not doc:
        raise NotFoundError("Import batch not found.")
    return serialize_doc(doc) or {}


def get_import_errors_csv(db: Database, batch_id: str, *, company_id: str | None = None) -> str:
    match: dict[str, Any] = {"batch_id": batch_id}
    if company_id:
        match["company_id"] = company_id
    doc = db["import_batches"].find_one(match)
    if not doc:
        raise NotFoundError("Import batch not found.")
    rel = doc.get("errors_file")
    if not rel:
        return "row_number,field,error,original_value\n"
    path = get_settings().upload_dir_path / rel
    if not path.exists():
        raise NotFoundError("Import error CSV file not found.")
    return path.read_text(encoding="utf-8")
