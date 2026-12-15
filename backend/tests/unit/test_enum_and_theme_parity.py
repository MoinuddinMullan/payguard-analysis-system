"""Verify backend enum definitions match frontend constants.js and Stitch palette tokens."""

from __future__ import annotations

import re
from pathlib import Path

from app.schemas.enums import (
    AlertSource,
    AlertStatus,
    CaseStatus,
    DataSource,
    DeviceType,
    Disposition,
    FailureReason,
    LabelSource,
    MerchantCategory,
    NotificationCategory,
    PaymentMethod,
    Priority,
    ReportType,
    RiskLevel,
    Role,
    Severity,
    TransactionStatus,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def _extract_js_array(js_text: str, const_name: str) -> list[str]:
    m = re.search(rf"export const {const_name}\s*=\s*\[(.*?)\]", js_text, re.S)
    assert m, f"Missing {const_name} in constants.js"
    return re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))


def test_frontend_constants_match_backend_enums() -> None:
    constants_js = (REPO_ROOT / "frontend" / "src" / "utils" / "constants.js").read_text(encoding="utf-8")
    pairs = [
        ("ROLES", Role),
        ("PAYMENT_METHODS", PaymentMethod),
        ("TRANSACTION_STATUSES", TransactionStatus),
        ("FAILURE_REASONS", FailureReason),
        ("MERCHANT_CATEGORIES", MerchantCategory),
        ("DEVICE_TYPES", DeviceType),
        ("DATA_SOURCES", DataSource),
        ("LABEL_SOURCES", LabelSource),
        ("RISK_LEVELS", RiskLevel),
        ("ALERT_SOURCES", AlertSource),
        ("CASE_STATUSES", CaseStatus),
        ("CASE_STATUSES", AlertStatus),
        ("PRIORITIES", Priority),
        ("DISPOSITIONS", Disposition),
        ("NOTIFICATION_CATEGORIES", NotificationCategory),
        ("SEVERITIES", Severity),
    ]
    for js_name, py_enum in pairs:
        js_vals = _extract_js_array(constants_js, js_name)
        py_vals = [e.value for e in py_enum]
        assert js_vals == py_vals, f"Enum mismatch for {js_name}: {js_vals} != {py_vals}"

    report_vals = re.findall(r"value:\s*'([A-Z_]+)'", constants_js.split("REPORT_TYPES")[1].split("]")[0])
    assert report_vals == [r.value for r in ReportType]


def test_tailwind_config_matches_stitch_color_tokens() -> None:
    stitch_html = (REPO_ROOT / "design-reference" / "stitch" / "payment_intelligence_overview.html").read_text(encoding="utf-8")
    tailwind_js = (REPO_ROOT / "frontend" / "tailwind.config.js").read_text(encoding="utf-8")
    for token_hex in ("#243B3A", "#78A69A", "#F4F6F3", "#FFFFFF", "#F9FAF8", "#D98E89", "#E6C99A", "#A9C4D0"):
        assert token_hex in stitch_html or token_hex.lower() in stitch_html.lower()
        assert token_hex.lower() in tailwind_js.lower(), f"Missing Stitch color {token_hex} in tailwind.config.js"
