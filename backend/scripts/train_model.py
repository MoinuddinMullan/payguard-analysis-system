from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.ml.train import train_logistic_regression


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train and evaluate the supervised PayGuard baseline.")
    parser.add_argument("--csv", required=True)
    parser.add_argument("--model-dir", default="./models")
    args = parser.parse_args(argv)
    try:
        result = train_logistic_regression(args.csv, args.model_dir)
    except Exception as exc:
        print(f"TRAIN FAILED: {type(exc).__name__}: {exc}")
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
