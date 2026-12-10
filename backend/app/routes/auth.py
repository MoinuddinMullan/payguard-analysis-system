"""Authentication routes: login, me, logout, change-password (Master Prompt §6.2–6.3)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from pymongo.database import Database

from app.config import get_settings
from app.database.mongodb import get_db
from app.schemas.auth import ChangePasswordRequest, LoginRequest, LoginResponse, MeResponse, UserPublic
from app.schemas.enums import DataSource
from app.security.permissions import get_permissions_for_role, require_authenticated
from app.security.rate_limit import check_login_rate_limit, client_ip
from app.services import user_service
from app.utils.timeutils import to_iso_z

router = APIRouter(prefix="/auth", tags=["auth"])


def _public_login() -> None:
    return None


_public_login._payguard_permissions = ("public",)  # type: ignore[attr-defined]


@router.post("/login", response_model=LoginResponse, dependencies=[Depends(_public_login)])
def login(
    payload: LoginRequest,
    request: Request,
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    check_login_rate_limit(request, payload.email)
    return user_service.authenticate_user(
        db,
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
    settings = get_settings()
    try:
        sources_present = sorted([str(s) for s in db["transactions"].distinct("data_source") if s])
    except Exception:
        sources_present = []
    contains_sim = any(
        s in (DataSource.SYNTHETIC_DEMO.value, DataSource.SIMULATOR.value) for s in sources_present
    )
    user_clean = {k: v for k, v in current_user.items() if not k.startswith("_")}
    if isinstance(user_clean.get("last_login_at"), object) and hasattr(user_clean.get("last_login_at"), "isoformat"):
        user_clean["last_login_at"] = to_iso_z(user_clean["last_login_at"])
    return {
        "user": user_clean,
        "permissions": get_permissions_for_role(current_user["role"]),
        "data_sources_present": sources_present,
        "contains_simulated_data": contains_sim,
        "simulator_state": {
            "running": False,
            "speed": 1,
            "max_docs": settings.SIMULATOR_MAX_DOCS,
        },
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
