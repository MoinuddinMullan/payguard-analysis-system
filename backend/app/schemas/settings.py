"""Settings and audit log Pydantic schemas (Master Prompt §6.7–6.8)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RiskSettingsUpdate(BaseModel):
    medium_min: int | None = None
    high_min: int | None = None
    critical_min: int | None = None
    anomaly_alerts_enabled: bool | None = None
    anomaly_alert_percentile: float | None = None


class CasesSettingsUpdate(BaseModel):
    auto_create_min_severity: str | None = None
    auto_close_after_disposition: bool | None = None


class FailureSpikeUpdate(BaseModel):
    window_minutes: int | None = None
    rate_threshold_pct: float | None = None
    min_volume: int | None = None
    cooldown_minutes: int | None = None


class ElevatedFailureUpdate(BaseModel):
    min_volume: int | None = None
    delta_pp: float | None = None


class UnusualBehaviourUpdate(BaseModel):
    max_devices: int | None = None
    velocity_count: int | None = None
    velocity_window_min: int | None = None
    amount_multiple: float | None = None


class HeatmapUpdate(BaseModel):
    min_cell_volume: int | None = None


class ReportsSettingsUpdate(BaseModel):
    retry_recovery_rate: float | None = None
    recoverable_reasons: list[str] | None = None


class DisplaySettingsUpdate(BaseModel):
    default_range: str | None = None


class KpiTargetsUpdate(BaseModel):
    success_rate_pct: float | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    notification_prefs: dict[str, bool] | None = None


class SettingsPatchRequest(BaseModel):
    profile: ProfileUpdate | None = None
    risk: RiskSettingsUpdate | None = None
    cases: CasesSettingsUpdate | None = None
    sla_hours: dict[str, int] | None = None
    failure_spike: FailureSpikeUpdate | None = None
    elevated_failure: ElevatedFailureUpdate | None = None
    unusual_behaviour: UnusualBehaviourUpdate | None = None
    heatmap: HeatmapUpdate | None = None
    reports: ReportsSettingsUpdate | None = None
    display: DisplaySettingsUpdate | None = None
    kpi_targets: KpiTargetsUpdate | None = None


class ApiKeyRotateResponse(BaseModel):
    api_key: str
    prefix: str
    last4: str
    rotated_at: str
    note: str


class AuditLogItem(BaseModel):
    id: str
    actor_user_id: str | None = None
    actor_name: str
    actor_role: str
    action: str
    entity_type: str
    entity_id: str | None = None
    before_summary: dict[str, Any] | None = None
    after_summary: dict[str, Any] | None = None
    ip: str | None = None
    user_agent: str | None = None
    request_id: str | None = None
    created_at: str


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItem]
    page: int
    page_size: int
    total: int
    total_pages: int
