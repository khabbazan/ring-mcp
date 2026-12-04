"""Side-by-side comparison of ads."""

import asyncio
from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import AdId, main_price, slim
from ..services.posts import get_post
from ..services.result import ApiError

# The descriptions of one comparison share this many characters: all of them whole when they fit, else cut evenly.
_DESCRIPTION_BUDGET = 12_000


def _descriptions(ads: list[dict[str, Any]]) -> dict[str, str]:
    """The seller text of each ad, whole when the lot fits the budget, else every text cut to an even share."""
    texts = {ad["id"]: (ad.get("description") or "").strip() for ad in ads}
    texts = {ad_id: text for ad_id, text in texts.items() if text}
    if sum(map(len, texts.values())) <= _DESCRIPTION_BUDGET:
        return texts
    share = _DESCRIPTION_BUDGET // len(texts)
    return {ad_id: text if len(text) <= share else text[: share - 1].rstrip() + "…" for ad_id, text in texts.items()}


def _cheaper(cheapest_price: int | None, price: int | None) -> int | None:
    """The percent this price is above the cheapest one."""
    return round((price - cheapest_price) / price * 100) if cheapest_price and price else None


@tool("Compare ads")
async def ring_compare(
    ids: Annotated[list[AdId], Field(min_length=2, max_length=6, description="Ad ids.")],
) -> dict[str, Any]:
    """Side by side: the price of each ad and only the specs that differ (identical ones are listed once).

    Gives `cheapest` and `cheapest_saves_pct`, and each seller's full text in `descriptions`: for electronics and
    other goods the technical specs (CPU, RAM, size...) are written there, so compare them from that text. Use for
    ads of one kind.
    """
    unique_ids = list(dict.fromkeys(ids))
    if len(unique_ids) < 2:
        raise ApiError("Give at least two different ids.")
    ads = [
        result.unwrap()
        for result in await asyncio.gather(*(get_post(ad_id, max_images=0, full_text=True) for ad_id in unique_ids))
    ]
    keys = list(dict.fromkeys(key for ad in ads for key in ad.get("specs", {})))
    diff, same = {}, {}
    for key in keys:
        values = {ad["id"]: ad.get("specs", {}).get(key) for ad in ads}
        if len(set(values.values())) == 1:
            same[key] = next(iter(values.values()))
        else:
            diff[key] = values
    ranked = [ad for ad in ads if main_price(ad)]
    best = min(ranked, key=lambda ad: main_price(ad) or 0) if ranked else None
    summary = [
        slim(
            {
                "id": ad["id"],
                "title": ad["title"],
                "price": ad.get("price"),
                "deposit": ad.get("deposit"),
                "rent": ad.get("rent"),
                "suspect_price": ad.get("suspect_price"),
                "location": ad.get("location_text"),
                "cheapest_saves_pct": _cheaper(main_price(best), main_price(ad)) if best and ad is not best else None,
                "url": ad["url"],
            }
        )
        for ad in ads
    ]
    return slim(
        {
            "cheapest": best["id"] if best else None,
            "ads": summary,
            "differences": diff,
            "shared_specs": same,
            "descriptions": _descriptions(ads),
        }
    )
