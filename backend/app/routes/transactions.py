from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, UploadFile
from fastapi.responses import Response
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.auth import verify_ingest_api_key
from app.security.permissions import require_permission
from app.services import transaction_service
from app.services.audit_service import log_audit
from app.utils.errors import ValidationAppError
from app.utils.timeutils import utc_now

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("")
def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    sort: str | None = None,
    search: str | None = None,
    status: list[str] | None = Query(default=None),
    payment_method: list[str] | None = Query(default=None),
    merchant_id: str | None = None,
    customer_id: str | None = None,
    current_user: dict[str, Any] = Depends(require_permission("transactions:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return transaction_service.list_transactions(
        db,
        page=page,
        page_size=page_size,
        sort=sort,
        search=search,
        status=status,
        payment_method=payment_method,
        merchant_id=merchant_id,
        customer_id=customer_id,
    )


@router.get("/{transaction_id}")
def get_transaction(
    transaction_id: str,
    current_user: dict[str, Any] = Depends(require_permission("transactions:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return transaction_service.get_transaction(db, transaction_id)


@router.get("/export/csv")
def export_transactions(
    request: Request,
    current_user: dict[str, Any] = Depends(require_permission("transactions:export")),
    db: Database = Depends(get_db),
) -> Response:
    filt: dict[str, Any] = {}
    status = request.query_params.getlist("status")
    payment_method = request.query_params.getlist("payment_method")
    if status:
        filt["transaction_status"] = {"$in": status}
    if payment_method:
        filt["payment_method"] = {"$in": payment_method}
    content = transaction_service.export_transactions_csv(db, filt=filt)
    log_audit(
        db,
        actor=current_user,
        action="transactions.export",
        entity_type="transactions",
        entity_id="csv",
        after_summary={"row_limit": 100000},
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="payguard-transactions.csv"'},
    )


@router.post("/import")
async def import_transactions(
    request: Request,
    file: UploadFile,
    current_user: dict[str, Any] = Depends(require_permission("transactions:import")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise ValidationAppError("Only CSV uploads are accepted.", [{"field": "file", "message": "CSV required"}])
    content = await file.read()
    result = transaction_service.import_transactions_csv(
        db,
        content=content,
        filename=file.filename,
        uploaded_by=current_user["id"],
    )
    log_audit(
        db,
        actor=current_user,
        action="transactions.import",
        entity_type="import_batch",
        entity_id=result["batch_id"],
        after_summary={k: result[k] for k in ("rows_accepted", "rows_rejected", "rows_duplicate")},
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    return result


@router.post("/ingest")
async def ingest_transaction(
    request: Request,
    body: dict[str, Any],
    system: dict[str, Any] = Depends(verify_ingest_api_key),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    txn_id = str(body.get("transaction_id") or "")
    if not txn_id:
        raise ValidationAppError("transaction_id is required.", [{"field": "transaction_id", "message": "Required"}])
    if db["transactions"].find_one({"transaction_id": txn_id}):
        raise ValidationAppError("Transaction ID already exists.", [{"field": "transaction_id", "message": "Duplicate"}])
    doc = dict(body)
    doc["data_source"] = "imported"
    doc["created_at"] = utc_now()
    doc["updated_at"] = doc["created_at"]
    db["transactions"].insert_one(doc)
    return transaction_service.get_transaction(db, txn_id)
