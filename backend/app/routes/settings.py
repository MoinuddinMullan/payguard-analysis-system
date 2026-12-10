"""Settings and Demo Ingestion API Key routes (Master Prompt §6.3, §6.8, D-14)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.settings import ApiKeyRotateResponse, SettingsPatchRequest
from app.security.permissions import require_any_permission, require_permission
from app.security.rate_limit import client_ip, limit_endpoint
from app.services import settings_service

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
def get_settings_endpoint(
    current_user: dict[str, Any] = Depends(require_permission("settings:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return settings_service.get_settings_for_user(db, current_user)


@router.patch("")
def patch_settings_endpoint(
    payload: SettingsPatchRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(require_any_permission("profile:write", "settings:write")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return settings_service.update_settings(
        db,
        payload=payload.model_dump(exclude_unset=True),
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post(
    "/api-key/rotate",
    response_model=ApiKeyRotateResponse,
    dependencies=[Depends(limit_endpoint("api_key_rotate", max_attempts=5, window_seconds=300))],
)
def rotate_api_key_endpoint(
    request: Request,
    current_user: dict[str, Any] = Depends(require_permission("settings:write")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return settings_service.rotate_api_key(
        db,
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
