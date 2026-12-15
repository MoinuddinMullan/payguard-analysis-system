"""Model artifact persistence, SHA-256 verification, LRU cache, and atomic deploy/rollback (§7.6)."""

from __future__ import annotations

import hashlib
import logging
from collections import OrderedDict
from pathlib import Path
from typing import Any

import joblib
import sklearn
import xgboost
from pymongo import DESCENDING
from pymongo.database import Database

from app.config import get_settings
from app.schemas.enums import ModelStatus, NotificationCategory, Role, Severity
from app.services.audit_service import log_audit
from app.services.notification_service import notify
from app.services.settings_service import ensure_default_settings
from app.utils.errors import ConflictError, NotFoundError
from app.utils.ids import next_id
from app.utils.serialization import serialize_doc
from app.utils.timeutils import utc_now

_logger = logging.getLogger("payguard.registry")
_BUNDLE_CACHE: OrderedDict[str, tuple[str, dict[str, Any]]] = OrderedDict()
_CACHE_MAX = 2


def clear_bundle_cache() -> None:
    _BUNDLE_CACHE.clear()


def _next_model_version(db: Database, model_name: str) -> str:
    existing = list(
        db["model_registry"].find({"model_name": model_name}, {"version": 1}).sort("created_at", DESCENDING).limit(1)
    )
    if not existing:
        return "1.0.0"
    ver = str(existing[0].get("version") or "1.0.0")
    parts = ver.split(".")
    try:
        patch = int(parts[-1]) + 1
        return f"{parts[0]}.{parts[1]}.{patch}"
    except Exception:
        return "1.0.1"


