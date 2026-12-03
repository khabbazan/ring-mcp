"""Builders of test data: recorded ring.ir responses and small synthetic ones."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

FIXTURES_DIRECTORY = Path(__file__).parent.parent / "fixtures"

# The fixtures were recorded on 2026-12-03 around 11:00 Tehran time (UTC+3:30).
FROZEN_NOW = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone(timedelta(hours=3, minutes=30)))


def read_fixture(name: str) -> Any:
    """Return a recorded response: parsed JSON for `.json` files, the raw text for `.html` files."""
    text = (FIXTURES_DIRECTORY / name).read_text(encoding="utf-8")
    return text if name.endswith(".html") else json.loads(text)
