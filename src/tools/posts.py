"""Several ads in one call."""

import asyncio
from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import AdId
from ..services.posts import get_post
from ..services.result import Err, Ok


@tool("Several ads")
async def ring_posts(
    ids: Annotated[list[AdId], Field(min_length=1, max_length=10, description="Ad ids.")],
) -> dict[str, Any]:
    """Details of up to 10 ads in one call (compact: specs, one image, description cut at 300 characters).

    For the full text, which holds the specs of electronics and other goods, use ring_post or ring_compare.

    An ad that cannot be read shows an `error` instead of failing the call. Next: ring_compare.
    """

    async def one(ad_id: str) -> dict[str, Any]:
        """"""
        match await get_post(ad_id, max_images=1):
            case Err(message):
                return {"id": ad_id, "error": message}
            case Ok(post):
                post["description"] = (post.get("description") or "")[:300]
                return post

    ads = await asyncio.gather(*(one(ad_id) for ad_id in dict.fromkeys(ids)))
    return {"count": len(ads), "ads": list(ads)}
