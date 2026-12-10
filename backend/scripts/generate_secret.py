"""Generate a cryptographically random JWT secret (Master Prompt §4)."""

from __future__ import annotations

import secrets


def main() -> None:
    print(secrets.token_urlsafe(48))


if __name__ == "__main__":
    main()
