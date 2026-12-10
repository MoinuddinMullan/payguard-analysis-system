"""Global application settings, validation, and Demo Ingestion API key lifecycle (Master Prompt §6.8 & D-14)."""

from __future__ import annotations

import copy
import secrets
from typing import Any

from pymongo.database import Database

from app.schemas.enums import FailureReason, Role, Severity
from app.security.auth import hash_api_key
from app.services.audit_service import log_audit
from app.utils.errors import ForbiddenError, ValidationAppError
from app.utils.serialization import serialize_value
from app.utils.timeutils import to_iso_z, utc_now

DEFAULT_SETTINGS: dict[str, Any] = {
    "_id": "global",
    "risk": {
        "medium_min": 40,
        "high_min": 70,
        "critical_min": 90,
        "anomaly_alerts_enabled": True,
        "anomaly_alert_percentile": 99.5,
    },
    "cases": {
        "auto_create_min_severity": "HIGH",
        "auto_close_after_disposition": False,
    },
    "sla_hours": {"CRITICAL": 1, "HIGH": 4, "MEDIUM": 24, "LOW": 72},
    "models": {"active_supervised_model_id": None, "active_anomaly_model_id": None},
    "failure_spike": {
        "window_minutes": 30,
        "rate_threshold_pct": 10.0,
        "min_volume": 50,
        "cooldown_minutes": 30,
    },
    "elevated_failure": {"min_volume": 200, "delta_pp": 2.0},
    "unusual_behaviour": {
        "max_devices": 3,
        "velocity_count": 5,
        "velocity_window_min": 10,
        "amount_multiple": 4.0,
    },
    "heatmap": {"min_cell_volume": 20},
    "monitoring": {"autostart": False, "speed": 1},
    "reports": {
        "retry_recovery_rate": 0.30,
        "recoverable_reasons": [
            FailureReason.NETWORK_ERROR.value,
            FailureReason.TIMEOUT.value,
            FailureReason.BANK_SERVER_ERROR.value,
        ],
    },
    "display": {"default_range": "30d", "timezone": "Asia/Kolkata"},
    "kpi_targets": {"success_rate_pct": None},
    "api_key": {
        "hash": None,
        "prefix": None,
        "last4": None,
        "rotated_at": None,
        "rotated_by": None,
    },
    "updated_at": None,
    "updated_by": None,
}

GLOBAL_SECTION_KEYS = (
    "risk",
    "cases",
    "sla_hours",
    "failure_spike",
    "elevated_failure",
    "unusual_behaviour",
    "heatmap",
    "reports",
    "display",
    "kpi_targets",
)


def ensure_default_settings(db: Database) -> dict[str, Any]:
    existing = db["app_settings"].find_one({"_id": "global"})
    if existing:
        return existing
    doc = copy.deepcopy(DEFAULT_SETTINGS)
    db["app_settings"].insert_one(doc)
    return doc


