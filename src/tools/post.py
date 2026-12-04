"""One ad in detail."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import AdId
from ..services.posts import get_post


@tool("Ad details")
async def ring_post(
    id: AdId,
    full_text: Annotated[
        bool, Field(description="Do not cut the description (default cuts at 1500 characters).")
    ] = False,
    max_images: Annotated[int, Field(ge=0, le=30, description="Image URLs to return.")] = 6,
) -> dict[str, Any]:
    """Everything public about one ad: price in Toman, specs, description, images, category, map point.

    Without the ad page (ring.ir may serve no data) it answers from the search card of an ad a search showed in this
    session: price, place, condition, no description or specs (`source: search`). No phone number or chat: contact the
    seller on ring.ir via `url`. Next: ring_similar, ring_appraise, ring_compare.
    """
    return (await get_post(id, full_text=full_text, max_images=max_images)).unwrap()
