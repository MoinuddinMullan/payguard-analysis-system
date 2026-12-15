"""Single source of truth for RBAC permissions (Multi-Company §5)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import Depends

from app.schemas.enums import Role
from app.security.auth import get_current_user
from app.utils.errors import ForbiddenError

_SHARED_TENANT_PERMISSIONS: set[str] = {
    "analytics:read",
    "transactions:read",
    "transactions:export",
    "transactions:import",
    "customers:read",
    "fraud:read",
    "fraud:predict",
    "cases:read",
    "cases:write",
    "cases:disposition",
    "reports:read",
    "reports:generate",
    "monitoring:read",
    "settings:read",
    "profile:write",
    "audit:read_own",
    "notifications:own",
    "connection:manage",
}

ROLE_PERMISSIONS: dict[Role, set[str]] = {
    Role.ADMIN: {
        *_SHARED_TENANT_PERMISSIONS,
        "companies:manage",
        "models:read",
        "models:train",
        "models:deploy",
        "monitoring:control",
        "settings:write",
        "audit:read_all",
    },
    Role.COMPANY: set(_SHARED_TENANT_PERMISSIONS),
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
