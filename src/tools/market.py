"""Market price statistics."""

from collections import defaultdict
from statistics import median
from typing import Any

from ..registry import tool
from ..services.core import (
    Category,
    Exclude,
    Filters,
    HasImage,
    Keywords,
    MaxAge,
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
    main_price,
    make_keep,
    slim,
)
from ..services.pricing import stats_of


@tool("Market price statistics")
async def ring_market(
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    min_price: MinPrice = None,
    max_price: MaxPrice = None,
    min_deposit: MinDeposit = None,
    max_deposit: MaxDeposit = None,
    has_image: HasImage = None,
    filters: Filters = None,
    max_age_hours: MaxAge = None,
    keywords: Keywords = None,
    exclude: Exclude = None,
    neighbourhoods: Neighbourhoods = None,
    pages: Pages = 4,
) -> dict[str, Any]:
    """Asking-price statistics of a search: min, p10, p25, median, p75, p90, max, mean; split by neighbourhood and by day.

    A sample of the newest `pages` pages. Use a narrow query (one model, one area). Next: ring_cheapest, ring_appraise.
    """
    search_query = (await build_query(
        place, category, query, min_price=min_price, max_price=max_price, min_deposit=min_deposit,
        max_deposit=max_deposit, has_image=has_image, filters=filters,
    )).unwrap()  # fmt: skip
    got = (
        await fetch_cards(search_query, pages=pages, keep=make_keep(max_age_hours, keywords, exclude, neighbourhoods))
    ).unwrap()
    cards = got["cards"]
    ranked = [(card, main_price(card)) for card in cards]
    prices_by_zone: dict[str, list[int]] = defaultdict(list)
    by_day: dict[str, list[int]] = defaultdict(list)
    for card, price in ranked:
        if price:
            prices_by_zone[card.get("zone") or "?"].append(price)
            by_day[card.get("published_at", "")[:10]].append(price)
    top_zones = sorted(prices_by_zone.items(), key=lambda item: -len(item[1]))[:10]
    return slim(
        {
            **search_query.head(),
            "scanned": len(cards),
            "priced": sum(1 for _, price in ranked if price),
            "excluded": slim(
                {
                    "suspect_price": sum(1 for card in cards if card.get("suspect_price")),
                    "no_price": sum(1 for card, price in ranked if not price and not card.get("suspect_price")),
                }
            ),
            "stats": stats_of(cards),
            "by_zone": [
                {"zone": zone_name, "n": len(prices), "median": round(median(prices))}
                for zone_name, prices in top_zones
            ],
            "per_day": [
                {"date": day, "n": len(prices), "median": round(median(prices))}
                for day, prices in sorted(by_day.items())
                if day
            ],
            "note": "هیچ‌کدام از آگهی‌های بررسی‌شده قیمت ندارند (همه توافقی‌اند)، پس برای این جست‌وجو آمار قیمت وجود ندارد."
            if cards and not any(price for _, price in ranked)
            else None,
            "sample": [
                {"title": card.get("title"), "price": price, "zone": card.get("zone"), "url": card.get("url")}
                for card, price in sorted((pair for pair in ranked if pair[1]), key=lambda pair: pair[1])[:5]
                if not card.get("suspect_price")
            ],
            "newest_age_h": min((card.get("age_h", 0) for card in cards), default=None),
            "oldest_age_h": max((card.get("age_h", 0) for card in cards), default=None),
        }
    )
