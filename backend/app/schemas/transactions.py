from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TransactionItem(BaseModel):
    id: str
    transaction_id: str
    customer_id: str
    merchant_id: str
    merchant_name: str
    merchant_category: str
    device_id: str
    device_type: str
    transaction_amount: float
    currency: str = "INR"
    transaction_time: str
    payment_method: str
    provider_name: str | None = None
    transaction_status: str
    failure_reason: str | None = None
    transaction_location: dict[str, Any] | None = None
    account_age_days: int | None = None
    previous_transaction_count: int | None = None
    is_fraud: bool | None = None
    label_source: str | None = None
    data_source: str
    latest_prediction: dict[str, Any] | None = None


class TransactionListResponse(BaseModel):
    items: list[TransactionItem]
    page: int
    page_size: int
    total: int
    total_pages: int
