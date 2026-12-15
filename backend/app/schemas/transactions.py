"""Pydantic schemas for transactions, imports, exports, and ingestion (§6.3)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TransactionItem(BaseModel):
    id: str
    transaction_id: str
    customer_id: str
    merchant_id: str | None = None
    merchant_name: str | None = None
    merchant_category: str | None = None
    device_id: str | None = None
    device_type: str | None = None
    transaction_amount: float
    currency: str = "INR"
    transaction_time: str
    payment_method: str
    provider_name: str | None = None
    transaction_status: str
    failure_reason: str | None = None
    latency_ms: int | None = None
    transaction_location: dict[str, Any] | None = None
    account_age_days: int | None = None
    previous_transaction_count: int | None = None
    is_fraud: bool | None = None
    label_source: str | None = None
    status_before_flag: str | None = None
    data_source: str
    latest_prediction: dict[str, Any] | None = None


class TransactionListResponse(BaseModel):
    items: list[TransactionItem]
    page: int
    page_size: int
    total: int
    total_pages: int
    status_counts: dict[str, int] = Field(default_factory=dict)
    scope: dict[str, Any] = Field(default_factory=dict)


class TransactionDetailResponse(BaseModel):
    transaction: dict[str, Any]
    timeline: list[dict[str, Any]]
    predictions: list[dict[str, Any]]
    alert: dict[str, Any] | None = None
    case: dict[str, Any] | None = None


class UploadQueuedResponse(BaseModel):
    batch_id: str
    status: str
    filename: str


class IngestTransactionRequest(BaseModel):
    transaction_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._:-]{1,64}$")
    customer_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._:-]{1,64}$")
    merchant_id: str | None = Field(default=None, max_length=64)
    merchant_name: str | None = Field(default=None, max_length=120)
    merchant_category: str | None = Field(default=None, max_length=64)
    device_id: str | None = Field(default=None, max_length=64)
    device_type: str | None = Field(default=None, max_length=32)
    transaction_amount: float = Field(ge=0.0, le=10_000_000.0)
    currency: str = Field(default="INR", pattern=r"^INR$")
    transaction_time: str
    payment_method: str
    provider_name: str | None = Field(default=None, max_length=120)
    transaction_status: str
    failure_reason: str | None = Field(default=None, max_length=64)
    latency_ms: int | None = Field(default=None, ge=0, le=120000)
    state: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=64)
    account_age_days: int | None = Field(default=None, ge=0)
    previous_transaction_count: int | None = Field(default=None, ge=0)
    is_fraud: bool | None = None