def register_model_artifact(
    db: Database,
    *,
    model_name: str,
    model_family: str,
    experiment_id: str,
    bundle: dict[str, Any] | None,
    feature_list: list[str],
    deployable: bool,
    status: str | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    model_dir = settings.model_dir_path
    model_dir.mkdir(parents=True, exist_ok=True)

    model_id = next_id(db, "MDL")
    version = _next_model_version(db, model_name)
    now = utc_now()

    rel_path: str | None = None
    sha256: str | None = None
    if bundle is not None:
        meta = bundle.setdefault("metadata", {})
        meta.update(
            {
                "model_id": model_id,
                "model_name": model_name,
                "model_family": model_family,
                "version": version,
                "experiment_id": experiment_id,
                "library_versions": {
                    "scikit_learn": sklearn.__version__,
                    "xgboost": xgboost.__version__,
                },
                "trained_at": now.isoformat(),
            }
        )
        file_name = f"{model_id}.joblib"
        artifact_path = model_dir / file_name
        joblib.dump(bundle, artifact_path)
        sha256 = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        rel_path = file_name

    resolved_status = status or (ModelStatus.READY.value if deployable else ModelStatus.NOT_DEPLOYABLE.value)
    doc = {
        "model_id": model_id,
        "model_name": model_name,
        "model_family": model_family,
        "version": version,
        "artifact_path": rel_path,
        "artifact_sha256": sha256,
        "feature_list": list(feature_list),
        "experiment_id": experiment_id,
        "status": resolved_status,
        "deployable": bool(deployable),
        "deployed_at": None,
        "deployed_by": None,
        "previous_deployed_model_id": None,
        "created_at": now,
    }
    db["model_registry"].insert_one(doc)
    return doc


def load_model_bundle(db: Database, model_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify MODEL_DIRECTORY containment + SHA-256 digest before loading joblib bundle."""
    reg_doc = db["model_registry"].find_one({"model_id": model_id})
    if not reg_doc:
        raise NotFoundError(f"Model {model_id} not found in registry.")
    rel = reg_doc.get("artifact_path")
    expected_sha = reg_doc.get("artifact_sha256")
    if not rel or not expected_sha:
        raise ConflictError(f"Model {model_id} has no persisted artifact.")

    model_dir = get_settings().model_dir_path.resolve()
    candidate = (model_dir / rel).resolve()
    if candidate.parent != model_dir and model_dir not in candidate.parents:
        raise ConflictError("Artifact path outside MODEL_DIRECTORY is forbidden.")
    if not candidate.exists():
        raise NotFoundError(f"Artifact file missing for {model_id}.")

    cached = _BUNDLE_CACHE.get(model_id)
    if cached and cached[0] == expected_sha:
        _BUNDLE_CACHE.move_to_end(model_id)
        return reg_doc, cached[1]

    actual_sha = hashlib.sha256(candidate.read_bytes()).hexdigest()
    if actual_sha != expected_sha:
        raise ConflictError(
            f"Artifact SHA-256 verification failed for {model_id}.",
            code="ARTIFACT_INTEGRITY_ERROR",
        )

    bundle = joblib.load(candidate)
    libs = (bundle.get("metadata") or {}).get("library_versions") or {}
    if libs.get("scikit_learn") and libs["scikit_learn"] != sklearn.__version__:
        _logger.warning("Model %s trained on sklearn %s, running %s", model_id, libs["scikit_learn"], sklearn.__version__)

    _BUNDLE_CACHE[model_id] = (expected_sha, bundle)
    _BUNDLE_CACHE.move_to_end(model_id)
    while len(_BUNDLE_CACHE) > _CACHE_MAX:
        _BUNDLE_CACHE.popitem(last=False)

    return reg_doc, bundle


def deploy_model(
    db: Database,
    *,
    model_id: str,
    note: str | None,
    actor: dict[str, Any] | None,
    ip: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    reg_doc = db["model_registry"].find_one({"model_id": model_id})
    if not reg_doc:
        raise NotFoundError(f"Model {model_id} not found.")
    if not reg_doc.get("deployable") or reg_doc.get("status") in (
        ModelStatus.NOT_DEPLOYABLE.value,
        ModelStatus.FAILED.value,
        ModelStatus.ARCHIVED.value,
    ):
        raise ConflictError(f"Model {model_id} ({reg_doc.get('model_name')}) is not deployable.")

    # Verify artifact integrity before deploying
    load_model_bundle(db, model_id)

    settings_doc = ensure_default_settings(db)
    family = reg_doc["model_family"]
    pointer_key = "active_supervised_model_id" if family == "supervised" else "active_anomaly_model_id"
    prev_model_id = (settings_doc.get("models") or {}).get(pointer_key)
    now = utc_now()

    if prev_model_id and prev_model_id != model_id:
        db["model_registry"].update_one(
            {"model_id": prev_model_id, "status": ModelStatus.DEPLOYED.value},
            {"$set": {"status": ModelStatus.READY.value}},
        )

    db["model_registry"].update_one(
        {"model_id": model_id},
        {
            "$set": {
                "status": ModelStatus.DEPLOYED.value,
                "deployed_at": now,
                "deployed_by": actor["id"] if actor else "system:seed",
                "previous_deployed_model_id": prev_model_id,
                "deploy_note": (note or "").strip() or None,
            }
        },
    )
    db["app_settings"].update_one(
        {"_id": "global"},
        {"$set": {f"models.{pointer_key}": model_id, "updated_at": now}},
    )

    log_audit(
        db,
        actor=actor,
        action="model.deployed",
        entity_type="model_registry",
        entity_id=model_id,
        before_summary={pointer_key: prev_model_id},
        after_summary={
            pointer_key: model_id,
            "model_name": reg_doc["model_name"],
            "version": reg_doc["version"],
            "note": note,
        },
        ip=ip,
        user_agent=user_agent,
        request_id=request_id,
    )

    try:
        notify(
            db,
            category=NotificationCategory.ML_MODEL.value,
            severity=Severity.INFO.value,
            title=f"Deployed {reg_doc['model_name']} v{reg_doc['version']}",
            message=f"Model {model_id} is now active for {family} scoring.",
            entity_type="model_registry",
            entity_id=model_id,
            deep_link="/ml-lab",
            dedupe_key=f"deploy:{model_id}:{int(now.timestamp())}",
            roles=[Role.ADMIN.value, Role.FRAUD_ANALYST.value],
        )
    except Exception:
        pass

    fresh = db["model_registry"].find_one({"model_id": model_id})
    out = serialize_doc(fresh)
    assert out is not None
    return out
