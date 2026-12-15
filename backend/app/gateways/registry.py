"""Gateway adapter registry."""

from __future__ import annotations

from app.gateways.razorpay import RazorpayAdapter

GATEWAY_REGISTRY = {
    "razorpay": RazorpayAdapter(),
}
