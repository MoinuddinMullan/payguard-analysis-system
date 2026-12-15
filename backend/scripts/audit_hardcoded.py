"""Hardcoded mockup-literal audit script (Master Prompt Appendix D & §11)."""

from __future__ import annotations

import sys
from pathlib import Path

BANNED_LITERALS = [
    "1,42,850",
    "142850",
    "142.8k",
    "94.24",
    "48.62",
    "1,34,620",
    "134620",
    "6,890",
    "TXN-9842",
    "CASE-409",
    "CUST-4821",
    "CUST-1904",
    "CUST-3091",
    "0.942",
    "0.931",
    "0.974",
    "v2.4",
    "pg_txns_nov_dec_2026",
    "is_confirmed_fraud",
    "RazorpayX",
    "NPCI",
    "HDFC",
    "SOC2",
    "ISO 27001",
    "99.98",
    "142/m",
    "pg_live_",
    "1.12 Cr",
    "34.8 Lakh",
    "46%",
    "••4812",
    "Tier-1",
]

SCAN_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".css", ".html"}


def run_audit(repo_root: Path | None = None) -> list[str]:
    root = repo_root or Path(__file__).resolve().parents[2]
    scan_dirs = [root / "frontend" / "src", root / "backend" / "app"]
    findings: list[str] = []

    for base in scan_dirs:
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SCAN_EXTENSIONS:
                continue
            rel = path.relative_to(root).as_posix()
            # Exclude unit tests inside src/ or fixtures
            if ".test." in path.name or "/tests/" in rel or "/fixtures/" in rel:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for lineno, line in enumerate(text.splitlines(), start=1):
                for lit in BANNED_LITERALS:
                    if lit in line:
                        findings.append(f"{rel}:{lineno}: banned mockup literal '{lit}'")
    return findings


def main() -> int:
    findings = run_audit()
    if findings:
        for f in findings:
            print(f, file=sys.stderr)
        print(f"FAIL: Found {len(findings)} hardcoded mockup literal(s).", file=sys.stderr)
        return 1
    print("OK: 0 hardcoded mockup literals found across frontend/src and backend/app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