def validate_settings_candidate(merged: dict[str, Any]) -> None:
    errors: list[dict[str, str]] = []

    risk = merged["risk"]
    m_min = risk["medium_min"]
    h_min = risk["high_min"]
    c_min = risk["critical_min"]
    if not (0 < m_min < h_min < c_min <= 100):
        errors.append(
            {
                "field": "risk.high_min",
                "message": "Thresholds must satisfy 0 < medium_min < high_min < critical_min <= 100.",
            }
        )
    if not (0 < m_min <= 98):
        errors.append({"field": "risk.medium_min", "message": "Medium threshold must be between 1 and 98."})
    if not (1 <= c_min <= 100):
        errors.append({"field": "risk.critical_min", "message": "Critical threshold must be <= 100."})

    pct = risk["anomaly_alert_percentile"]
    if not (50.0 <= pct <= 100.0):
        errors.append(
            {
                "field": "risk.anomaly_alert_percentile",
                "message": "Anomaly alert percentile must be between 50 and 100.",
            }
        )

    cases = merged["cases"]
    if cases["auto_create_min_severity"] not in (
        Severity.MEDIUM.value,
        Severity.HIGH.value,
        Severity.CRITICAL.value,
    ):
        errors.append(
            {
                "field": "cases.auto_create_min_severity",
                "message": "auto_create_min_severity must be MEDIUM, HIGH, or CRITICAL.",
            }
        )

    for prio in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        val = merged["sla_hours"].get(prio)
        if not isinstance(val, int) or val < 1 or val > 720:
            errors.append(
                {
                    "field": f"sla_hours.{prio}",
                    "message": "SLA hours must be an integer between 1 and 720.",
                }
            )

    fs = merged["failure_spike"]
    if fs["window_minutes"] < 5 or fs["window_minutes"] > 1440:
        errors.append({"field": "failure_spike.window_minutes", "message": "Window minutes must be 5–1440."})
    if not (0.1 <= fs["rate_threshold_pct"] <= 100.0):
        errors.append({"field": "failure_spike.rate_threshold_pct", "message": "Rate threshold must be 0.1–100%."})
    if fs["min_volume"] < 1:
        errors.append({"field": "failure_spike.min_volume", "message": "Minimum volume must be >= 1."})
    if fs["cooldown_minutes"] < 1:
        errors.append({"field": "failure_spike.cooldown_minutes", "message": "Cooldown must be >= 1 minute."})

    ef = merged["elevated_failure"]
    if ef["min_volume"] < 1:
        errors.append({"field": "elevated_failure.min_volume", "message": "Minimum volume must be >= 1."})
    if not (0.1 <= ef["delta_pp"] <= 100.0):
        errors.append({"field": "elevated_failure.delta_pp", "message": "Delta pp must be 0.1–100."})

    ub = merged["unusual_behaviour"]
    if ub["max_devices"] < 2:
        errors.append({"field": "unusual_behaviour.max_devices", "message": "max_devices must be >= 2."})
    if ub["velocity_count"] < 2:
        errors.append({"field": "unusual_behaviour.velocity_count", "message": "velocity_count must be >= 2."})
    if ub["velocity_window_min"] < 1:
        errors.append({"field": "unusual_behaviour.velocity_window_min", "message": "velocity_window_min must be >= 1."})
    if ub["amount_multiple"] < 1.1:
        errors.append({"field": "unusual_behaviour.amount_multiple", "message": "amount_multiple must be >= 1.1."})

    if merged["heatmap"]["min_cell_volume"] < 1:
        errors.append({"field": "heatmap.min_cell_volume", "message": "min_cell_volume must be >= 1."})

    rrr = merged["reports"]["retry_recovery_rate"]
    if not (0.0 <= rrr <= 1.0):
        errors.append({"field": "reports.retry_recovery_rate", "message": "retry_recovery_rate must be between 0 and 1."})

    if merged["display"]["default_range"] not in ("today", "7d", "30d", "90d"):
        errors.append({"field": "display.default_range", "message": "default_range must be today, 7d, 30d, or 90d."})

    target = merged["kpi_targets"].get("success_rate_pct")
    if target is not None and not (0.0 < target <= 100.0):
        errors.append({"field": "kpi_targets.success_rate_pct", "message": "Target success rate must be (0, 100]."})

    if errors:
        raise ValidationAppError("Settings validation failed.", errors)


def _strip_api_key_secret(doc: dict[str, Any], is_admin: bool) -> dict[str, Any]:
    out = copy.deepcopy(doc)
    out.pop("_id", None)
    api_cfg = out.get("api_key") or {}
    if is_admin:
        out["api_key"] = {
            "configured": bool(api_cfg.get("hash")),
            "prefix": api_cfg.get("prefix"),
            "last4": api_cfg.get("last4"),
            "rotated_at": serialize_value(api_cfg.get("rotated_at")),
            "rotated_by": api_cfg.get("rotated_by"),
        }
    else:
        out.pop("api_key", None)
    return serialize_value(out)


