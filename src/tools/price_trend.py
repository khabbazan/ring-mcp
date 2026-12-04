"""Median asking price per day, kept in a local file."""

import hashlib
import json
from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import store
from ..services.core import Category, Filters, Pages, Place, QueryText, build_query, fetch_cards, slim, stamp
from ..services.pricing import stats_of
from ..services.result import ApiError

MAX_SNAPSHOTS = 90


@tool("Price trend", local=True)
async def ring_price_trend(
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    filters: Filters = None,
    pages: Pages = 3,
    record: Annotated[bool, Field(description="Store today's point.")] = True,
) -> dict[str, Any]:
    """The median asking price of a search over the days you have checked it: records one point per day in a local file.

    Ring keeps no history: the trend starts with your first call. Returns the last 90 points with `change_pct`.
    Use a narrow query. Next: ring_market, ring_watch.
    """
    search_query = (await build_query(place, category, query, filters=filters)).unwrap()
    cards = ((await fetch_cards(search_query, pages=pages)).unwrap())["cards"]
    stats = stats_of(cards)
    price_stats = stats.get("price") or stats.get("rent")
    if not price_stats:
        raise ApiError("No priced ads in this search, so there is no median to record.")
    key = hashlib.sha1(
        json.dumps(
            [
                search_query.zone and search_query.zone["id"],
                search_query.category,
                search_query.query,
                search_query.applied,
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()[:10]
    today = stamp()[:10]
    point = {
        "date": today,
        "n": price_stats["n"],
        "median": price_stats["median"],
        "p25": price_stats["p25"],
        "p75": price_stats["p75"],
    }
    state = store.load()
    entry = state["history"].setdefault(key, {"search": search_query.head(), "points": []})
    points = [existing_point for existing_point in entry["points"] if existing_point["date"] != today]
    previous_point = points[-1] if points else None
    if record:
        entry["points"] = (points + [point])[-MAX_SNAPSHOTS:]
        (store.save(state)).unwrap()
    return slim(
        {
            **search_query.head(),
            "metric": "price" if stats.get("price") else "monthly rent",
            "today": point,
            "change_pct": round((point["median"] - previous_point["median"]) / previous_point["median"] * 100, 1)
            if previous_point
            else None,
            "points": len(entry["points"]) if record else len(points),
            "history": (entry["points"] if record else points)[-30:],
            "caveat": "Medians of the newest asking prices; the sample changes between days, so small moves are noise.",
        }
    )
