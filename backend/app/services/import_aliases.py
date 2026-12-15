"""CSV header and status aliases for company imports."""

HEADER_ALIASES = {
    "payment date": "transaction_time",
    "payment_time": "transaction_time",
    "paid_at": "transaction_time",
    "date": "transaction_time",
    "value": "transaction_amount",
    "amount_inr": "transaction_amount",
    "state": "transaction_status",
    "order_id": "transaction_id",
    "payment_id": "transaction_id",
}

STATUS_ALIASES = {
    "success": "SUCCESS",
    "paid": "SUCCESS",
    "completed": "SUCCESS",
    "went through": "SUCCESS",
    "failed": "FAILED",
    "declined": "FAILED",
    "pending": "PENDING",
    "in progress": "PENDING",
    "authorized": "PENDING",
}
