"""Is a price fair."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import (
    Category,
    Filters,
    Place,
    QueryText,
    build_query,
    distribution,
    fetch_cards,
    main_price,
    sane,
    slim,
)
from ..services.posts import comparables, get_post
from ..services.result import ApiError


def _verdict(pct_cheaper: float) -> str:
    """`pct_cheaper` = share of comparable ads priced below this price."""
    if pct_cheaper < 10:
        return "well below market"
    if pct_cheaper < 30:
        return "below market"
    if pct_cheaper <= 70:
        return "fair"
    if pct_cheaper <= 90:
        return "above market"
    return "well above market"


@tool("Is this price fair")
async def ring_appraise(
    id: Annotated[
        str | None,
        Field(
            min_length=6,
            max_length=16,
            pattern=r"^[A-Za-z0-9_-]+$",
            description="Ad to appraise; omit to appraise `price`.",
        ),
    ] = None,
    price: Annotated[
        int | None, Field(ge=1, description="Without an id: Toman price to check (monthly rent in rent categories).")
    ] = None,
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    filters: Filters = None,
    pages: Annotated[int, Field(ge=1, le=5, description="Pages per comparison level.")] = 3,
) -> dict[str, Any]:
    """Is an ad's price (or a price you have in mind) high or low compared with similar ads? Percentile, verdict, confidence.

    Give `id`, or `price` with search arguments. Compares asking prices of the newest ads of the same category;
    year, mileage, area, condition and specs written in the seller's text (CPU, RAM...) are ignored: put them in
    `query` / `filters`.
    """
    subject: dict[str, Any]
    if id:
        post = (await get_post(id, max_images=0)).unwrap()
        value = post.get("price") or post.get("rent")
        if not value:
            raise ApiError("This ad has no price (negotiable), so there is nothing to appraise.")
        comparable_cards, used = (await comparables(id, post, need=40, pages=pages)).unwrap()
        subject = slim(
            {
                "id": id,
                "title": post["title"],
                "price": post.get("price"),
                "rent": post.get("rent"),
                "deposit": post.get("deposit"),
            }
        )
        widened = len(used) > 1
    else:
        if not price:
            raise ApiError("Give an ad id, or a price with a category/query to compare against.")
        search_query = (await build_query(place, category, query, filters=filters)).unwrap()
        comparable_cards = ((await fetch_cards(search_query, pages=pages)).unwrap())["cards"]
        value, used, widened = price, [search_query.query or search_query.category or "all ads"], False
        subject = {"price": price}
    prices = sane([comparable_price for card in comparable_cards if (comparable_price := main_price(card))])
    stats = distribution(prices)
    if not stats or len(prices) < 5:
        return slim(
            {
                "subject": subject,
                "comparable_ads": len(prices),
                "basis": used,
                "verdict": "not enough comparable ads (need 5+): widen the query or pick a broader category",
            }
        )
    cheaper = sum(1 for comparable_price in prices if comparable_price < value) / len(prices) * 100
    confidence = "high" if len(prices) >= 40 and not widened else "medium" if len(prices) >= 15 else "low"
    from_card = bool(id) and post.get("source") == "search"
    if from_card:  # no specs known: the comparison is by category and two title words only
        confidence = "low" if confidence == "high" else confidence
    far = not (stats["median"] / 10 <= value <= stats["median"] * 10)
    if far:
        confidence = "low"
    verdict = _verdict(cheaper)
    thin = confidence == "low" and verdict.startswith("well")
    return slim(
        {
            "subject": subject,
            "basis": used,
            "comparable_ads": len(prices),
            "stats": stats,
            "percentile": round(cheaper),
            "verdict": "insufficient comparables" if thin else verdict,
            "vs_median_pct": round((value - stats["median"]) / stats["median"] * 100),
            "fair_band": [stats["p25"], stats["p75"]],
            "confidence": confidence,
            "caveat": "Asking prices of the newest similar ads; year, mileage, area and condition are not compared."
            + (
                " The price is more than 10x away from the median: the ad is probably not like the others."
                if far
                else ""
            )
            + (
                " The ad was read from a search card (no specs), so ads are matched by category and the first words of "
                "its title only: treat the verdict as a rough guide."
                if from_card
                else ""
            ),
        }
    )
