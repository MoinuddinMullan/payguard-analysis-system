"""Company gateway connection and push-key routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.security.tenant import TenantScope, get_tenant_scope
from app.services.connection_service import (
    connection_status,
    connect_gateway,
    create_push_key,
    disable_push_key,
    disconnect_gateway,
    sync_gateway,
)
from app.utils.errors import ForbiddenError

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("")
def get_connection(
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("connection:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    company_id = scope.company_id
    if not company_id:
        return {"connected_companies": 0, "connections": []}
    return connection_status(db, company_id)


@router.post("/gateway")
def gateway_connect(
    payload: dict[str, Any],
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("connection:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not scope.company_id:
        raise ForbiddenError("Company scope is required.")
    credentials = payload.get("credentials") or {}
    return connect_gateway(
        db,
        company_id=scope.company_id,
        gateway=str(payload.get("gateway") or "razorpay"),
        credentials={str(k): str(v) for k, v in credentials.items()},
        actor=current_user,
    )


@router.post("/gateway/disconnect")
def gateway_disconnect(
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("connection:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not scope.company_id:
        raise ForbiddenError("Company scope is required.")
    return disconnect_gateway(db, scope.company_id, current_user)


@router.post("/push-key")
def push_key_create(
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("connection:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not scope.company_id:
        raise ForbiddenError("Company scope is required.")
    return create_push_key(db, scope.company_id, current_user)


@router.post("/push-key/regenerate")
def push_key_regenerate(
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("connection:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not scope.company_id:
        raise ForbiddenError("Company scope is required.")
    return create_push_key(db, scope.company_id, current_user)


@router.post("/push-key/off")
def push_key_off(
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("connection:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not scope.company_id:
        raise ForbiddenError("Company scope is required.")
    return disable_push_key(db, scope.company_id, current_user)


@router.post("/gateway/sync")
def gateway_sync(
    scope: TenantScope = Depends(get_tenant_scope),
    current_user: dict[str, Any] = Depends(require_permission("connection:manage")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    if not scope.company_id:
        raise ForbiddenError("Company scope is required.")
    return sync_gateway(db, scope.company_id, current_user)
