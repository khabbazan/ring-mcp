"""Ads priced well below the median."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import (
    Category,
    Exclude,
    Filters,
    HasImage,
    Keywords,
    MaxAge,
    MaxPrice,
    MinPrice,
    Neighbourhoods,
    Page,
    Pages,
    Place,
    QueryText,
    build_query,
    distribution,
    fetch_cards,
    is_property_sale,
    is_real_estate,
    is_vehicle,
    main_price,
    make_keep,
    page_of,
    sane,
    slim,
)
from ..services.pricing import CAVEAT, IMPLAUSIBLE, deal_score, is_bait, with_areas


@tool("Find deals")
async def ring_find_deals(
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
    min_discount_pct: Annotated[int, Field(ge=5, le=60, description="Minimum percent below the median.")] = 15,
    pages: Pages = 3,
    limit: Annotated[int, Field(ge=1, le=10, description="Deals per page, at most 10.")] = 10,
    page: Page = 1,
) -> dict[str, Any]:
    """Ads priced well below the median of the same search, without a budget: scored deals, bait and junk prices removed.

    Keeps ads `min_discount_pct` to 70% below the median; drops suspect prices and bait, notice or co-op titles.
    Use a narrow query. `page` 2, 3... lists the next `limit` deals. Next: ring_post, ring_compare, ring_appraise (specs of goods are in their text).
    """
    search_query = (
        await build_query(
            place, category, query, min_price=min_price, max_price=max_price, has_image=has_image, filters=filters
        )
    ).unwrap()
    got = (
        await fetch_cards(search_query, pages=pages, keep=make_keep(max_age_hours, keywords, exclude, neighbourhoods))
    ).unwrap()
    cards = got["cards"]
    asked = f"{query or ''} {' '.join(keywords or [])}"
    priced = [card for card in cards if main_price(card)]
    stats = distribution(sane([main_price(card) for card in priced]))
    if not stats or len(priced) < 8:
        return slim(
            {**search_query.head(), "scanned": len(cards), "priced": len(priced), "deals": [],
             "note": "آگهی قیمت‌دار کافی نیست (دست‌کم ۸ لازم است) تا معامله‌ی خوب از بازار جدا شود: جست‌وجو را گسترده‌تر کن یا `pages` را بیشتر کن."}
        )  # fmt: skip
    per_square_metre = (await is_property_sale(search_query.category)).unwrap()
    real_estate = (await is_real_estate(search_query.category)).unwrap()
    plausible_cards = [card for card in priced if not is_bait(card, asked, real_estate)]
    if per_square_metre:
        market_per_square_metre = distribution(sane([card["price_per_m2"] for card in with_areas(priced)]))
        floor = (
            round(market_per_square_metre["median"] * IMPLAUSIBLE)
            if market_per_square_metre and market_per_square_metre["n"] >= 10
            else 0
        )
        pool = [card for card in with_areas(plausible_cards) if card["price_per_m2"] >= floor]
    else:
        plausible_cards = [card for card in plausible_cards if main_price(card) >= round(stats["median"] * IMPLAUSIBLE)]
        pool = plausible_cards
    unit = distribution(sane([card["price_per_m2"] if per_square_metre else main_price(card) for card in pool]))
    scored = [deal_score(card, unit["median"], query, per_square_metre) for card in pool] if unit else []
    deals = [
        card for card in scored if min_discount_pct <= card.get("below_median_pct", 0) <= 70 and card["deal_score"] > 0
    ]
    deals.sort(key=lambda card: (-card["deal_score"], -card["below_median_pct"]))
    shown, next_page = page_of(deals, page, limit)
    notes = []
    if per_square_metre and not neighbourhoods:
        notes.append(
            "میانه کل محدوده‌ی جست‌وجو را پوشش می‌دهد و محله‌های ارزان و گران را با هم می‌سنجد: "
            "`neighbourhoods` (یا `place` باریک‌تر) بده تا «معامله» یعنی ارزان برای همان محدوده."
        )
    if (await is_vehicle(search_query.category)).unwrap() and not query:
        notes.append("ماشین‌های همه‌ی مدل‌ها یک میانه دارند: برای مقایسه‌ی منصفانه مدل را در `query` بده.")
    return slim(
        {
            **search_query.head(),
            "scanned": len(cards),
            "priced": len(priced),
            "skipped": {
                "implausible_or_bait": len(priced) - len(plausible_cards),
                "no_area": len(plausible_cards) - len(pool),
            },
            "ranked_by": "price_per_m2" if per_square_metre else "price",
            "median": unit["median"] if unit else None,
            "note": " ".join(notes) or None,
            "count": len(shown),
            "page": page,
            "next_page": next_page,
            "deals": shown,
            "caveat": CAVEAT,
            "next_cursor": got["next_cursor"],
        }
    )
