"""Razorpay gateway adapter."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.schemas.enums import PaymentMethod, TransactionStatus


class RazorpayAdapter:
    name = "Razorpay"

    def _client(self, credentials: dict[str, str]) -> Any:
        try:
            import razorpay
        except ImportError as exc:
            raise RuntimeError("Razorpay SDK is not installed.") from exc
        return razorpay.Client(auth=(credentials["key_id"], credentials["key_secret"]))

    def verify(self, credentials: dict[str, str]) -> dict[str, Any]:
        client = self._client(credentials)
        recent = client.payment.all({"from": 0, "to": int(datetime.now(timezone.utc).timestamp()), "count": 1, "skip": 0})
        items = recent.get("items") if isinstance(recent, dict) else []
        return {"recent_count": len(items), "gateway": self.name}

    def fetch_since(self, credentials: dict[str, str], since: int, until: int) -> list[dict[str, Any]]:
        client = self._client(credentials)
        items: list[dict[str, Any]] = []
        skip = 0
        while True:
            page = client.payment.all({"from": since, "to": until, "count": 100, "skip": skip})
            batch = page.get("items", []) if isinstance(page, dict) else []
            items.extend(batch)
            if len(batch) < 100:
                break
            skip += 100
            if skip >= 10000:
                break
        return items

    def to_transaction(self, raw: dict[str, Any], company_id: str, company_name: str) -> dict[str, Any] | None:
        currency = str(raw.get("currency") or "").upper()
        if currency != "INR":
            return None
        status_map = {
            "captured": TransactionStatus.SUCCESS.value,
            "failed": TransactionStatus.FAILED.value,
            "created": TransactionStatus.PENDING.value,
            "authorized": TransactionStatus.PENDING.value,
            "refunded": TransactionStatus.SUCCESS.value,
        }
        status = status_map.get(str(raw.get("status") or "").lower())
        if status is None:
            return None
        method_raw = str(raw.get("method") or "").lower()
        method_map = {
            "upi": PaymentMethod.UPI.value,
            "card": PaymentMethod.CREDIT_CARD.value,
            "wallet": PaymentMethod.WALLET.value,
            "netbanking": PaymentMethod.NET_BANKING.value,
        }
        raw_time = raw.get("created_at")
        try:
            transaction_time = datetime.fromtimestamp(int(raw_time), tz=timezone.utc)
        except Exception:
            transaction_time = datetime.now(timezone.utc)
        return {
            "company_id": company_id,
            "transaction_id": f"TXN-GW-{str(raw.get('id') or '')[-12:]}",
            "external_id": str(raw.get("id") or ""),
            "customer_id": f"CUST-GW-{str(raw.get('id') or '')[-8:]}",
            "merchant_name": company_name,
            "merchant_category": "E-Commerce",
            "transaction_amount": round(float(raw.get("amount") or 0) / 100.0, 2),
            "currency": "INR",
            "transaction_time": transaction_time,
            "payment_method": method_map.get(method_raw, PaymentMethod.UPI.value),
            "provider_name": self.name,
            "transaction_status": status,
            "failure_reason": str(raw.get("error_code") or "UNSPECIFIED")[:64] if status == "FAILED" else None,
            "data_source": "gateway_sync",
        }
