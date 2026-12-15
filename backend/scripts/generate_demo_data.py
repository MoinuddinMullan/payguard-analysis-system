"""CLI to generate PayGuard synthetic demo transactions (§7.1)."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

from app.data_gen.generator import generate_demo_transactions
from app.data_gen.profiles import MERCHANTS
from app.database.indexes import ensure_collections_and_indexes
from app.database.mongodb import close_client, get_db


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a labelled synthetic PayGuard demo dataset")
    parser.add_argument("--size", default="30000")
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--end-date")
    parser.add_argument("--fraud-rate", type=float, default=0.018)
    parser.add_argument("--failure-rate", type=float, default=0.048)
    parser.add_argument("--to-csv")
    parser.add_argument("--to-db", action="store_true")
    args = parser.parse_args(argv)

    size = 142850 if str(args.size).lower() == "full" else int(args.size)
    frame = generate_demo_transactions(
        size=size,
        days=args.days,
        seed=args.seed,
        end_date=args.end_date,
        fraud_rate=args.fraud_rate,
        failure_rate=args.failure_rate,
    )

    if args.to_csv:
        output = Path(args.to_csv)
        output.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(output, index=False)
        print(f"Wrote {len(frame)} synthetic rows to {output}")

    if args.to_db:
        db = get_db()
        try:
            ensure_collections_and_indexes(db)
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
            records = frame.to_dict("records")
            db["transactions"].insert_many(records, ordered=False)
            print(f"Inserted {len(records)} synthetic rows into MongoDB")
        finally:
            close_client()

    if not args.to_csv and not args.to_db:
        print(
            f"Generated {len(frame)} synthetic rows "
            f"(fraud={frame['is_fraud'].mean():.4%}, failed={(frame['transaction_status'] == 'FAILED').mean():.4%})"
        )
    return 0


if __name__ == "__main__":
    main()
