"""Ads like one ad."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import AdId, slim
from ..services.posts import comparables, get_post


@tool("Similar ads")
async def ring_similar(
    id: AdId,
    limit: Annotated[int, Field(ge=1, le=10)] = 10,
    pages: Annotated[int, Field(ge=1, le=3, description="Pages scanned per level.")] = 1,
) -> dict[str, Any]:
    """Ads like one ad: same category and brand word, its province first, then all Iran. Newest first, the ad itself excluded.

    Ring has no similar-ads endpoint, so this is a category + brand-text search: refine with ring_search + `query` (specs of goods, e.g. CPU, are not matched).
    Next: ring_compare, ring_appraise.
    """
    post = (await get_post(id, max_images=0)).unwrap()
    cards, used = (await comparables(id, post, need=limit, pages=pages)).unwrap()
    return slim({"id": id, "basis": used, "count": len(cards[:limit]), "ads": cards[:limit]})
