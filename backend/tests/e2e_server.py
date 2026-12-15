"""Test-only local HTTP server backed by seeded InMemoryDatabase for Playwright & screenshot verification."""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

# Ensure backend package is importable
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Isolate completely from external Atlas URI for deterministic E2E testing
os.environ["MONGODB_URI"] = ""
os.environ.setdefault("APP_ENV", "development")
if not os.environ.get("JWT_SECRET"):
    os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)

import uvicorn  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database.mongodb import set_db_override  # noqa: E402
from app.main import create_app  # noqa: E402
from scripts.seed_all import seed_database  # noqa: E402
from tests.conftest import InMemoryDatabase  # noqa: E402


def main() -> None:
    get_settings.cache_clear()
    db = InMemoryDatabase("payguard_e2e_test")
    set_db_override(db)
    size = int(os.environ.get("E2E_SEED_SIZE", "9000"))
    days = int(os.environ.get("E2E_SEED_DAYS", "30"))
    summary = seed_database(db, size=size, days=days, seed=42, skip_ml=False)
    print(
        f"[e2e_server] Seeded txns={summary.get('transactions')} "
        f"open_cases={db['investigation_cases'].count_documents({'status': 'OPEN'})}",
        flush=True,
    )
    app = create_app()
    port = int(os.environ.get("E2E_API_PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
