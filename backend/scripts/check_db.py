"""Database connectivity check for PayGuard (Master Prompt §3.3).

Connects with a short serverSelectionTimeoutMS (5000), runs ping, and prints ONLY:
cluster host (masked to first label), database name, server version, and OK.
Never prints the URI or credentials.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import (
    ConfigurationError,
    OperationFailure,
    ServerSelectionTimeoutError,
)


def _mask_host(uri: str) -> str:
    parsed = urlparse(uri)
    host = parsed.hostname or ""
    if not host:
        return "unknown"
    first_label = host.split(".")[0]
    return f"{first_label}.***"


def main() -> int:
    backend_dir = Path(__file__).resolve().parent.parent
    env_path = backend_dir / ".env"
    if not env_path.exists():
        print("ERROR: backend/.env is missing")
        return 1

    load_dotenv(dotenv_path=env_path, override=False)
    uri = (os.getenv("MONGODB_URI") or "").strip()
    if not uri:
        print("ERROR: MONGODB_URI is missing or empty in backend/.env")
        return 1

    db_name = (os.getenv("MONGODB_DATABASE") or "payguard_db").strip()
    masked_host = _mask_host(uri)

    client: MongoClient | None = None
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=5000, appName="PayGuard")
        db = client[db_name]
        db.command("ping")
        build_info = client.admin.command("buildInfo")
        version = build_info.get("version", "unknown")
        print(f"Host: {masked_host}")
        print(f"Database: {db_name}")
        print(f"Server version: {version}")
        print("OK")
        return 0
    except OperationFailure as exc:
        print(f"DIAGNOSTIC [1 - Auth error]: Authentication or authorization failed (code={exc.code}). Check URI user/password and percent-encoding of special characters.")
        return 1
    except ServerSelectionTimeoutError:
        print("DIAGNOSTIC [2 - ServerSelectionTimeoutError]: Could not reach MongoDB server within 5s. Check Atlas IP allow-list / network connectivity.")
        return 1
    except ConfigurationError as exc:
        print(f"DIAGNOSTIC [3 - DNS/SRV/Config error]: {type(exc).__name__}. Check SRV URI connectivity or dnspython installation.")
        return 1
    except Exception as exc:
        msg = type(exc).__name__
        if "ssl" in str(exc).lower() or "tls" in str(exc).lower() or "cert" in str(exc).lower():
            print(f"DIAGNOSTIC [4 - TLS error]: {msg}. Check system CA bundle / TLS certificates.")
        else:
            print(f"DIAGNOSTIC [Unexpected error]: {msg}")
        return 1
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    sys.exit(main())
