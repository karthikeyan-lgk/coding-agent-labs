from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def setting(name: str, default: str) -> str:
    return os.environ.get(f"PARCELHUB_{name}", default)


RATES_FILE = Path(setting("RATES_FILE", str(ROOT / "rates.toml")))
