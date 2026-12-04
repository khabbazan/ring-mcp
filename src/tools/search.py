"""Ad search: listings, newest first."""

from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services.core import (
    Category,
    Cursor,
    Exclude,
    Filters,
    HasImage,
    Keywords,
    Limit,
    MaxAge,
    MaxDeposit,
    MaxPrice,
    MinDeposit,
    MinPrice,
    Neighbourhoods,
    Pages,
    Place,
    QueryText,
    Urgent,
    build_query,
    fetch_cards,
    main_price,
    make_keep,
    slim,
)

_FEW_IN_CATEGORY = 3


def few_in_category_note(category: str | None, query: str | None, count: int, next_cursor: str | None) -> str | None:
    """A Persian note when a search limited to a category and a text found only a few ads and no more exist.

    Sellers often file goods in another category than the obvious one, so the category may be what hides the ads.
    """
    if not category or not query or count >= _FEW_IN_CATEGORY or next_cursor:
        return None
    return (
        f"در این دسته فقط {count} آگهی برای «{query}» پیدا شد. فروشنده‌ها اغلب کالا را در دسته‌ی دیگری ثبت می‌کنند؛ "
        "همین جستجو را بدون `category` هم امتحان کن."
    )


@tool("Search ads")
async def ring_search(
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    min_price: MinPrice = None,
    max_price: MaxPrice = None,
    min_deposit: MinDeposit = None,
    max_deposit: MaxDeposit = None,
    has_image: HasImage = None,
    urgent: Urgent = None,
    filters: Filters = None,
    max_age_hours: MaxAge = None,
    keywords: Keywords = None,
    exclude: Exclude = None,
    neighbourhoods: Neighbourhoods = None,
    sort: Annotated[
        Literal["newest", "cheapest", "expensive"],
        Field(
            description="'newest' is Ring's order (pages by cursor); 'cheapest' / 'expensive' sort only the ads fetched in this call."
        ),
    ] = "newest",
    pages: Pages = 1,
    limit: Limit = 10,
    cursor: Cursor = None,
) -> dict[str, Any]:
    """Search Ring ads in a city, province or all Iran by category, text and filters; compact cards, prices in Toman.

    Ring sorts newest first only; pinned ads lead each page (`pinned`). Filters the category lacks come back in
    `ignored`. Cards show no technical specs of goods (CPU, RAM, size...): those are in the seller's text, read it with
    ring_post or ring_compare. Do not guess `category` from a product name: sellers often file goods elsewhere (smart
    watches under mobile accessories, not watches); give it only when the user names it or ring_suggest returns it,
    and when few ads come back repeat the search without it. Next: ring_post, ring_compare, ring_cheapest, ring_market.
    """
    search_query = (await build_query(
        place, category, query, min_price=min_price, max_price=max_price, min_deposit=min_deposit,
        max_deposit=max_deposit, has_image=has_image, urgent=urgent, filters=filters,
    )).unwrap()  # fmt: skip
    pages = max(pages, min(6, -(-limit // 50)))  # `limit` above one page of 50 needs more pages
    got = (await fetch_cards(
        search_query, pages=pages, cursor=cursor, want=limit if sort == "newest" else None,
        keep=make_keep(max_age_hours, keywords, exclude, neighbourhoods),
    )).unwrap()  # fmt: skip
    ads = got["cards"]
    if sort != "newest":
        priced = sorted(
            (card for card in ads if main_price(card)),
            key=lambda card: main_price(card) or 0,
            reverse=sort == "expensive",
        )
        ads = priced + [card for card in ads if not main_price(card)]
    return slim(
        {
            **search_query.head(),
            "note": few_in_category_note(search_query.category, query, len(ads[:limit]), got["next_cursor"]),
            "count": len(ads[:limit]),
            "ads": ads[:limit],
            "next_cursor": got["next_cursor"],
            "pages_fetched": got["pages"],
            "web_url": search_query.web_url(),
        }
    )
