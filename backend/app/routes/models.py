"""ML Model Lab routes: list, train, compare, deploy, active, experiments, datasets (§6.3 & §7.6)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request, status
from fastapi.responses import Response
from pymongo.database import Database

from app.database.mongodb import get_db
from app.security.permissions import require_permission
from app.security.rate_limit import client_ip, limit_endpoint
from app.services import model_service
from app.utils.filters import reject_nosql_operators

router = APIRouter(prefix="/models", tags=["models"])


@router.get("")
def list_models(
    _current_user: dict[str, Any] = Depends(require_permission("models:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return model_service.list_models_overview(db)


@router.get("/active")
def get_active_models(
    _current_user: dict[str, Any] = Depends(require_permission("models:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return model_service.get_active_models(db)


@router.get("/datasets")
def list_datasets(
    _current_user: dict[str, Any] = Depends(require_permission("models:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return model_service.list_selectable_datasets(db)


@router.get("/experiments")
def list_experiments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _current_user: dict[str, Any] = Depends(require_permission("models:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return model_service.list_experiments(db, page=page, page_size=page_size)


@router.get("/experiments/{experiment_id}")
def get_experiment(
    experiment_id: str,
    _current_user: dict[str, Any] = Depends(require_permission("models:read")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    return model_service.get_experiment(db, experiment_id)


@router.post(
    "/train",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_endpoint("models_train", max_attempts=5, window_seconds=300))],
)
def train_models(
    payload: dict[str, Any] = Body(...),
    current_user: dict[str, Any] = Depends(require_permission("models:train")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    reject_nosql_operators(payload)
    dataset = str(payload.get("dataset") or "synthetic_demo")
    test_strategy = str(payload.get("test_strategy") or "time_based")
    primary_metric = str(payload.get("primary_metric") or "pr_auc")
    models = payload.get("models") or [
        "Logistic Regression",
        "Decision Tree",
        "Random Forest",
        "XGBoost",
        "K-Nearest Neighbors",
        "Isolation Forest",
    ]
    use_analyst_labels = bool(payload.get("use_analyst_labels", False))
    run_sync = bool(payload.get("run_sync", False))
    return model_service.start_experiment_async(
        db,
        dataset=dataset,
        test_strategy=test_strategy,
        primary_metric=primary_metric,
        models=list(models),
        use_analyst_labels=use_analyst_labels,
        actor=current_user,
        run_sync=run_sync,
    )


@router.get("/compare")
def compare_models(
    family: str | None = Query(default=None),
    experiment_id: str | None = Query(default=None),
    format: str = Query(default="json"),
    _current_user: dict[str, Any] = Depends(require_permission("models:read")),
    db: Database = Depends(get_db),
) -> Any:
    if format.strip().lower() == "csv":
        csv_text = model_service.compare_models_csv(db, family=family, experiment_id=experiment_id)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="payguard-model-comparison.csv"'},
        )
    return model_service.compare_models(db, family=family, experiment_id=experiment_id)


@router.post("/{model_id}/deploy")
def deploy_model(
    model_id: str,
    request: Request,
    payload: dict[str, Any] = Body(default={}),
    current_user: dict[str, Any] = Depends(require_permission("models:deploy")),
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    reject_nosql_operators(payload)
    return model_service.deploy_model(
        db,
        model_id=model_id,
        note=payload.get("note"),
        actor=current_user,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
