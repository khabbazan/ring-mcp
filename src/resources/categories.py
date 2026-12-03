"""The 10 top-level categories."""

import json

from ..services.core import categories


async def read() -> str:
    """The top-level categories as JSON."""
    rows = [
        {"code": category["code"], "name": category["name"]}
        for category in (await categories()).unwrap()
        if category["level"] == 1
    ]
    return json.dumps(rows, ensure_ascii=False)
