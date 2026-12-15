"""Document serialization helpers (ObjectId -> str, datetime -> ISO-8601 Z, NaN -> None)."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from bson import ObjectId

from app.utils.timeutils import to_iso_z


def serialize_value(val: Any) -> Any:
    if isinstance(val, ObjectId):
        return str(val)
    if isinstance(val, datetime):
        return to_iso_z(val)
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    if isinstance(val, dict):
        return {k: serialize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [serialize_value(v) for v in val]
    return val


def serialize_doc(doc: dict[str, Any] | None, *, rename_id: bool = True) -> dict[str, Any] | None:
    if doc is None:
        return None
    out: dict[str, Any] = {}
    for k, v in doc.items():
        if k == "_id" and rename_id:
            out["id"] = str(v)
        else:
            out[k] = serialize_value(v)
    return out
