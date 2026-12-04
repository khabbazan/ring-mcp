"""Ads seen in list searches during this session.

ring.ir serves an ad page as a bare shell whose data is loaded by the browser from a guarded endpoint (rate limit and
CAPTCHA), which this server never calls. The list API stays open, so every card it returns is remembered here, and
the ad tools answer from it when the page has no data. Nothing is written to disk.
"""

import base64
import json
from collections import OrderedDict
from typing import Any

_MAX_ADS = 4000
_SEEN: OrderedDict[str, dict[str, Any]] = OrderedDict()


def category_of(row: dict[str, Any]) -> str | None:
    """The leaf category code of a list row, read from its `ad_impressed` payload (a signed token whose first
    segment is base64 JSON with `category_codes`, most specific first)."""
    token = ((row.get("events_payload") or {}).get("ad_impressed")) or ""
    segment = token.split(".", 1)[0]
    try:
        data = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
    except ValueError:
        return None
    codes = data.get("category_codes") if isinstance(data, dict) else None
    return codes[0] if codes and isinstance(codes[0], str) else None


def remember(ad_card: dict[str, Any], row: dict[str, Any], category: str | None, zone: dict[str, Any] | None) -> None:
    """Keep a card with where it was found: its category (the search's, else the row's) and the searched place."""
    ad_id = ad_card.get("id")
    if not ad_id:
        return
    _SEEN[ad_id] = {"card": ad_card, "category": category or category_of(row), "place_slug": (zone or {}).get("slug")}
    _SEEN.move_to_end(ad_id)
    while len(_SEEN) > _MAX_ADS:
        _SEEN.popitem(last=False)


def recall(ad_id: str) -> dict[str, Any] | None:
    """The remembered card of an ad with its category and place, or None when no search has shown it."""
    return _SEEN.get(ad_id)


def forget_all() -> None:
    """Empty the store (tests)."""
    _SEEN.clear()
