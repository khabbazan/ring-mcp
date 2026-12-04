"""Best-value ads within a budget."""

import asyncio
from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services.core import (
    Category,
    Exclude,
    Filters,
    HasImage,
    Keywords,
    MaxAge,
    MinPrice,
    Neighbourhoods,
    Page,
    Pages,
    Place,
    QueryText,
    build_query,
    distribution,
    fetch_cards,
    is_long_rent,
    is_property_sale,
    is_real_estate,
    main_price,
    make_keep,
    page_of,
    sane,
    slim,
)
from ..services.pricing import CAVEAT, IMPLAUSIBLE, deal_score, is_bait, with_areas


@tool("Best ads for a budget")
async def ring_best_for_budget(
    budget: Annotated[int, Field(ge=1, description="Max price in Toman (rent categories: monthly rent).")],
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    min_price: MinPrice = None,
    has_image: HasImage = None,
    filters: Filters = None,
    max_age_hours: MaxAge = None,
    keywords: Keywords = None,
    exclude: Exclude = None,
    neighbourhoods: Neighbourhoods = None,
    pages: Pages = 3,
    limit: Annotated[int, Field(ge=1, le=10, description="Ads per list and page, at most 10.")] = 10,
    page: Page = 1,
    rent_basis: Annotated[
        Literal["rent_only", "with_deposit"] | None,
        Field(
            description="Rentals only: 'rent_only' ranks by monthly rent; 'with_deposit' also counts the deposit as"
            " monthly cost (`deposit_rate_pct` per month). Ask the user which one before calling."
        ),
    ] = None,
    deposit_rate_pct: Annotated[
        float, Field(ge=0.5, le=10, description="with_deposit: monthly rent per 100 of deposit (default 3).")
    ] = 3.0,
) -> dict[str, Any]:
    """Within a budget: the best-value ads (furthest below their peers' median) and the ads closest to the budget.

    `best_value` ads carry `deal_score` (0-100) and `reasons`; bait titles and implausible prices are skipped.
    Property for sale ranks per m2 when the title states an area. Use a narrow query. `page` 2, 3... lists the next
    `limit` of each list. Next: ring_appraise, ring_post, ring_compare (specs of goods are in their text).

    Rental categories need `rent_basis`: without it the answer is a `question` to put to the user (rent only, or rent
    plus deposit), and nothing is fetched. With 'with_deposit', `budget` is the equivalent monthly cost.
    """
    search_query_for_category = (await build_query(place, category, query)).unwrap()
    rental = (await is_long_rent(search_query_for_category.category)).unwrap()
    if rental and rent_basis is None:
        return {
            "question": "Should the deposit count in the valuation, or only the monthly rent? Ask the user, then call"
            " again with `rent_basis`.",
            "options": {
                "rent_only": "Rank by monthly rent only; the deposit is ignored.",
                "with_deposit": f"Rank by rent + deposit x {deposit_rate_pct}% per month (equivalent monthly cost).",
            },
        }
    with_deposit = rental and rent_basis == "with_deposit"
    search_query = (
        await build_query(
            place,
            category,
            query,
            min_price=min_price,
            max_price=None if with_deposit else budget,  # the API filters rent alone: filter on the equivalent here
            has_image=has_image,
            filters=filters,
        )
    ).unwrap()
    market_query = (await build_query(place, category, query, has_image=has_image, filters=filters)).unwrap()
    keep = make_keep(max_age_hours, keywords, exclude, neighbourhoods)
    inside, market = await asyncio.gather(
        fetch_cards(search_query, pages=pages, keep=keep), fetch_cards(market_query, pages=pages, keep=keep)
    )
    inside, market = inside.unwrap(), market.unwrap()
    if with_deposit:
        for card in (*inside["cards"], *market["cards"]):
            if card.get("rent") is not None or card.get("deposit"):
                card["effective_rent"] = round(
                    (card.get("rent") or 0) + (card.get("deposit") or 0) * deposit_rate_pct / 100
                )
    prices = sane([price for card in market["cards"] if (price := main_price(card))])
    stats = distribution(prices)
    cards_within_budget = [
        card for card in inside["cards"] if (main_price(card) or 0) and (main_price(card) or 0) <= budget
    ]
    asked = f"{query or ''} {' '.join(keywords or [])}"
    per_square_metre = (
        await is_property_sale(search_query.category)
    ).unwrap()  # a 45 m flat is cheap in total, not per metre
    real_estate = (await is_real_estate(search_query.category)).unwrap()
    fit = [card for card in cards_within_budget if not is_bait(card, asked, real_estate)]
    skipped = len(cards_within_budget) - len(fit)  # bait titles, then prices far below the market
    if per_square_metre:
        market_per_square_metre = distribution(sane([card["price_per_m2"] for card in with_areas(market["cards"])]))
        floor = (
            round(market_per_square_metre["median"] * IMPLAUSIBLE)
            if market_per_square_metre and market_per_square_metre["n"] >= 10
            else 0
        )
        with_area = with_areas(fit)
        pool = [card for card in with_area if card["price_per_m2"] >= floor]
        skipped += len(with_area) - len(pool)
    else:
        floor = round(stats["median"] * IMPLAUSIBLE) if stats and len(prices) >= 10 else 0
        kept = [card for card in fit if (main_price(card) or 0) >= floor]
        skipped += len(fit) - len(kept)
        fit = pool = kept
    peers = distribution(sane([main_price(card) for card in fit]))
    unit = distribution(sane([card["price_per_m2"] if per_square_metre else main_price(card) for card in pool]))
    scored = [deal_score(card, unit["median"] if unit else None, query, per_square_metre) for card in pool]
    best = sorted(scored, key=lambda card: (-card["deal_score"], -card.get("photos", 0), card.get("age_h", 1e9)))
    closest = sorted(fit, key=lambda card: -(main_price(card) or 0))
    best_page, next_best = page_of(best, page, limit)
    closest_page, next_closest = page_of(closest, page, limit)
    shown = {card["id"] for card in best_page}
    return slim(
        {
            **search_query.head(),
            "budget": budget,
            "budget_median": peers["median"] if peers else None,
            "ranked_by": "price_per_m2" if per_square_metre else "effective_rent" if with_deposit else "price",
            "median_price_per_m2": unit["median"] if per_square_metre and unit else None,
            "no_area": len(fit) - len(pool),
            "market_median": stats["median"] if stats else None,
            "market_ads_priced": len(prices),
            "within_budget": len(fit),
            "skipped_implausible": skipped,
            "implausible_below": (None if per_square_metre else floor) or None,
            "implausible_below_per_m2": (floor if per_square_metre else None) or None,
            "note": "همه‌ی آگهی‌های داخل بودجه شبیه طعمه‌اند: بودجه از قیمت این بازار خیلی پایین‌تر است."
            if cards_within_budget and not fit
            else "در صفحه‌های بررسی‌شده آگهی قیمت‌داری در حد بودجه نبود: با `market_median` (میانه‌ی بازار) مقایسه کن."
            if not cards_within_budget
            else None,
            "page": page,
            "next_page": next_best or next_closest,
            "best_value": best_page,
            "closest_to_budget": [
                card
                if card["id"] not in shown
                else {
                    field_name: card[field_name]
                    for field_name in ("id", "price", "deposit", "rent", "url")
                    if field_name in card
                }
                for card in closest_page
            ],
            "caveat": CAVEAT,
            "next_cursor": inside["next_cursor"],
        }
    )
