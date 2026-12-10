"""Server-side pagination and whitelisted sorting helpers (Master Prompt §6.1)."""

from __future__ import annotations

import math
from typing import Any

from app.utils.errors import ValidationAppError


def parse_sort(
    sort_param: str | None,
    whitelist: dict[str, str],
    default: tuple[str, int],
) -> tuple[str, int]:
    """Parse `field:asc|desc` against an allowed whitelist."""
    if not sort_param:
        return default
    if ":" not in sort_param:
        raise ValidationAppError(
            "Invalid sort format. Expected 'field:asc' or 'field:desc'.",
            [{"field": "sort", "message": "Expected 'field:asc' or 'field:desc'"}],
        )
    field, direction = sort_param.split(":", 1)
    field = field.strip()
    direction = direction.strip().lower()
    if field not in whitelist:
        allowed = ", ".join(sorted(whitelist.keys()))
        raise ValidationAppError(
            f"Unsupported sort field '{field}'. Allowed: {allowed}",
            [{"field": "sort", "message": f"Allowed fields: {allowed}"}],
        )
    if direction not in ("asc", "desc"):
        raise ValidationAppError(
            "Sort direction must be 'asc' or 'desc'.",
            [{"field": "sort", "message": "Direction must be 'asc' or 'desc'"}],
        )
    return whitelist[field], 1 if direction == "asc" else -1


def paginated_response(items: list[Any], page: int, page_size: int, total: int) -> dict[str, Any]:
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }
