"""Pytest fixtures and strict MONGODB_TEST_DATABASE guard (Master Prompt §3.4 & §10)."""

from __future__ import annotations

import copy
import re
from collections.abc import Iterator
from typing import Any

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.config import get_settings
from app.database.indexes import COLLECTION_INDEXES, ensure_collections_and_indexes
from app.database.mongodb import get_db, set_db_override
from app.main import create_app
from app.security.rate_limit import rate_limiter


def pytest_configure(config: pytest.Config) -> None:
    """Abort immediately if MONGODB_TEST_DATABASE does not end with _test."""
    settings = get_settings()
    test_db = settings.MONGODB_TEST_DATABASE
    if not test_db or not test_db.endswith("_test"):
        pytest.exit(
            f"SAFETY ABORT: MONGODB_TEST_DATABASE={test_db!r} must end with '_test'.",
            returncode=2,
        )


def _match_filter(doc: dict[str, Any], filt: dict[str, Any]) -> bool:
    for k, cond in filt.items():
        if k == "$and":
            if not all(_match_filter(doc, sub) for sub in cond):
                return False
            continue
        if k == "$or":
            if not any(_match_filter(doc, sub) for sub in cond):
                return False
            continue
        val = doc
        for part in k.split("."):
            if isinstance(val, dict) and part in val:
                val = val[part]
            else:
                val = None
                break
        if isinstance(cond, dict):
            for op, operand in cond.items():
                if op == "$in":
                    if val not in operand:
                        return False
                elif op == "$nin":
                    if val in operand:
                        return False
                elif op == "$gte":
                    if val is None or val < operand:
                        return False
                elif op == "$gt":
                    if val is None or val <= operand:
                        return False
                elif op == "$lte":
                    if val is None or val > operand:
                        return False
                elif op == "$lt":
                    if val is None or val >= operand:
                        return False
                elif op == "$ne":
                    if val == operand:
                        return False
                elif op == "$regex":
                    flags = re.IGNORECASE if "i" in cond.get("$options", "") else 0
                    if val is None or not re.search(operand, str(val), flags):
                        return False
                elif op == "$options":
                    continue
                elif op == "$exists":
                    exists = val is not None
                    if bool(operand) != exists:
                        return False
        else:
            if val != cond:
                return False
    return True


def _apply_update(doc: dict[str, Any], update: dict[str, Any], *, is_insert: bool = False) -> None:
    if "$set" in update:
        for k, v in update["$set"].items():
            parts = k.split(".")
            cur = doc
            for p in parts[:-1]:
                cur = cur.setdefault(p, {})
            cur[parts[-1]] = copy.deepcopy(v)
    if "$setOnInsert" in update and is_insert:
        for k, v in update["$setOnInsert"].items():
            doc.setdefault(k, copy.deepcopy(v))
    if "$inc" in update:
        for k, v in update["$inc"].items():
            doc[k] = doc.get(k, 0) + v
    if "$push" in update:
        for k, v in update["$push"].items():
            doc.setdefault(k, []).append(copy.deepcopy(v))


def _get_nested(doc: dict[str, Any], path: str) -> Any:
    val: Any = doc
    for part in path.split("."):
        if isinstance(val, dict) and part in val:
            val = val[part]
        else:
            return None
    return val


def _eval_expr(doc: dict[str, Any], expr: Any) -> Any:
    if isinstance(expr, str):
        if expr.startswith("$"):
            return _get_nested(doc, expr[1:])
        return expr
    if isinstance(expr, (int, float, bool)) or expr is None:
        return expr
    if isinstance(expr, dict):
        if "$cond" in expr:
            cond_spec = expr["$cond"]
            if isinstance(cond_spec, list) and len(cond_spec) == 3:
                cond_val = _eval_expr(doc, cond_spec[0])
                return _eval_expr(doc, cond_spec[1] if cond_val else cond_spec[2])
        if "$eq" in expr:
            a, b = expr["$eq"]
            return _eval_expr(doc, a) == _eval_expr(doc, b)
        if "$ne" in expr:
            a, b = expr["$ne"]
            return _eval_expr(doc, a) != _eval_expr(doc, b)
        if "$gte" in expr:
            a, b = expr["$gte"]
            va, vb = _eval_expr(doc, a), _eval_expr(doc, b)
            return va is not None and vb is not None and va >= vb
        if "$in" in expr:
            val_expr, arr = expr["$in"]
            v = _eval_expr(doc, val_expr)
            arr_v = _eval_expr(doc, arr)
            return v in (arr_v or [])
        if "$dateToString" in expr:
            spec = expr["$dateToString"]
            dt = _eval_expr(doc, spec["date"])
            if dt is None:
                return None
            from datetime import timezone as _tz
            from zoneinfo import ZoneInfo as _ZI

            tz = _ZI(spec.get("timezone", "UTC"))
            if getattr(dt, "tzinfo", None) is None:
                dt = dt.replace(tzinfo=_tz.utc)
            local = dt.astimezone(tz)
            fmt = spec["format"]
            return local.strftime(fmt)
        return {k: _eval_expr(doc, v) for k, v in expr.items()}
    if isinstance(expr, list):
        return [_eval_expr(doc, x) for x in expr]
    return expr


