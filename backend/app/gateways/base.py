"""Minimal gateway adapter contract."""

from __future__ import annotations

from typing import Any, Protocol


class GatewayAdapter(Protocol):
    def verify(self, credentials: dict[str, str]) -> dict[str, Any]: ...
    def fetch_since(self, credentials: dict[str, str], since: int, until: int) -> list[dict[str, Any]]: ...
    def to_transaction(self, raw: dict[str, Any], company_id: str, company_name: str) -> dict[str, Any] | None: ...
