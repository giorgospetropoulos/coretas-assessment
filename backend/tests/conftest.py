"""Test-wide setup.

Settings are required (no defaults in code), so tests provide their own values here,
before any `app` module is imported. They take precedence over `backend/.env`, so tests
never touch the developer's database.
"""

import os
import tempfile
from pathlib import Path

_TEST_DIR = Path(tempfile.mkdtemp(prefix="coretas-tests-"))

os.environ.update(
    {
        "DATABASE_PATH": str(_TEST_DIR / "test.db"),
        "DATA_DIR": str(Path(__file__).resolve().parent.parent.parent / "data"),
        "DEFAULT_CURRENCY": "EUR",
        "FX_FALLBACK_USD_EUR": "0.91",
        "SIMULATE_FAILURE": "none",
        "LOG_LEVEL": "WARNING",
    }
)
