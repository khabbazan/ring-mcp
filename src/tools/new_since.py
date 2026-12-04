"""New ads since a time."""

from datetime import timedelta
from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.core import (
    Category,
    Exclude,
    Filters,
    HasImage,
    Keywords,
    Limit,
    MaxDeposit,
    MaxPrice,
    MinDeposit,
    MinPrice,
    Neighbourhoods,
    Pages,
    Place,
    QueryText,
    build_query,
    fetch_cards,
    make_keep,
    parse_time,
    slim,
)
from ..services.result import ApiError


@tool("New ads since a time")
async def ring_new_since(
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    min_price: MinPrice = None,
    max_price: MaxPrice = None,
    min_deposit: MinDeposit = None,
    max_deposit: MaxDeposit = None,
    has_image: HasImage = None,
    filters: Filters = None,
    keywords: Keywords = None,
    exclude: Exclude = None,
    neighbourhoods: Neighbourhoods = None,
    since: Annotated[
        str | None,
        Field(description="ISO time like 2026-12-03T10:00:00+03:30 (the previous `latest`); omit to use `hours`."),
    ] = None,
    hours: Annotated[float, Field(gt=0, le=72, description="Without `since`: ads from the last N hours.")] = 1,
    pages: Pages = 3,
    limit: Limit = 10,
) -> dict[str, Any]:
    """Ads published after a moment, newest first: poll this to watch a search without repeats.

    Pass the previous call's `latest` as `since`. Pinned ads lead every page and are listed only if newer than the
    cutoff. `more` true: the limit or page count cut off new ads: raise `limit` / `pages` before using `latest`,
    or the cut-off ads are skipped. Next: ring_post, ring_compare.
    """
    search_query = (await build_query(
        place, category, query, min_price=min_price, max_price=max_price, min_deposit=min_deposit,
        max_deposit=max_deposit, has_image=has_image, filters=filters,
    )).unwrap()  # fmt: skip
    cutoff = parse_time(since) if since else core.now() - timedelta(hours=hours)
    if cutoff is None or cutoff.tzinfo is None:
        raise ApiError("since must be an ISO time with an offset like 2026-12-03T10:00:00+03:30 (or Z).")
    keep_filter = make_keep(None, keywords, exclude, neighbourhoods)
    got = (
        await fetch_cards(
            search_query,
            pages=pages,
            keep=lambda card: keep_filter(card) and (parse_time(card["published_at"]) or cutoff) > cutoff,
            stop_before=cutoff,
        )
    ).unwrap()
    ads = got["cards"]
    latest = max((card["published_at"] for card in ads), default=cutoff.isoformat(timespec="seconds"))
    return slim(
        {
            **search_query.head(),
            "since": cutoff.isoformat(timespec="seconds"),
            "latest": latest,
            "count": len(ads[:limit]),
            "ads": ads[:limit],
            "more": len(ads) > limit or (got["next_cursor"] is not None and not got["stopped"]),
        }
    )
