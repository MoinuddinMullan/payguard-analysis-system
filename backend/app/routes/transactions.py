"""Transaction explorer, upload/import, export, and ingestion routes (§6.3)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Form, Query, Request, UploadFile, status
from fastapi.responses import Response
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.transactions import (
    IngestTransactionRequest,
    TransactionListResponse,
    UploadQueuedResponse,
)
from app.security.auth import verify_ingest_api_key
from app.security.permissions import require_permission
from app.security.rate_limit import client_ip, limit_endpoint
from app.security.tenant import TenantScope, get_tenant_scope
from app.services import import_service, transaction_service
from app.services.audit_service import log_audit
from app.utils.filters import CommonFilters, get_common_filters, reject_nosql_operators, reject_client_company_id

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("/template.csv")
def download_import_template() -> Response:
    content = (
        "payment_date,amount,status,payment_method,merchant,customer,payment_id\n"
        "2026-03-01 10:30,1500.00,Success,UPI,Acme Store,CUST-0001,PAY-0001\n"
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="payguard-import-template.csv"'},
    )


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    sort: str | None = None,
    search: str | None = None,
    min_amount: float | None = Query(default=None, ge=0),
    max_amount: float | None = Query(default=None, ge=0),
    customer_id: str | None = None,
    filters: CommonFilters = Depends(get_common_filters),
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("transactions:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return transaction_service.list_transactions(
        db,
        page=page,
        page_size=page_size,
        sort=sort,
        filters=filters,
        search=search,
        min_amount=min_amount,
        max_amount=max_amount,
        customer_id=customer_id,
    )


@router.get("/export")
@router.get("/export/csv")
def export_transactions(
    request: Request,
    search: str | None = None,
    min_amount: float | None = Query(default=None, ge=0),
    max_amount: float | None = Query(default=None, ge=0),
    customer_id: str | None = None,
    filters: CommonFilters = Depends(get_common_filters),
    current_user: dict[str, Any] = Depends(require_permission("transactions:export")),
    db: Database = Depends(get_db),
) -> Response:
    filt = transaction_service.build_explorer_query(
        db,
        filters=filters,
        search=search,
        min_amount=min_amount,
        max_amount=max_amount,
        customer_id=customer_id,
        include_status=True,
    )
    content = transaction_service.export_transactions_csv(db, filt=filt)
    log_audit(
        db,
        actor=current_user,
        action="transactions.export",
        entity_type="transactions",
        entity_id="csv",
        after_summary={"row_limit": 100000, "filters": filters.to_scope_dict().get("filters")},
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="payguard-transactions.csv"'},
    )


@router.post(
    "/upload",
    response_model=UploadQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_endpoint("transactions_upload", max_attempts=10, window_seconds=300))],
)
async def upload_transactions(
    request: Request,
    file: UploadFile,
    data_source: str = Form(default="imported"),
    score_after_import: bool = Form(default=False),
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("transactions:import")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    staged_path, safe_name, _headers, _row_count = await import_service.stage_csv_upload(file)
    return import_service.enqueue_csv_upload(
        db,
        company_id=scope.company_id,
        staged_path=staged_path,
        safe_filename=safe_name,
        uploaded_by=current_user["id"],
        data_source=data_source,
        score_after_import=score_after_import,
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/import",
    dependencies=[Depends(limit_endpoint("transactions_import", max_attempts=10, window_seconds=300))],
)
async def import_transactions_sync_route(
    request: Request,
    file: UploadFile,
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("transactions:import")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        from app.utils.errors import ValidationAppError

        raise ValidationAppError("Only CSV uploads are accepted.", [{"field": "file", "message": "CSV required"}])
    content = await file.read()
    result = transaction_service.import_transactions_csv_sync(
        db,
        company_id=scope.company_id,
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
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    return result


@router.get("/imports")
def list_imports(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("transactions:import")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return import_service.list_import_batches(db, page=page, page_size=page_size, company_id=scope.company_id)


@router.get("/imports/{batch_id}")
def get_import_batch(
    batch_id: str,
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("transactions:import")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return import_service.get_import_batch(db, batch_id, company_id=scope.company_id)


@router.get("/imports/{batch_id}/errors.csv")
def download_import_errors(
    batch_id: str,
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("transactions:import")),
    db: Database = Depends(get_db),
) -> Response:
    csv_text = import_service.get_import_errors_csv(db, batch_id, company_id=scope.company_id)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{batch_id}-errors.csv"'},
    )


@router.post(
    "/ingest",
    dependencies=[Depends(limit_endpoint("transactions_ingest", max_attempts=120, window_seconds=60))],
)
def ingest_transaction(
    request: Request,
    payload: IngestTransactionRequest,
    system_actor: dict[str, Any] = Depends(verify_ingest_api_key),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    data = payload.model_dump()
    reject_nosql_operators(data)
    reject_client_company_id(data)
    return transaction_service.ingest_single_transaction(
        db,
        payload=data,
        actor=system_actor,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/{transaction_id}")
def get_transaction(
    transaction_id: str,
    scope: TenantScope = Depends(get_tenant_scope),
    _current_user: dict[str, Any] = Depends(require_permission("transactions:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return transaction_service.get_transaction_detail(db, transaction_id, company_id=scope.company_id)
