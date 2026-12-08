"""Find the Databento API key without ever printing or storing it.

Looked up in this order:
1. the DATABENTO_API_KEY environment variable;
2. macOS Keychain, item "databento" (add it with
   `security add-generic-password -a "$USER" -s databento -w`; the -w with no
   value makes it prompt, so the key never lands in shell history);
3. DATABENTO_API_KEY=... in a .env file at the repo root (gitignored).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
KEYCHAIN_SERVICE = "databento"


def _from_keychain() -> str | None:
    if not shutil.which("security"):
        return None
    out = subprocess.run(
        ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
        capture_output=True,
        text=True,
    )
    return out.stdout.strip() or None if out.returncode == 0 else None


def _from_dotenv() -> str | None:
    env = REPO_ROOT / ".env"
    if not env.exists():
        return None
    for line in env.read_text().splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key.strip() == "DATABENTO_API_KEY":
            return value.strip().strip("'\"") or None
    return None


def get_api_key() -> str:
    key = os.environ.get("DATABENTO_API_KEY") or _from_keychain() or _from_dotenv()
    if not key:
        raise SystemExit(
            "No Databento API key found. Set DATABENTO_API_KEY, add a Keychain item "
            f"named '{KEYCHAIN_SERVICE}', or put it in {REPO_ROOT / '.env'}. See data/README.md."
        )
    return key
