"""Shared query-filter dependency and MongoDB match builder (Master Prompt §6.1 & §11)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from fastapi import Depends, Query
from pymongo.database import Database

from app.database.mongodb import get_db
from app.schemas.enums import DataSource, MerchantCategory, PaymentMethod, RiskLevel, TransactionStatus
from app.security.tenant import TenantScope, get_tenant_scope
from app.services.settings_service import ensure_default_settings
from app.utils.errors import ValidationAppError
from app.utils.timeutils import parse_ist_date_bounds, to_iso_z

VALID_RANGES = {"today", "7d", "30d", "90d", "custom", "this_month", "last_month", "ytd", "all", "month"}


def reject_client_company_id(payload: Any) -> None:
    """Reject client payloads attempting to supply tenant ownership (M2 §6.2)."""
    if isinstance(payload, dict) and "company_id" in payload:
        raise ValidationAppError(
            "company_id is managed by the server and cannot be provided.",
            [{"field": "company_id", "message": "Forbidden in request body"}],
        )


def reject_nosql_operators(payload: Any, path: str = "body") -> None:
    """Reject JSON dict keys starting with '$' or containing '.' in user inputs (§11)."""
    if isinstance(payload, dict):
        for key, val in payload.items():
            skey = str(key)
            if skey.startswith("$") or "." in skey:
                raise ValidationAppError(
                    "Invalid field name in request payload.",
                    [{"field": f"{path}.{skey}", "message": "Field names cannot start with '$' or contain '.'"}],
                )
            reject_nosql_operators(val, f"{path}.{skey}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            reject_nosql_operators(item, f"{path}[{idx}]")


@dataclass
class CommonFilters:
    range_key: str
    date_from: str | None
    date_to: str | None
    start_utc: datetime
    end_utc: datetime
    prev_start_utc: datetime
    prev_end_utc: datetime
    payment_method: list[str] | None
    status: list[str] | None
    merchant_id: str | None
    merchant_category: str | None
    provider: str | None
    state: str | None
    risk_level: list[str] | None
    data_source: list[str] | None
    model: str | None
    company_id: str | None = None

    def to_scope_dict(self) -> dict[str, Any]:
        active: dict[str, Any] = {}
        if self.company_id:
            active["company_id"] = self.company_id
        if self.payment_method:
            active["payment_method"] = self.payment_method
        if self.status:
            active["status"] = self.status
        if self.merchant_id:
            active["merchant_id"] = self.merchant_id
        if self.merchant_category:
            active["merchant_category"] = self.merchant_category
        if self.provider:
            active["provider"] = self.provider
        if self.state:
            active["state"] = self.state
        if self.risk_level:
            active["risk_level"] = self.risk_level
        if self.data_source:
            active["data_source"] = self.data_source
        if self.model:
            active["model"] = self.model
        return {
            "range": self.range_key,
            "date_from": to_iso_z(self.start_utc),
            "date_to": to_iso_z(self.end_utc),
            "filters": active,
        }


def _validate_enum_list(values: list[str] | None, enum_cls: type, field_name: str, extra: set[str] | None = None) -> list[str] | None:
    if not values:
        return None
    allowed = {e.value for e in enum_cls}
    if extra:
        allowed |= extra
    cleaned: list[str] = []
    for raw in values:
        for part in str(raw).split(","):
            item = part.strip()
            if not item:
                continue
            if item not in allowed:
                raise ValidationAppError(
                    f"Unsupported {field_name} value '{item}'.",
                    [{"field": field_name, "message": f"Allowed: {sorted(allowed)}"}],
                )
            cleaned.append(item)
    return cleaned or None


def get_common_filters(
    range_param: str | None = Query(default=None, alias="range"),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    month: str | None = Query(default=None),
    payment_method: list[str] | None = Query(default=None),
    status: list[str] | None = Query(default=None),
    merchant_id: str | None = Query(default=None),
    merchant_category: str | None = Query(default=None),
    provider: str | None = Query(default=None),
    state: str | None = Query(default=None),
    risk_level: list[str] | None = Query(default=None),
    data_source: list[str] | None = Query(default=None),
    model: str | None = Query(default=None),
    scope: TenantScope = Depends(get_tenant_scope),
    db: Database = Depends(get_db),
) -> CommonFilters:
    settings_doc = ensure_default_settings(db)
    default_range = settings_doc.get("display", {}).get("default_range", "30d")
    effective_range = (range_param or default_range or "30d").strip().lower()
    if month:
        if not __import__("re").fullmatch(r"\d{4}-\d{2}", month):
            raise ValidationAppError("month must be YYYY-MM.", [{"field": "month", "message": "Format YYYY-MM"}])
        effective_range = "month"
        date_from = month
    if effective_range not in VALID_RANGES:
        raise ValidationAppError(
            f"Unsupported range '{effective_range}'.",
            [{"field": "range", "message": f"Allowed: {sorted(VALID_RANGES)}"}],
        )

    if effective_range == "custom" and not (date_from and date_to):
        raise ValidationAppError(
            "date_from and date_to are required when range=custom.",
            [{"field": "date_from", "message": "Required for custom range"}],
        )

    try:
        start_utc, end_utc, prev_start_utc, prev_end_utc = parse_ist_date_bounds(
            date_from,
            date_to,
            range_key="month" if effective_range == "month" else ("custom" if (date_from or date_to) else effective_range),
        )
    except ValueError as exc:
        raise ValidationAppError(str(exc), [{"field": "date_from", "message": str(exc)}]) from exc

    methods = _validate_enum_list(payment_method, PaymentMethod, "payment_method")
    statuses = _validate_enum_list(status, TransactionStatus, "status")
    risks = _validate_enum_list(risk_level, RiskLevel, "risk_level", extra={"UNSCORED"})
    sources = _validate_enum_list(data_source, DataSource, "data_source")

    if merchant_category is not None and merchant_category.strip():
        allowed_cats = {c.value for c in MerchantCategory}
        if merchant_category.strip() not in allowed_cats:
            raise ValidationAppError(
                f"Unsupported merchant_category '{merchant_category}'.",
                [{"field": "merchant_category", "message": f"Allowed: {sorted(allowed_cats)}"}],
            )
        merchant_category = merchant_category.strip()
    else:
        merchant_category = None

    return CommonFilters(
        range_key="custom" if (date_from or date_to) else effective_range,
        date_from=date_from,
        date_to=date_to,
        start_utc=start_utc,
        end_utc=end_utc,
        prev_start_utc=prev_start_utc,
        prev_end_utc=prev_end_utc,
        payment_method=methods,
        status=statuses,
        merchant_id=merchant_id.strip() if merchant_id and merchant_id.strip() else None,
        merchant_category=merchant_category,
        provider=provider.strip() if provider and provider.strip() else None,
        state=state.strip() if state and state.strip() else None,
        risk_level=risks,
        data_source=sources,
        model=model.strip() if model and model.strip() else None,
        company_id=scope.company_id,
    )


def get_date_range_filters(
    range_param: str | None = Query(default=None, alias="range"),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    scope: TenantScope = Depends(get_tenant_scope),
    db: Database = Depends(get_db),
) -> CommonFilters:
    return get_common_filters(
        range_param=range_param,
        date_from=date_from,
        date_to=date_to,
        month=None,
        payment_method=None,
        status=None,
        merchant_id=None,
        merchant_category=None,
        provider=None,
        state=None,
        risk_level=None,
        data_source=None,
        model=None,
        scope=scope,
        db=db,
    )


def build_risk_band_condition(risk_levels: list[str], risk_cfg: dict[str, Any]) -> dict[str, Any]:
    medium_min = int(risk_cfg.get("medium_min", 40))
    high_min = int(risk_cfg.get("high_min", 70))
    critical_min = int(risk_cfg.get("critical_min", 90))
    or_clauses: list[dict[str, Any]] = []
    for level in risk_levels:
        if level == "UNSCORED":
            or_clauses.append({"latest_prediction": None})
            or_clauses.append({"latest_prediction.risk_score": None})
        elif level == RiskLevel.LOW.value:
            or_clauses.append({"latest_prediction.risk_score": {"$gte": 0, "$lt": medium_min}})
        elif level == RiskLevel.MEDIUM.value:
            or_clauses.append({"latest_prediction.risk_score": {"$gte": medium_min, "$lt": high_min}})
        elif level == RiskLevel.HIGH.value:
            or_clauses.append({"latest_prediction.risk_score": {"$gte": high_min, "$lt": critical_min}})
        elif level == RiskLevel.CRITICAL.value:
            or_clauses.append({"latest_prediction.risk_score": {"$gte": critical_min}})
    if len(or_clauses) == 1:
        return or_clauses[0]
    return {"$or": or_clauses}


def build_transaction_match(
    filters: CommonFilters,
    settings_doc: dict[str, Any],
    *,
    include_time: bool = True,
    prev_period: bool = False,
) -> dict[str, Any]:
    clauses: list[dict[str, Any]] = []
    if filters.company_id:
        clauses.append({"company_id": filters.company_id})
    if include_time:
        start = filters.prev_start_utc if prev_period else filters.start_utc
        end = filters.prev_end_utc if prev_period else filters.end_utc
        clauses.append({"transaction_time": {"$gte": start, "$lte": end}})
    if filters.payment_method:
        clauses.append({"payment_method": {"$in": filters.payment_method}})
    if filters.status:
        clauses.append({"transaction_status": {"$in": filters.status}})
    if filters.merchant_id:
        clauses.append({"merchant_id": filters.merchant_id})
    if filters.merchant_category:
        clauses.append({"merchant_category": filters.merchant_category})
    if filters.provider:
        clauses.append({"provider_name": filters.provider})
    if filters.state:
        clauses.append({"transaction_location.state": filters.state})
    if filters.data_source:
        clauses.append({"data_source": {"$in": filters.data_source}})
    if filters.model:
        clauses.append(
            {
                "$or": [
                    {"latest_prediction.model_name": filters.model},
                    {"latest_prediction.model_id": filters.model},
                ]
            }
        )
    if filters.risk_level:
        clauses.append(build_risk_band_condition(filters.risk_level, settings_doc.get("risk", {})))

    if not clauses:
        return {}
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}
