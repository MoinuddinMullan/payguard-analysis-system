"""Phase 1 Atlas integration tests (runs against real MONGODB_TEST_DATABASE when MONGODB_URI is set)."""

from __future__ import annotations

from typing import Any

from app.database.indexes import COLLECTION_INDEXES, ensure_collections_and_indexes


def test_init_db_idempotent_and_indexes_exist(atlas_test_db: Any) -> None:
    # Run twice to confirm idempotency
    ensure_collections_and_indexes(atlas_test_db)
    ensure_collections_and_indexes(atlas_test_db)

    for coll_name, specs in COLLECTION_INDEXES.items():
        idx_info = atlas_test_db[coll_name].index_information()
        for spec in specs:
            assert spec.name in idx_info, f"Missing index {spec.name} on {coll_name}"
