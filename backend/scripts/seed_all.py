from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime

from app.config import get_settings
from app.data_gen.generator import generate_demo_transactions
from app.database.mongodb import close_client, get_db
from app.database.indexes import ensure_collections_and_indexes
from app.services.settings_service import ensure_default_settings
from app.services.user_service import seed_default_users
from app.data_gen.profiles import MERCHANTS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed PayGuard synthetic demo data without deleting existing data.")
    parser.add_argument("--size", default="30000")
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--skip-ml", action="store_true")
    args = parser.parse_args(argv)

    settings = get_settings()
    if not settings.MONGODB_URI:
        print("ERROR: MONGODB_URI is not configured in backend/.env")
        return 1

    db = get_db()
    try:
        ensure_collections_and_indexes(db)
        ensure_default_settings(db)
        creds = seed_default_users(db)

        now = datetime.now(UTC)
        for merchant in MERCHANTS:
            db["merchants"].update_one(
                {"merchant_id": merchant["merchant_id"]},
                {
                    "$setOnInsert": {
                        "merchant_name": merchant["merchant_name"],
                        "category": merchant["category"],
                        "is_active": True,
                        "onboarded_at": now,
                        "data_source": "synthetic_demo",
                        "created_at": now,
                    }
                },
                upsert=True,
            )

        size = 142850 if str(args.size).lower() == "full" else int(args.size)
        frame = generate_demo_transactions(
            size=size,
            days=args.days,
            seed=args.seed,
            end_date=None,
        )
        inserted = 0
        for record in frame.to_dict("records"):
            record["transaction_location"] = (
                record["transaction_location"] if isinstance(record["transaction_location"], dict)
                else {"state": "Maharashtra", "city": None}
            )
            result = db["transactions"].update_one(
                {"transaction_id": record["transaction_id"]},
                {"$setOnInsert": record},
                upsert=True,
            )
            inserted += int(result.upserted_id is not None)

        print(
            f"Seed OK: db={settings.MONGODB_DATABASE}, transactions_inserted={inserted}, "
            f"users={len(creds)}, merchants={len(MERCHANTS)}, data_source=synthetic_demo"
        )
        if args.skip_ml:
            print("ML steps skipped (--skip-ml)")
        return 0
    finally:
        close_client()


if __name__ == "__main__":
    sys.exit(main())
