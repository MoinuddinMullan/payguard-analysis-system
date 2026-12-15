"""Authentication & registration routes: register, login, me, logout, change-password."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MeResponse,
    RegisterRequest,
    UserPublic,
)
from app.schemas.enums import DataSource
from app.security.permissions import get_permissions_for_role, require_authenticated
from app.security.rate_limit import check_login_rate_limit, check_register_rate_limit, client_ip
from app.security.tenant import apply_tenant_match, resolve_tenant_scope
from app.services import user_service
from app.services.simulator_service import simulator_manager
from app.utils.timeutils import to_iso_z

router = APIRouter(prefix="/auth", tags=["auth"])


def _public_auth() -> None:
    return None


_public_auth._payguard_permissions = ("public",)  # type: ignore[attr-defined]


@router.post(
    "/register",
    response_model=LoginResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_public_auth)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    check_register_rate_limit(request)
    return user_service.register_company(
        db,
        company_name=payload.company_name,
        password=payload.password,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/login", response_model=LoginResponse, dependencies=[Depends(_public_auth)])
def login(
    payload: LoginRequest,
    request: Request,
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    ident = payload.username or payload.email or ""
    check_login_rate_limit(request, ident)
    return user_service.authenticate_user(
        db,
        username=payload.username,
        email=payload.email,
        password=payload.password,
        remember_me=payload.remember_me,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/me", response_model=MeResponse)
def get_me(
    current_user: dict[str, Any] = Depends(require_authenticated()),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    scope = resolve_tenant_scope(current_user, None)
    match = apply_tenant_match({}, scope.company_id)
    try:
        sources_present = sorted([str(s) for s in db["transactions"].distinct("data_source", match) if s])
    except Exception:
        sources_present = []
    contains_sim = any(
        s in (DataSource.SYNTHETIC_DEMO.value, DataSource.SIMULATOR.value) for s in sources_present
    )
    latest_doc = list(
        db["transactions"].find(match, {"ingested_at": 1, "created_at": 1, "transaction_time": 1}).sort("created_at", DESCENDING).limit(1)
    )
    last_updated = None
    if latest_doc:
        ts = latest_doc[0].get("ingested_at") or latest_doc[0].get("created_at") or latest_doc[0].get("transaction_time")
        last_updated = to_iso_z(ts) if hasattr(ts, "isoformat") else None

    user_clean = {k: v for k, v in current_user.items() if not k.startswith("_")}
    if hasattr(user_clean.get("last_login_at"), "isoformat"):
        user_clean["last_login_at"] = to_iso_z(user_clean["last_login_at"])
    return {
        "user": user_clean,
        "permissions": get_permissions_for_role(current_user["role"]),
        "data_sources_present": sources_present,
        "contains_simulated_data": contains_sim,
        "last_data_updated_at": last_updated,
        "simulator_state": simulator_manager.get_state(),
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    current_user: dict[str, Any] = Depends(require_authenticated()),
    db: Database = Depends(get_db),
) -> Response:
    user_service.logout_user(
        db,
        user=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/change-password", response_model=UserPublic)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(require_authenticated()),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return user_service.change_password(
        db,
        user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
