"""The provinces."""

import json

from ..services.core import zones


async def read() -> str:
    """The provinces as JSON."""
    rows = [
        {"id": zone["id"], "title": zone["title"], "slug": zone["slug"]}
        for zone in (await zones()).unwrap()
        if zone["level"] == "province"
    ]
    return json.dumps(rows, ensure_ascii=False)
