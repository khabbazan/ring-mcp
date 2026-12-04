"""Cheapest ads of a search."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import (
    Category,
    Exclude,
    Filters,
    HasImage,
    Keywords,
    Limit,
    MaxAge,
    MaxPrice,
    MinPrice,
    Neighbourhoods,
    Page,
    Pages,
    Place,
    QueryText,
    build_query,
    fetch_cards,
    main_price,
    make_keep,
    page_of,
    slim,
)


def _notes(cards: list[dict[str, Any]]) -> dict[str, int]:
    """How many ads were skipped for a suspect price or no price."""
    return slim(
        {
            "suspect_price": sum(1 for card in cards if card.get("suspect_price")),
            "no_price": sum(1 for card in cards if not card.get("suspect_price") and not main_price(card)),
        }
    )


@tool("Find cheapest ads")
async def ring_cheapest(
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    min_price: MinPrice = None,
    max_price: MaxPrice = None,
    has_image: HasImage = None,
    filters: Filters = None,
    max_age_hours: MaxAge = None,
    keywords: Keywords = None,
    exclude: Exclude = None,
    neighbourhoods: Neighbourhoods = None,
    min_realistic_price: Annotated[int | None, Field(ge=0, description="Drop ads priced below this (Toman).")] = None,
    include_outliers: Annotated[
        bool, Field(description="Also list ads under 10% of the median (usually parts or bait).")
    ] = False,
    pages: Pages = 3,
    limit: Limit = 10,
    page: Page = 1,
) -> dict[str, Any]:
    """The cheapest ads of a search, cheapest first. Skips negotiable ads, placeholder prices and far-below-median outliers.

    Ring cannot sort by price: this ranks the newest `pages` pages (raise it for a wider scan). Rent categories
    rank by monthly rent. `page` 2, 3... lists the next `limit` cheapest of the same scan. Next: ring_post, ring_compare (specs of goods are in their text).
    """
    search_query = (
        await build_query(
            place, category, query, min_price=min_price, max_price=max_price, has_image=has_image, filters=filters
        )
    ).unwrap()
    got = (
        await fetch_cards(
            search_query,
            pages=pages,
            keep=make_keep(max_age_hours, keywords, exclude, neighbourhoods),
            flag=not include_outliers,
        )
    ).unwrap()
    cards = got["cards"]
    priced = sorted(price for card in cards if (price := main_price(card)))
    floor = min_realistic_price or 0
    if priced and not include_outliers:
        floor = max(floor, priced[len(priced) // 2] // 10)
    ranked = sorted((card for card in cards if (main_price(card) or 0) > floor), key=lambda card: main_price(card) or 0)
    shown, next_page = page_of(ranked, page, limit)
    return slim(
        {
            **search_query.head(),
            "scanned": len(cards),
            "skipped": {**_notes(cards), **slim({"below_floor": sum(1 for price in priced if price <= floor)})},
            "price_floor": floor or None,
            "count": len(shown),
            "page": page,
            "next_page": next_page,
            "ads": shown,
        }
    )