def get_settings_for_user(db: Database, user: dict[str, Any]) -> dict[str, Any]:
    raw = ensure_default_settings(db)
    is_admin = user.get("role") == Role.ADMIN.value
    global_view = _strip_api_key_secret(raw, is_admin=is_admin)
    return {
        "profile": {
            "id": user["id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
            "notification_prefs": user.get("notification_prefs", {}),
        },
        "global_settings": global_view,
        "can_edit_global": is_admin,
    }


def update_settings(
    db: Database,
    *,
    payload: dict[str, Any],
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    profile_patch = payload.get("profile")
    global_patch = {k: v for k, v in payload.items() if k in GLOBAL_SECTION_KEYS and v is not None}

    if global_patch and actor.get("role") != Role.ADMIN.value:
        raise ForbiddenError("Only administrators can modify global configuration.")

    if profile_patch:
        user_updates: dict[str, Any] = {}
        before_prof: dict[str, Any] = {}
        after_prof: dict[str, Any] = {}
        if profile_patch.get("full_name") is not None:
            new_name = profile_patch["full_name"].strip()
            if len(new_name) < 2:
                raise ValidationAppError(
                    "Full name must be at least 2 characters.",
                    [{"field": "profile.full_name", "message": "Minimum 2 characters"}],
                )
            if new_name != actor["full_name"]:
                before_prof["full_name"] = actor["full_name"]
                after_prof["full_name"] = new_name
                user_updates["full_name"] = new_name
        if profile_patch.get("notification_prefs") is not None:
            prefs = {str(k): bool(v) for k, v in profile_patch["notification_prefs"].items()}
            before_prof["notification_prefs"] = actor.get("notification_prefs", {})
            after_prof["notification_prefs"] = prefs
            user_updates["notification_prefs"] = prefs
        if user_updates:
            from bson import ObjectId

            user_updates["updated_at"] = utc_now()
            db["users"].update_one({"_id": ObjectId(actor["id"])}, {"$set": user_updates})
            actor.update(user_updates)
            log_audit(
                db,
                actor=actor,
                action="profile.updated",
                entity_type="user",
                entity_id=actor["id"],
                before_summary=before_prof,
                after_summary=after_prof,
                ip=ip,
                user_agent=user_agent,
                request_id=request_id,
            )

    if global_patch:
        current = ensure_default_settings(db)
        candidate = copy.deepcopy(current)
        before_diff: dict[str, Any] = {}
        after_diff: dict[str, Any] = {}

        for section, section_updates in global_patch.items():
            if isinstance(section_updates, dict):
                current_section = candidate.get(section, {})
                for field_key, new_val in section_updates.items():
                    if new_val is None and section != "kpi_targets":
                        continue
                    old_val = current_section.get(field_key)
                    if old_val != new_val:
                        before_diff[f"{section}.{field_key}"] = old_val
                        after_diff[f"{section}.{field_key}"] = new_val
                        current_section[field_key] = new_val
                candidate[section] = current_section

        validate_settings_candidate(candidate)

        if after_diff:
            now = utc_now()
            set_fields = {s: candidate[s] for s in global_patch}
            set_fields["updated_at"] = now
            set_fields["updated_by"] = actor["id"]
            db["app_settings"].update_one({"_id": "global"}, {"$set": set_fields})
            log_audit(
                db,
                actor=actor,
                action="settings.updated",
                entity_type="app_settings",
                entity_id="global",
                before_summary=before_diff,
                after_summary=after_diff,
                ip=ip,
                user_agent=user_agent,
                request_id=request_id,
            )

    return get_settings_for_user(db, actor)


def rotate_api_key(
    db: Database,
    *,
    actor: dict[str, Any],
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    ensure_default_settings(db)
    raw_token = f"pg_demo_{secrets.token_urlsafe(24)}"
    prefix = raw_token[:12]
    last4 = raw_token[-4:]
    key_hash = hash_api_key(raw_token)
    now = utc_now()

    prev = db["app_settings"].find_one({"_id": "global"}, {"api_key": 1}) or {}
    prev_meta = prev.get("api_key") or {}

    db["app_settings"].update_one(
        {"_id": "global"},
        {
            "$set": {
                "api_key": {
                    "hash": key_hash,
                    "prefix": prefix,
                    "last4": last4,
                    "rotated_at": now,
                    "rotated_by": actor["full_name"],
                },
                "updated_at": now,
                "updated_by": actor["id"],
            }
        },
    )

    log_audit(
        db,
        actor=actor,
        action="api_key.rotated",
        entity_type="app_settings",
        entity_id="global",
        before_summary={"prefix": prev_meta.get("prefix"), "last4": prev_meta.get("last4")},
        after_summary={"prefix": prefix, "last4": last4},
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )

    return {
        "api_key": raw_token,
        "prefix": prefix,
        "last4": last4,
        "rotated_at": to_iso_z(now),
        "note": "Demo Ingestion API Key (not connected to any real payment gateway). Save now — it will not be shown again.",
    }
