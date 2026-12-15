"""Public health-check route (Master Prompt §6.1 & D-11)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.config import get_settings
from app.database.mongodb import get_db, ping_db
from app.schemas.common import HealthResponse
from app.services.simulator_service import simulator_manager
from app.utils.timeutils import to_iso_z, utc_now

router = APIRouter(tags=["health"])


def _public_route() -> None:
    return None


_public_route._payguard_permissions = ("public",)  # type: ignore[attr-defined]


@router.get("/health", response_model=HealthResponse, dependencies=[Depends(_public_route)])
def health_check() -> HealthResponse:
    settings = get_settings()
    db_status = "unconfigured"
    if settings.MONGODB_URI:
        ok, err = ping_db()
        db_status = "ok" if ok else f"error:{err}"
    else:
        # In test mode a db override may be injected
        try:
            db: Database = get_db()
            ok, err = ping_db(db)
            db_status = "ok" if ok else f"error:{err}"
        except Exception:
            db_status = "unconfigured"

    sim = simulator_manager.get_state()
    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        db=db_status,
        simulator={
            "running": sim["running"],
            "speed": sim["speed"],
            "autostart": settings.SIMULATOR_AUTOSTART,
            "cap": settings.SIMULATOR_MAX_DOCS,
            "cap_reached": sim["cap_reached"],
        },
        version=settings.APP_VERSION,
        server_time=to_iso_z(utc_now()) or "",
    )
