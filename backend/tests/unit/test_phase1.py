"""Phase 1 comprehensive unit and FastAPI contract tests (Master Prompt §9 Phase 1 Gate)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.database.indexes import COLLECTION_INDEXES
from app.database.validators import COLLECTION_VALIDATORS
from app.main import create_app
from app.schemas.enums import Role
from app.security.auth import verify_password_hashing_works
from app.security.permissions import ROLE_PERMISSIONS
from app.services.audit_service import FORBIDDEN_AUDIT_KEY_RE, mask_email
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users
from app.utils.ids import next_id, reserve_id_range
from app.utils.logging import SecretRedactionFilter, redact_value


def _seed_and_login(client: TestClient, db: Any) -> dict[str, str]:
    ensure_default_settings(db)
    creds = seed_default_users(db)
    tokens: dict[str, str] = {}
    for c in creds:
        res = client.post("/api/auth/login", json={"email": c["email"], "password": c["password"]})
        assert res.status_code == 200, res.text
        tokens[c["role"]] = res.json()["access_token"]
    return tokens


def test_hashing_self_test() -> None:
    verify_password_hashing_works()


def test_schema_and_index_coverage() -> None:
    expected_collections = {
        "users",
        "transactions",
        "fraud_predictions",
        "fraud_alerts",
        "investigation_cases",
        "model_metrics",
        "notifications",
        "reports",
        "audit_logs",
        "app_settings",
        "merchants",
        "import_batches",
        "model_registry",
        "experiments",
        "revoked_tokens",
        "counters",
    }
    assert set(COLLECTION_VALIDATORS.keys()) == expected_collections
    assert "transactions" in COLLECTION_INDEXES
    assert any(s.expire_after_seconds == 0 for s in COLLECTION_INDEXES["revoked_tokens"])


def test_every_api_route_declares_access_policy() -> None:
    app = create_app()
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        if not route.path.startswith("/api"):
            continue
        declared = []
        for dep in route.dependant.dependencies:
            perms = getattr(dep.call, "_payguard_permissions", None)
            if perms:
                declared.extend(perms)
        assert declared, f"Route {route.methods} {route.path} does not declare a permission or public marker!"


def test_login_generic_errors_logout_revocation_and_deactivation(client: TestClient, in_memory_db: Any) -> None:
    tokens = _seed_and_login(client, in_memory_db)

    # Unknown email, wrong password, inactive user must return identical generic 401 message
    r_unknown = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "SomePassword123"})
    r_wrong = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "WrongPassword123"})
    assert r_unknown.status_code == 401
    assert r_wrong.status_code == 401
    assert r_unknown.json()["error"]["message"] == "Invalid email or password."
    assert r_wrong.json()["error"]["message"] == "Invalid email or password."

    # Check /auth/me works
    admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}
    me = client.get("/api/auth/me", headers=admin_headers)
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "admin"
    assert "users:manage" in me.json()["permissions"]

    # Logout revokes token jti
    out = client.post("/api/auth/logout", headers=admin_headers)
    assert out.status_code == 204
    me_after = client.get("/api/auth/me", headers=admin_headers)
    assert me_after.status_code == 401
    assert me_after.json()["error"]["code"] == "UNAUTHENTICATED"

    # Deactivated user rejected immediately even with valid unexpired token
    viewer_headers = {"Authorization": f"Bearer {tokens['viewer']}"}
    assert client.get("/api/auth/me", headers=viewer_headers).status_code == 200
    in_memory_db["users"].update_one({"email": "viewer@example.com"}, {"$set": {"is_active": False}})
    assert client.get("/api/auth/me", headers=viewer_headers).status_code == 401


def test_login_rate_limit(client: TestClient, in_memory_db: Any) -> None:
    _seed_and_login(client, in_memory_db)
    for _ in range(5):
        r = client.post("/api/auth/login", json={"email": "victim@example.com", "password": "BadPassword1"})
        assert r.status_code == 401
    r_limited = client.post("/api/auth/login", json={"email": "victim@example.com", "password": "BadPassword1"})
    assert r_limited.status_code == 429
    assert r_limited.json()["error"]["code"] == "RATE_LIMITED"
    assert "Retry-After" in r_limited.headers


def test_rbac_denial_matrix_phase1_routes(client: TestClient, in_memory_db: Any) -> None:
    tokens = _seed_and_login(client, in_memory_db)

    # Create a target user to test PATCH /users/{id} cleanly
    admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}
    created = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "full_name": "Temp Analyst",
            "email": "temp.analyst@example.com",
            "role": "financial_analyst",
            "temporary_password": "TempPassword!1",
        },
    )
    assert created.status_code == 201
    temp_user_id = created.json()["id"]

    matrix: list[tuple[str, str, dict[str, Any] | None, dict[str, set[int]]]] = [
        ("GET", "/api/users", None, {"admin": {200}, "fraud_analyst": {403}, "financial_analyst": {403}, "viewer": {403}}),
        ("POST", "/api/users", {"full_name": "User X", "email": "x@example.com", "role": "viewer", "temporary_password": "Password123"}, {"admin": {201}, "fraud_analyst": {403}, "financial_analyst": {403}, "viewer": {403}}),
        ("PATCH", f"/api/users/{temp_user_id}", {"full_name": "Updated Temp"}, {"admin": {200}, "fraud_analyst": {403}, "financial_analyst": {403}, "viewer": {403}}),
        ("GET", "/api/settings", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        ("PATCH", "/api/settings", {"risk": {"medium_min": 35, "high_min": 70, "critical_min": 90}}, {"admin": {200}, "fraud_analyst": {403}, "financial_analyst": {403}, "viewer": {403}}),
        ("PATCH", "/api/settings", {"profile": {"full_name": "Self Edited"}}, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
        ("POST", "/api/settings/api-key/rotate", None, {"admin": {200}, "fraud_analyst": {403}, "financial_analyst": {403}, "viewer": {403}}),
        ("GET", "/api/audit-logs", None, {"admin": {200}, "fraud_analyst": {200}, "financial_analyst": {200}, "viewer": {200}}),
    ]

    for method, path, body, expected in matrix:
        for role in (r.value for r in Role):
            headers = {"Authorization": f"Bearer {tokens[role]}"}
            resp = client.request(method, path, headers=headers, json=body)
            assert resp.status_code in expected[role], (
                f"{method} {path} for {role} returned {resp.status_code}, expected {expected[role]}: {resp.text}"
            )


def test_must_change_password_and_last_admin_protection(client: TestClient, in_memory_db: Any) -> None:
    tokens = _seed_and_login(client, in_memory_db)
    admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}

    # Find admin user id
    me = client.get("/api/auth/me", headers=admin_headers).json()["user"]
    admin_id = me["id"]

    # Last admin cannot be deactivated or demoted
    res_deact = client.patch(f"/api/users/{admin_id}", headers=admin_headers, json={"is_active": False})
    assert res_deact.status_code == 409
    assert res_deact.json()["error"]["code"] == "CONFLICT"

    res_demote = client.patch(f"/api/users/{admin_id}", headers=admin_headers, json={"role": "viewer"})
    assert res_demote.status_code == 409

    # Create user with must_change_password=True
    res_create = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "full_name": "New Hire",
            "email": "newhire@example.com",
            "role": "viewer",
            "temporary_password": "TempPass!2026",
            "must_change_password": True,
        },
    )
    assert res_create.status_code == 201

    login_res = client.post(
        "/api/auth/login", json={"email": "newhire@example.com", "password": "TempPass!2026"}
    )
    assert login_res.status_code == 200
    hire_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Restricted from /api/settings until password changed
    assert client.get("/api/settings", headers=hire_headers).status_code == 403
    assert client.get("/api/auth/me", headers=hire_headers).status_code == 200

    # Change password
    chg = client.post(
        "/api/auth/change-password",
        headers=hire_headers,
        json={"current_password": "TempPass!2026", "new_password": "MyNewSecurePass!99"},
    )
    assert chg.status_code == 200
    assert chg.json()["must_change_password"] is False
    assert client.get("/api/settings", headers=hire_headers).status_code == 200


def test_settings_validation_api_key_and_audit_privacy(client: TestClient, in_memory_db: Any) -> None:
    tokens = _seed_and_login(client, in_memory_db)
    admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}
    viewer_headers = {"Authorization": f"Bearer {tokens['viewer']}"}

    # Invalid threshold ordering -> 422 with field details
    bad = client.patch(
        "/api/settings",
        headers=admin_headers,
        json={"risk": {"medium_min": 80, "high_min": 70, "critical_min": 90}},
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"
    assert bad.json()["error"]["details"]

    # Rotate API key -> returns plaintext once; never in GET /settings or audit logs
    rot = client.post("/api/settings/api-key/rotate", headers=admin_headers)
    assert rot.status_code == 200
    raw_key = rot.json()["api_key"]
    assert raw_key.startswith("pg_demo_")

    get_admin = client.get("/api/settings", headers=admin_headers).json()
    assert raw_key not in str(get_admin)
    assert "hash" not in get_admin["global_settings"]["api_key"]
    assert get_admin["global_settings"]["api_key"]["last4"] == raw_key[-4:]

    get_viewer = client.get("/api/settings", headers=viewer_headers).json()
    assert "api_key" not in get_viewer["global_settings"]

    # Audit logs: admin sees all; viewer sees only own; no secret keys or raw keys in logs
    logs_admin = client.get("/api/audit-logs", headers=admin_headers).json()
    assert logs_admin["total"] >= 4
    for entry in logs_admin["items"]:
        assert raw_key not in str(entry)
        for container in (entry.get("before_summary") or {}, entry.get("after_summary") or {}):
            for k in container:
                assert not FORBIDDEN_AUDIT_KEY_RE.search(k)

    logs_viewer = client.get("/api/audit-logs", headers=viewer_headers).json()
    viewer_me = client.get("/api/auth/me", headers=viewer_headers).json()["user"]
    assert all(item["actor_user_id"] == viewer_me["id"] for item in logs_viewer["items"])


def test_error_shapes_headers_and_cors(client: TestClient, in_memory_db: Any) -> None:
    tokens = _seed_and_login(client, in_memory_db)
    admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}

    # 401
    r401 = client.get("/api/settings")
    # 403
    r403 = client.get("/api/users", headers={"Authorization": f"Bearer {tokens['viewer']}"})
    # 404
    r404 = client.patch("/api/users/nonexistent-id", headers=admin_headers, json={"full_name": "Abc"})
    # 422
    r422 = client.post("/api/auth/login", json={"email": "x"})

    for resp, code in ((r401, "UNAUTHENTICATED"), (r403, "FORBIDDEN"), (r404, "NOT_FOUND"), (r422, "VALIDATION_ERROR")):
        body = resp.json()
        assert "error" in body
        assert body["error"]["code"] == code
        assert "request_id" in body["error"]
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Referrer-Policy") == "no-referrer"
        assert resp.headers.get("X-Request-ID")

    # Foreign CORS origin is not echoed
    cors_res = client.options(
        "/api/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert cors_res.headers.get("access-control-allow-origin") != "https://evil.example"


def test_ids_mask_email_and_log_redaction(in_memory_db: Any) -> None:
    assert next_id(in_memory_db, "CASE") == "CASE-4001"
    assert next_id(in_memory_db, "CASE") == "CASE-4002"
    assert next_id(in_memory_db, "ALT") == "ALT-50001"
    txns = reserve_id_range(in_memory_db, "TXN", 3)
    assert txns == ["TXN-984001", "TXN-984002", "TXN-984003"]

    assert mask_email("alex.morgan@example.com") == "al***@example.com"

    redacted = redact_value(
        {
            "password": "secret",
            "api_key": "pg_demo_123",
            "nested": "connect mongodb+srv://user:pass@cluster.mongodb.net/db Bearer abc.def.ghi",
        }
    )
    assert redacted["password"] == "[REDACTED]"
    assert redacted["api_key"] == "[REDACTED]"
    assert "user:pass" not in redacted["nested"]
    assert "abc.def.ghi" not in redacted["nested"]

    flt = SecretRedactionFilter()
    rec = logging.LogRecord("test", logging.INFO, "x.py", 1, "uri=mongodb+srv://u:p@host/db", None, None)
    assert flt.filter(rec)
    assert "u:p" not in rec.msg
    assert set(ROLE_PERMISSIONS.keys()) == {Role.ADMIN, Role.FRAUD_ANALYST, Role.FINANCIAL_ANALYST, Role.VIEWER}
