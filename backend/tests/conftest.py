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
                key=lambda d: (d.get(field) is None, d.get(field)),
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


class InMemoryCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self._docs: list[dict[str, Any]] = []
        self._unique_fields: list[tuple[str, ...]] = []
        for spec in COLLECTION_INDEXES.get(name, []):
            if spec.unique:
                self._unique_fields.append(tuple(k for k, _ in spec.keys))

    def _check_uniques(self, candidate: dict[str, Any], exclude_id: Any = None) -> None:
        for fields in self._unique_fields:
            vals = tuple(candidate.get(f) for f in fields)
            if any(v is None for v in vals):
                continue
            for existing in self._docs:
                if exclude_id is not None and existing.get("_id") == exclude_id:
                    continue
                if tuple(existing.get(f) for f in fields) == vals:
                    raise DuplicateKeyError(f"Duplicate key on {self.name}.{fields}")

    def insert_one(self, doc: dict[str, Any]) -> _InsertOneResult:
        copy_doc = copy.deepcopy(doc)
        if "_id" not in copy_doc:
            copy_doc["_id"] = ObjectId()
        self._check_uniques(copy_doc)
        self._docs.append(copy_doc)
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
        for d in self._docs:
            if _match_filter(d, filt):
                return copy.deepcopy(d)
        return None

    def find(self, filt: dict[str, Any] | None = None, projection: dict[str, int] | None = None) -> _InMemoryCursor:
        filt = filt or {}
        matched = [copy.deepcopy(d) for d in self._docs if _match_filter(d, filt)]
        return _InMemoryCursor(matched)

    def count_documents(self, filt: dict[str, Any] | None = None) -> int:
        filt = filt or {}
        return sum(1 for d in self._docs if _match_filter(d, filt))

    def estimated_document_count(self) -> int:
        return len(self._docs)

    def update_one(self, filt: dict[str, Any], update: dict[str, Any], upsert: bool = False) -> _UpdateResult:
        for d in self._docs:
            if _match_filter(d, filt):
                cand = copy.deepcopy(d)
                _apply_update(cand, update, is_insert=False)
                self._check_uniques(cand, exclude_id=d.get("_id"))
                d.clear()
                d.update(cand)
                return _UpdateResult(1, 1)
        if upsert:
            new_doc = copy.deepcopy({k: v for k, v in filt.items() if not k.startswith("$")})
            if "_id" not in new_doc:
                new_doc["_id"] = ObjectId()
            _apply_update(new_doc, update, is_insert=True)
            self._check_uniques(new_doc)
            self._docs.append(new_doc)
            return _UpdateResult(0, 0, upserted_id=new_doc["_id"])
        return _UpdateResult(0, 0)

    def find_one_and_update(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
        return_document: ReturnDocument = ReturnDocument.BEFORE,
    ) -> dict[str, Any] | None:
        for d in self._docs:
            if _match_filter(d, filt):
                before = copy.deepcopy(d)
                cand = copy.deepcopy(d)
                _apply_update(cand, update, is_insert=False)
                self._check_uniques(cand, exclude_id=d.get("_id"))
                d.clear()
                d.update(cand)
                return copy.deepcopy(d) if return_document == ReturnDocument.AFTER else before
        if upsert:
            new_doc = copy.deepcopy({k: v for k, v in filt.items() if not k.startswith("$")})
            if "_id" not in new_doc:
                new_doc["_id"] = ObjectId()
            _apply_update(new_doc, update, is_insert=True)
            self._check_uniques(new_doc)
            self._docs.append(new_doc)
            return copy.deepcopy(new_doc) if return_document == ReturnDocument.AFTER else None
        return None

    def delete_many(self, filt: dict[str, Any]) -> _DeleteResult:
        before = len(self._docs)
        self._docs = [d for d in self._docs if not _match_filter(d, filt)]
        return _DeleteResult(before - len(self._docs))

    def update_many(self, filt: dict[str, Any], update: dict[str, Any]) -> _UpdateResult:
        modified = 0
        for d in self._docs:
            if _match_filter(d, filt):
                _apply_update(d, update, is_insert=False)
                modified += 1
        return _UpdateResult(modified, modified)

    def distinct(self, field: str, filt: dict[str, Any] | None = None) -> list[Any]:
        filt = filt or {}
        vals = []
        seen = set()
        for d in self._docs:
            if _match_filter(d, filt):
                v = d.get(field)
                if v not in seen:
                    seen.add(v)
                    vals.append(v)
        return vals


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
