"""Live transaction monitoring (simulator) routes (§6.3 & §6.4.7)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.services.simulator_service import simulator_manager

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("")
@router.get("/status")
def monitoring_status(
    _current_user: dict[str, Any] = Depends(require_permission("monitoring:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    open_alerts = int(db["fraud_alerts"].count_documents({"status": {"$in": ["OPEN", "UNDER_REVIEW"]}}))
    state = simulator_manager.get_state()
    return {"mode": "SIMULATED", "open_alerts": open_alerts, **state}


@router.get("/stream")
def monitoring_stream(
    after_seq: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    _current_user: dict[str, Any] = Depends(require_permission("monitoring:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    data = simulator_manager.get_stream(after_seq=after_seq, limit=limit)
    data["open_alerts"] = int(db["fraud_alerts"].count_documents({"status": {"$in": ["OPEN", "UNDER_REVIEW"]}}))
    return data


@router.post("/pause")
def pause_monitoring(
    current_user: dict[str, Any] = Depends(require_permission("monitoring:control")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    state = simulator_manager.pause(db, actor=current_user)
    return {"mode": "SIMULATED", **state}


@router.post("/resume")
def resume_monitoring(
    current_user: dict[str, Any] = Depends(require_permission("monitoring:control")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    state = simulator_manager.resume(db, actor=current_user)
    return {"mode": "SIMULATED", **state}


@router.post("/speed")
def set_monitoring_speed(
    payload: dict[str, Any] = Body(...),
    current_user: dict[str, Any] = Depends(require_permission("monitoring:control")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    multiplier = int(payload.get("multiplier", 1))
    state = simulator_manager.set_speed(db, multiplier=multiplier, actor=current_user)
    return {"mode": "SIMULATED", **state}
