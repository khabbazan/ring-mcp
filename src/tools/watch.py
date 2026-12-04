"""Saved watches: a search plus the time it was last checked, kept in a local file."""

import hashlib
import json
from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services import core, store
from ..services.core import (
    Category,
    Exclude,
    Filters,
    Keywords,
    MaxDeposit,
    MaxPrice,
    MinDeposit,
    MinPrice,
    Place,
    QueryText,
    build_query,
    parse_time,
    slim,
    stamp,
)
from ..services.result import ApiError
from .new_since import ring_new_since

MAX_WATCHES = 50


@tool("Saved watches", local=True)
async def ring_watch(
    action: Annotated[
        Literal["create", "check", "list", "delete"],
        Field(description="'create' saves a search, 'check' returns ads newer than the last check, 'list', 'delete'."),
    ],
    watch_id: Annotated[
        str | None,
        Field(description="check / delete: id from 'create' or 'list'; check without it checks all.", max_length=16),
    ] = None,
    name: Annotated[str | None, Field(description="create: a label.", max_length=80)] = None,
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    min_price: MinPrice = None,
    max_price: MaxPrice = None,
    min_deposit: MinDeposit = None,
    max_deposit: MaxDeposit = None,
    filters: Filters = None,
    keywords: Keywords = None,
    exclude: Exclude = None,
    limit: Annotated[int, Field(ge=1, le=10, description="check: max ads per watch, at most 10.")] = 10,
) -> dict[str, Any]:
    """Save a search and later get only the ads that appeared since the last check; stored in a local file, nothing is pushed.

    Nothing runs by itself: call `check` on a schedule or when asked. `check` hands out the oldest new ads first, `limit`
    at a time, and the next check continues from there; more than 100 new ads (6 pages) between checks are lost.
    File: `~/.ring-mcp/state.json` (RING_MCP_STATE). Next: ring_post, ring_compare.
    """
    state = store.load()
    watches = state["watches"]
    if action == "list":
        return {
            "count": len(watches),
            "watches": [{"id": watch_identifier, **watch} for watch_identifier, watch in watches.items()],
        }
    if action == "create":
        if len(watches) >= MAX_WATCHES:
            raise ApiError(f"At most {MAX_WATCHES} watches; delete some with action='delete'.")
        search = slim(
            {
                "place": place, "category": category, "query": query, "min_price": min_price, "max_price": max_price,
                "min_deposit": min_deposit, "max_deposit": max_deposit, "filters": filters, "keywords": keywords,
                "exclude": exclude,
            }
        )  # fmt: skip
        search_query = (await build_query(  # fail now on an unknown place / category / filter, not at the first check
            place, category, query, min_price=min_price, max_price=max_price, min_deposit=min_deposit,
            max_deposit=max_deposit, filters=filters,
        )).unwrap()  # fmt: skip
        existing = next((found for found, watch in watches.items() if watch["search"] == search), None)
        watch_identifier = (
            existing or hashlib.sha1(f"{json.dumps(search, sort_keys=True)}{stamp()}".encode()).hexdigest()[:8]
        )
        if not existing:  # the same search saved twice would only list its ads twice
            watches[watch_identifier] = {
                "name": name or search_query.query or category or "search",
                "search": search,
                "mark": core.now().isoformat(timespec="seconds"),
            }
            (store.save(state)).unwrap()
        return slim(
            {
                "id": watch_identifier,
                "already_saved": bool(existing) or None,
                **watches[watch_identifier],
                "applied": search_query.applied,
                "ignored": search_query.ignored,
            }
        )
    watch_ids = [watch_id] if watch_id else list(watches)
    missing = [watch_identifier for watch_identifier in watch_ids if watch_identifier not in watches]
    if missing:
        raise ApiError(f"No watch '{missing[0]}'. List them with action='list'.")
    if action == "delete":
        if not watch_id:
            raise ApiError("Give the watch_id to delete.")
        gone = watches.pop(watch_id)
        (store.save(state)).unwrap()
        return {"deleted": watch_id, "name": gone["name"]}
    results = []
    for watch_identifier in watch_ids:
        watch = watches[watch_identifier]
        got = await ring_new_since(**watch["search"], since=watch["mark"], pages=6, limit=100)
        fresh = sorted(got["ads"], key=lambda card: parse_time(card["published_at"]) or core.now())  # oldest first
        shown = fresh[:limit]
        # the mark moves only as far as the ads handed out, so ads cut off by `limit` come with the next check
        watch["mark"] = shown[-1]["published_at"] if len(fresh) > limit else got["latest"]
        results.append(
            slim(
                {
                    "id": watch_identifier,
                    "name": watch["name"],
                    "since": got["since"],
                    "count": len(shown),
                    "ads": shown,
                    "more": len(fresh) > limit or got.get("more"),
                }
            )
        )
    (store.save(state)).unwrap()
    return {"checked": len(results), "new_ads": sum(result["count"] for result in results), "watches": results}
