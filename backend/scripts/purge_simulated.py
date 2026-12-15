"""Remove simulator-sourced transactions and their derived predictions, alerts, and cases (§6.4.7)."""

from __future__ import annotations

import argparse
import sys

from app.config import get_settings
from app.database.mongodb import close_client, get_db


def purge_simulated(db) -> dict[str, int]:
    sim_txns = [d["transaction_id"] for d in db["transactions"].find({"data_source": "simulator"}, {"transaction_id": 1})]
    if not sim_txns:
        return {"transactions": 0, "predictions": 0, "alerts": 0, "cases": 0}
    res_p = db["fraud_predictions"].delete_many({"transaction_id": {"$in": sim_txns}})
    res_a = db["fraud_alerts"].delete_many({"transaction_id": {"$in": sim_txns}})
    res_c = db["investigation_cases"].delete_many({"transaction_id": {"$in": sim_txns}})
    res_t = db["transactions"].delete_many({"data_source": "simulator"})
    return {
        "transactions": int(res_t.deleted_count),
        "predictions": int(res_p.deleted_count),
        "alerts": int(res_a.deleted_count),
        "cases": int(res_c.deleted_count),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Purge simulator-sourced documents from PayGuard.")
    parser.add_argument("--yes-i-am-sure", action="store_true", required=True)
    args = parser.parse_args(argv)
    if not args.yes_i_am_sure:
        print("Pass --yes-i-am-sure to confirm purge.")
        return 1
    if not get_settings().MONGODB_URI:
        print("ERROR: MONGODB_URI is not configured in backend/.env")
        return 1
    db = get_db()
    try:
        counts = purge_simulated(db)
        print(f"Purged simulator records: {counts}")
        return 0
    finally:
        close_client()


if __name__ == "__main__":
    sys.exit(main())
