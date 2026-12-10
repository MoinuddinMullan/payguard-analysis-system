"""Idempotent MongoDB collection, validator, and index initializer (Master Prompt §5.1 & §3.4)."""

from __future__ import annotations

import argparse
import sys

from app.config import get_settings
from app.database.indexes import ensure_collections_and_indexes
from app.database.mongodb import close_client, get_db
from app.database.validators import COLLECTION_VALIDATORS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize PayGuard MongoDB collections, validators, and indexes.")
    parser.add_argument("--reset", action="store_true", help="Drop PayGuard collections before recreating.")
    parser.add_argument(
        "--yes-i-am-sure",
        action="store_true",
        help="Required when --reset is used against a non-empty database.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    if not settings.MONGODB_URI:
        print("ERROR: MONGODB_URI is not configured in backend/.env")
        return 1

    db = get_db()
    try:
        if args.reset:
            existing = [c for c in db.list_collection_names() if c in COLLECTION_VALIDATORS]
            has_docs = any(db[c].estimated_document_count() > 0 for c in existing)
            if has_docs and not args.yes_i_am_sure:
                print(
                    "REFUSED: Database already contains documents. Pass --yes-i-am-sure with --reset to drop PayGuard collections."
                )
                return 2
            for coll_name in existing:
                db[coll_name].drop()
            print(f"Dropped {len(existing)} PayGuard collections in {settings.MONGODB_DATABASE}.")

        result = ensure_collections_and_indexes(db)
        print(
            f"init_db OK (db={settings.MONGODB_DATABASE}): "
            f"created={len(result['created'])}, updated={len(result['updated'])}, "
            f"indexed_collections={len(result['indexes_ensured'])}"
        )
        return 0
    finally:
        close_client()


if __name__ == "__main__":
    sys.exit(main())
