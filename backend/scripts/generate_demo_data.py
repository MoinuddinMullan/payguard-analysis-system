from __future__ import annotations

import argparse
from pathlib import Path

from app.data_gen.generator import generate_demo_transactions


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a labelled synthetic PayGuard demo dataset")
    parser.add_argument("--size", default="30000")
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--end-date")
    parser.add_argument("--fraud-rate", type=float, default=0.018)
    parser.add_argument("--failure-rate", type=float, default=0.048)
    parser.add_argument("--to-csv")
    args = parser.parse_args()

    size = 142850 if str(args.size).lower() == "full" else int(args.size)
    frame = generate_demo_transactions(size=size, days=args.days, seed=args.seed, end_date=args.end_date, fraud_rate=args.fraud_rate, failure_rate=args.failure_rate)

    if args.to_csv:
        output = Path(args.to_csv)
        output.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(output, index=False)
        print(f"Wrote {len(frame)} synthetic rows to {output}")
    else:
        print(f"Generated {len(frame)} synthetic rows (fraud={frame['is_fraud'].mean():.4%}, failed={(frame['transaction_status'] == 'FAILED').mean():.4%})")


if __name__ == "__main__":
    main()
