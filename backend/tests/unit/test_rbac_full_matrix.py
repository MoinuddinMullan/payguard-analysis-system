"""Full RBAC enforcement matrix across all PayGuard API route groups (Master Prompt §10 & Appendix B)."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.schemas.enums import Role
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users


def _login_all_roles(client: TestClient, db: Any) -> dict[str, str]:
    ensure_default_settings(db)
    creds = seed_default_users(db)
    tokens: dict[str, str] = {}
    for c in creds:
        res = client.post("/api/auth/login", json={"email": c["email"], "password": c["password"]})
        assert res.status_code == 200, res.text
        tokens[c["role"]] = res.json()["access_token"]
    return tokens


def test_rbac_matrix_all_operational_endpoints(client: TestClient, in_memory_db: Any) -> None:
    tokens = _login_all_roles(client, in_memory_db)

    matrix: list[tuple[str, str, dict[str, Any] | None, dict[str, set[int]]]] = [
        # Meta & health
        ("GET", "/api/meta/filter-options", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        # Transactions & analytics
        ("GET", "/api/transactions", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/transactions/export", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/analytics/overview", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        ("GET", "/api/analytics/failures", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        ("GET", "/api/analytics/merchants", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        ("GET", "/api/analytics/customers", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        # Fraud & scoring
        ("GET", "/api/analytics/fraud", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/fraud/alerts", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/fraud/alerts/export", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("POST", "/api/fraud/predict", {"transaction_id": "TXN-MISSING"}, {"admin": {404}, "fraud_analyst": {404}, "financial_analyst": {403}, "viewer": {403}}),
        # Investigations
        ("GET", "/api/investigations", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("POST", "/api/investigations", {"transaction_id": "TXN-MISSING"}, {"admin": {404}, "fraud_analyst": {404}, "financial_analyst": {403}, "viewer": {403}}),
        # ML Model Lab
        ("GET", "/api/models", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/models/active", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/models/datasets", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/models/experiments", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/models/compare", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("POST", "/api/models/train", {"dataset": "synthetic_demo", "models": ["Logistic Regression"]}, {"admin": {422, 202}, "fraud_analyst": {422, 202}, "financial_analyst": {403}, "viewer": {403}}),
        ("POST", "/api/models/MDL-9999/deploy", {"note": "test"}, {"admin": {404}, "fraud_analyst": {403}, "financial_analyst": {403}, "viewer": {403}}),
        # Monitoring
        ("GET", "/api/monitoring/status", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/monitoring/stream", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("POST", "/api/monitoring/pause", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {403}, "viewer": {403}}),
        ("POST", "/api/monitoring/resume", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {403}, "viewer": {403}}),
        ("POST", "/api/monitoring/speed", {"multiplier": 2}, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {403}, "viewer": {403}}),
        # Reports & notifications
        ("GET", "/api/reports", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        ("POST", "/api/reports", {"report_type": "DAILY_TRANSACTION_SUMMARY"}, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {403}}),
        ("GET", "/api/notifications", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        ("POST", "/api/notifications/read-all", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
    ]

    for method, path, body, expected in matrix:
        for role in (r.value for r in Role):
            headers = {"Authorization": f"Bearer {tokens[role]}"}
            resp = client.request(method, path, headers=headers, json=body)
            assert resp.status_code in expected[role], (
                f"{method} {path} for role={role} returned {resp.status_code}, expected {expected[role]}: {resp.text}"
            )
            # Ensure unauthenticated requests are rejected cleanly
        unauth = client.request(method, path, json=body)
        assert unauth.status_code == 401, f"{method} {path} without auth returned {unauth.status_code}"
