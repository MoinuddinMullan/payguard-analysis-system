"""Single source of truth for RBAC permissions (Master Prompt Appendix B)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import Depends

from app.schemas.enums import Role
from app.security.auth import get_current_user
from app.utils.errors import ForbiddenError

ROLE_PERMISSIONS: dict[Role, set[str]] = {
    Role.ADMIN: {
        "transactions:read",
        "transactions:export",
        "transactions:import",
        "analytics:read",
        "customers:read",
        "fraud:read",
        "fraud:predict",
        "cases:read",
        "cases:write",
        "cases:disposition",
        "models:read",
        "models:train",
        "models:deploy",
        "monitoring:read",
        "monitoring:control",
        "reports:read",
        "reports:generate",
        "settings:read",
        "settings:write",
        "profile:write",
        "users:manage",
        "audit:read_all",
        "audit:read_own",
        "notifications:own",
    },
    Role.FRAUD_ANALYST: {
        "transactions:read",
        "transactions:export",
        "analytics:read",
        "customers:read",
        "fraud:read",
        "fraud:predict",
        "cases:read",
        "cases:write",
        "cases:disposition",
        "models:read",
        "models:train",
        "monitoring:read",
        "monitoring:control",
        "reports:read",
        "reports:generate",
        "settings:read",
        "profile:write",
        "audit:read_own",
        "notifications:own",
    },
    Role.FINANCIAL_ANALYST: {
        "transactions:read",
        "transactions:export",
        "analytics:read",
        "customers:read",
        "fraud:read",
        "cases:read",
        "models:read",
        "monitoring:read",
        "reports:read",
        "reports:generate",
        "settings:read",
        "profile:write",
        "audit:read_own",
        "notifications:own",
    },
    Role.VIEWER: {
        "analytics:read",
        "reports:read",
        "settings:read",
        "profile:write",
        "audit:read_own",
        "notifications:own",
    },
}


def get_permissions_for_role(role: Role | str) -> list[str]:
    r = Role(role) if isinstance(role, str) else role
    return sorted(ROLE_PERMISSIONS.get(r, set()))


def has_permission(user: dict[str, Any], permission: str) -> bool:
    role_val = user.get("role")
    try:
        r = Role(role_val)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(r, set())


def require_permission(permission: str) -> Callable[..., dict[str, Any]]:
    def _dep(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if not has_permission(current_user, permission):
            raise ForbiddenError(f"Missing required permission: {permission}")
        return current_user

    _dep._payguard_permissions = (permission,)  # type: ignore[attr-defined]
    return _dep


def require_any_permission(*permissions: str) -> Callable[..., dict[str, Any]]:
    def _dep(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if not any(has_permission(current_user, p) for p in permissions):
            raise ForbiddenError("Insufficient permissions for this action")
        return current_user

    _dep._payguard_permissions = tuple(permissions)  # type: ignore[attr-defined]
    return _dep


def require_authenticated() -> Callable[..., dict[str, Any]]:
    def _dep(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return current_user

    _dep._payguard_permissions = ("authenticated",)  # type: ignore[attr-defined]
    return _dep
