"""Atomic sequential business ID generator using MongoDB counters (Master Prompt §5.5 & D-01)."""

from __future__ import annotations

from pymongo import ReturnDocument
from pymongo.database import Database

# Initial baseline offsets so generated IDs follow D-01 conventions:
# next_id returns baseline + 1 on first call unless pre-seeded.
ID_CONFIG: dict[str, tuple[int, int]] = {
    # prefix: (start_before_first, zero_pad_width)
    "TXN": (984000, 6),
    "CASE": (4000, 4),
    "ALT": (50000, 5),
    "EXP": (1000, 4),
    "MDL": (0, 4),
    "RPT": (0, 4),
    "IMP": (0, 4),
    "NTF": (0, 5),
    "MRC": (100, 3),
    "CUST": (1000, 4),
    "CMP": (0, 4),
}


def format_business_id(prefix: str, seq: int) -> str:
    _, width = ID_CONFIG.get(prefix, (0, 6))
    return f"{prefix}-{seq:0{width}d}"


def _ensure_counter_base(db: Database, prefix: str) -> None:
    base, _ = ID_CONFIG.get(prefix, (0, 6))
    db["counters"].update_one(
        {"_id": prefix},
        {"$setOnInsert": {"seq": base}},
        upsert=True,
    )


def next_id(db: Database, prefix: str) -> str:
    _ensure_counter_base(db, prefix)
    doc = db["counters"].find_one_and_update(
        {"_id": prefix},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return format_business_id(prefix, int(doc["seq"]))


def reserve_id_range(db: Database, prefix: str, count: int) -> list[str]:
    if count <= 0:
        return []
    _ensure_counter_base(db, prefix)
    doc = db["counters"].find_one_and_update(
        {"_id": prefix},
        {"$inc": {"seq": count}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    end_seq = int(doc["seq"])
    start_seq = end_seq - count + 1
    return [format_business_id(prefix, s) for s in range(start_seq, end_seq + 1)]