class _InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key_or_list: str | list[tuple[str, int]], direction: int = ASCENDING) -> _InMemoryCursor:
        if isinstance(key_or_list, str):
            specs = [(key_or_list, direction)]
        else:
            specs = list(key_or_list)
        for field, dir_val in reversed(specs):
            self._docs.sort(
                key=lambda d: (_get_nested(d, field) is None, _get_nested(d, field) or 0),
                reverse=(dir_val == DESCENDING),
            )
        return self

    def skip(self, n: int) -> _InMemoryCursor:
        self._docs = self._docs[n:]
        return self

    def limit(self, n: int) -> _InMemoryCursor:
        if n > 0:
            self._docs = self._docs[:n]
        return self

    def __iter__(self) -> Iterator[dict[str, Any]]:
        for d in self._docs:
            yield copy.deepcopy(d)


class _InsertOneResult:
    def __init__(self, inserted_id: Any) -> None:
        self.inserted_id = inserted_id


class _UpdateResult:
    def __init__(self, matched: int, modified: int, upserted_id: Any = None) -> None:
        self.matched_count = matched
        self.modified_count = modified
        self.upserted_id = upserted_id


class _DeleteResult:
    def __init__(self, deleted: int) -> None:
        self.deleted_count = deleted


_NO_FAST_HIT = object()


class InMemoryCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self._docs: list[dict[str, Any]] = []
        self._unique_fields: list[tuple[str, ...]] = []
        self._unique_maps: list[dict[tuple[Any, ...], dict[str, Any]]] = []
        for spec in COLLECTION_INDEXES.get(name, []):
            if spec.unique:
                fields = tuple(k for k, _ in spec.keys)
                self._unique_fields.append(fields)
                self._unique_maps.append({})

    def _index_doc(self, doc: dict[str, Any]) -> None:
        for idx, fields in enumerate(self._unique_fields):
            vals = tuple(doc.get(f) for f in fields)
            if not any(v is None for v in vals):
                self._unique_maps[idx][vals] = doc

    def _rebuild_unique_maps(self) -> None:
        for m in self._unique_maps:
            m.clear()
        for doc in self._docs:
            self._index_doc(doc)

    def _fast_unique_lookup(self, filt: dict[str, Any]) -> dict[str, Any] | None | object:
        if len(filt) == 1:
            key, val = next(iter(filt.items()))
            if not isinstance(val, (dict, list)) and val is not None:
                for idx, fields in enumerate(self._unique_fields):
                    if fields == (key,):
                        return self._unique_maps[idx].get((val,))
        return _NO_FAST_HIT

    def _check_uniques(self, candidate: dict[str, Any], exclude_id: Any = None) -> None:
        for idx, fields in enumerate(self._unique_fields):
            vals = tuple(candidate.get(f) for f in fields)
            if any(v is None for v in vals):
                continue
            existing = self._unique_maps[idx].get(vals)
            if existing is not None and (exclude_id is None or existing.get("_id") != exclude_id):
                raise DuplicateKeyError(f"Duplicate key on {self.name}.{fields}")

    def insert_one(self, doc: dict[str, Any]) -> _InsertOneResult:
        copy_doc = copy.deepcopy(doc)
        if "_id" not in copy_doc:
            copy_doc["_id"] = ObjectId()
        self._check_uniques(copy_doc)
        self._docs.append(copy_doc)
        self._index_doc(copy_doc)
        return _InsertOneResult(copy_doc["_id"])

    def insert_many(self, docs: list[dict[str, Any]], ordered: bool = True) -> None:
        for d in docs:
            try:
                self.insert_one(d)
            except DuplicateKeyError:
                if ordered:
                    raise

    def find_one(self, filt: dict[str, Any] | None = None, projection: dict[str, int] | None = None) -> dict[str, Any] | None:
        filt = filt or {}
        hit = self._fast_unique_lookup(filt)
        if hit is not _NO_FAST_HIT:
            return copy.deepcopy(hit) if hit is not None else None
        for d in self._docs:
            if _match_filter(d, filt):
                return copy.deepcopy(d)
        return None

    def find(self, filt: dict[str, Any] | None = None, projection: dict[str, int] | None = None) -> _InMemoryCursor:
        filt = filt or {}
        if not filt:
            return _InMemoryCursor(list(self._docs))
        hit = self._fast_unique_lookup(filt)
        if hit is not _NO_FAST_HIT:
            return _InMemoryCursor([hit] if hit is not None else [])
        matched = [d for d in self._docs if _match_filter(d, filt)]
        return _InMemoryCursor(matched)

    def create_indexes(self, models: list[Any]) -> list[str]:
        return [m.document.get("name", f"idx_{i}") for i, m in enumerate(models)]

    def count_documents(self, filt: dict[str, Any] | None = None) -> int:
        filt = filt or {}
        if not filt:
            return len(self._docs)
        hit = self._fast_unique_lookup(filt)
        if hit is not _NO_FAST_HIT:
            return 1 if hit is not None else 0
        return sum(1 for d in self._docs if _match_filter(d, filt))

    def estimated_document_count(self) -> int:
        return len(self._docs)

    def update_one(self, filt: dict[str, Any], update: dict[str, Any], upsert: bool = False) -> _UpdateResult:
        hit = self._fast_unique_lookup(filt)
        if hit is not _NO_FAST_HIT:
            candidates = [hit] if hit is not None else []
        else:
            candidates = self._docs
        for d in candidates:
            if d is not None and _match_filter(d, filt):
                cand = copy.deepcopy(d)
                _apply_update(cand, update, is_insert=False)
                self._check_uniques(cand, exclude_id=d.get("_id"))
                d.clear()
                d.update(cand)
                self._index_doc(d)
                return _UpdateResult(1, 1)
        if upsert:
            new_doc = copy.deepcopy({k: v for k, v in filt.items() if not k.startswith("$")})
            if "_id" not in new_doc:
                new_doc["_id"] = ObjectId()
            _apply_update(new_doc, update, is_insert=True)
            self._check_uniques(new_doc)
            self._docs.append(new_doc)
            self._index_doc(new_doc)
            return _UpdateResult(0, 0, upserted_id=new_doc["_id"])
        return _UpdateResult(0, 0)

    def find_one_and_update(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
        return_document: ReturnDocument = ReturnDocument.BEFORE,
    ) -> dict[str, Any] | None:
        hit = self._fast_unique_lookup(filt)
        candidates = [hit] if (hit is not _NO_FAST_HIT and hit is not None) else ([] if hit is None else self._docs)
        for d in candidates:
            if _match_filter(d, filt):
                before = copy.deepcopy(d)
                cand = copy.deepcopy(d)
                _apply_update(cand, update, is_insert=False)
                self._check_uniques(cand, exclude_id=d.get("_id"))
                d.clear()
                d.update(cand)
                self._index_doc(d)
                return copy.deepcopy(d) if return_document == ReturnDocument.AFTER else before
        if upsert:
            new_doc = copy.deepcopy({k: v for k, v in filt.items() if not k.startswith("$")})
            if "_id" not in new_doc:
                new_doc["_id"] = ObjectId()
            _apply_update(new_doc, update, is_insert=True)
            self._check_uniques(new_doc)
            self._docs.append(new_doc)
            self._index_doc(new_doc)
            return copy.deepcopy(new_doc) if return_document == ReturnDocument.AFTER else None
        return None

    def delete_many(self, filt: dict[str, Any]) -> _DeleteResult:
        before = len(self._docs)
        if not filt:
            self._docs.clear()
            self._rebuild_unique_maps()
            return _DeleteResult(before)
        self._docs = [d for d in self._docs if not _match_filter(d, filt)]
        self._rebuild_unique_maps()
        return _DeleteResult(before - len(self._docs))

    def update_many(self, filt: dict[str, Any], update: dict[str, Any]) -> _UpdateResult:
        modified = 0
        for d in self._docs:
            if _match_filter(d, filt):
                _apply_update(d, update, is_insert=False)
                modified += 1
        if modified:
            self._rebuild_unique_maps()
        return _UpdateResult(modified, modified)

    def distinct(self, field: str, filt: dict[str, Any] | None = None) -> list[Any]:
        filt = filt or {}
        vals = []
        seen = set()
        for d in self._docs:
            if _match_filter(d, filt):
                v = _get_nested(d, field)
                if v not in seen:
                    seen.add(v)
                    vals.append(v)
        return vals

    def aggregate(self, pipeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = self._docs
        grouped = False
        for stage in pipeline:
            if "$match" in stage:
                docs = [d for d in docs if _match_filter(d, stage["$match"])]
            elif "$group" in stage:
                grouped = True
                spec = stage["$group"]
                id_expr = spec["_id"]
                groups: dict[Any, list[dict[str, Any]]] = {}
                key_order: list[Any] = []
                raw_keys: dict[Any, Any] = {}
                for d in docs:
                    k_val = _eval_expr(d, id_expr)
                    hash_key = (
                        tuple(sorted((str(k), v) for k, v in k_val.items()))
                        if isinstance(k_val, dict)
                        else k_val
                    )
                    if hash_key not in groups:
                        groups[hash_key] = []
                        key_order.append(hash_key)
                        raw_keys[hash_key] = k_val
                    groups[hash_key].append(d)
                out: list[dict[str, Any]] = []
                for hk in key_order:
                    g_docs = groups[hk]
                    row: dict[str, Any] = {"_id": raw_keys[hk]}
                    for out_field, acc in spec.items():
                        if out_field == "_id":
                            continue
                        if "$sum" in acc:
                            row[out_field] = sum(
                                float(_eval_expr(gd, acc["$sum"]) or 0) for gd in g_docs
                            )
                        elif "$avg" in acc:
                            vals = [
                                float(_eval_expr(gd, acc["$avg"]))
                                for gd in g_docs
                                if _eval_expr(gd, acc["$avg"]) is not None
                            ]
                            row[out_field] = (sum(vals) / len(vals)) if vals else None
                        elif "$min" in acc:
                            vals = [
                                _eval_expr(gd, acc["$min"])
                                for gd in g_docs
                                if _eval_expr(gd, acc["$min"]) is not None
                            ]
                            row[out_field] = min(vals) if vals else None
                        elif "$max" in acc:
                            vals = [
                                _eval_expr(gd, acc["$max"])
                                for gd in g_docs
                                if _eval_expr(gd, acc["$max"]) is not None
                            ]
                            row[out_field] = max(vals) if vals else None
                        elif "$first" in acc:
                            row[out_field] = _eval_expr(g_docs[0], acc["$first"]) if g_docs else None
                        elif "$addToSet" in acc:
                            seen_set: list[Any] = []
                            for gd in g_docs:
                                v = _eval_expr(gd, acc["$addToSet"])
                                if v is not None and v not in seen_set:
                                    seen_set.append(v)
                            row[out_field] = seen_set
                    out.append(row)
                docs = out
            elif "$sort" in stage:
                for field, dir_val in reversed(list(stage["$sort"].items())):
                    docs.sort(
                        key=lambda d: (_get_nested(d, field) is None, _get_nested(d, field) or 0),
                        reverse=(dir_val == DESCENDING or dir_val == -1),
                    )
            elif "$limit" in stage:
                docs = docs[: int(stage["$limit"])]
        if not grouped:
            return [copy.deepcopy(d) for d in docs]
        return docs


class InMemoryDatabase:
    def __init__(self, name: str = "payguard_db_test") -> None:
        self.name = name
        self._collections: dict[str, InMemoryCollection] = {}

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._collections:
            self._collections[name] = InMemoryCollection(name)
        return self._collections[name]

    def command(self, cmd: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
        if cmd == "ping":
            return {"ok": 1.0}
        return {"ok": 1.0}

    def create_collection(self, name: str, **_kwargs: Any) -> InMemoryCollection:
        return self[name]

    def list_collection_names(self) -> list[str]:
        return list(self._collections.keys())


@pytest.fixture()
def in_memory_db() -> Iterator[InMemoryDatabase]:
    db = InMemoryDatabase("payguard_db_test")
    set_db_override(db)  # type: ignore[arg-type]
    rate_limiter.reset()
    yield db
    set_db_override(None)
    rate_limiter.reset()


@pytest.fixture()
def client(in_memory_db: InMemoryDatabase) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: in_memory_db
    with TestClient(app, raise_server_exceptions=False) as tc:
        yield tc


@pytest.fixture()
def atlas_test_db() -> Iterator[Any]:
    settings = get_settings()
    if not settings.MONGODB_URI:
        pytest.skip("MONGODB_URI is not configured; Atlas integration test skipped.")
    from pymongo import MongoClient

    client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000, appName="PayGuardTest")
    db = client[settings.MONGODB_TEST_DATABASE]
    ensure_collections_and_indexes(db)
    yield db
    client.close()
