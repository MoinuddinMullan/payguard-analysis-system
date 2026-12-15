"""Notifications routes (§6.3 & §6.4.4)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    category: str | None = Query(default=None),
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: dict[str, Any] = Depends(require_permission("notifications:own")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return notification_service.list_notifications(
        db,
        user_id=current_user["id"],
        category=category,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )


@router.patch("/{notification_id}/read")
def mark_read(
    notification_id: str,
    current_user: dict[str, Any] = Depends(require_permission("notifications:own")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return notification_service.mark_notification_read(
        db,
        user_id=current_user["id"],
        notification_id=notification_id,
    )


@router.post("/read-all")
@router.patch("/read-all")
def mark_all_read(
    category: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(require_permission("notifications:own")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return notification_service.mark_all_notifications_read(
        db,
        user_id=current_user["id"],
        category=category,
    )
