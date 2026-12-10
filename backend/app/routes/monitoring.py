from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission

router = APIRouter(prefix="/monitoring", tags=["monitoring"])

_state = {"running": False, "speed": 1, "last_update": None, "documents": 0}


@router.get("")
def status(
    current_user: dict[str, Any] = Depends(require_permission("monitoring:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return {"mode": "SIMULATED", "items": [], **_state}


@router.post("/pause")
def pause(
    current_user: dict[str, Any] = Depends(require_permission("monitoring:control")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    _state["running"] = False
    return {"mode": "SIMULATED", "items": [], **_state}


@router.post("/resume")
def resume(
    current_user: dict[str, Any] = Depends(require_permission("monitoring:control")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    _state["running"] = True
    return {"mode": "SIMULATED", "items": [], **_state}
