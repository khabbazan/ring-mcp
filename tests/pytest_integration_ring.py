"""Integration checks against the real ring.ir, one per tool group. Run with `uv run pytest -m integration -q`.

The following test cases are included:
    - test_success_reference_data_search_ad_market_and_appraisal
"""

import json
from typing import Any

import pytest
from mcp import Client
from ring_mcp.server import mcp

pytestmark = pytest.mark.integration


async def call_tool(client: Client, name: str, **arguments: Any) -> Any:
    """Call a tool, assert it did not fail and return its parsed JSON."""
    result = await client.call_tool(name, arguments)
    assert not result.is_error, result.content[0].text
    return json.loads(result.content[0].text)


async def test_success_reference_data_search_ad_market_and_appraisal() -> None:
    """"""
    async with Client(mcp) as client:
        assert (await call_tool(client, "ring_status"))["ring"]["ok"]
        assert (await call_tool(client, "ring_places", query="مشهد"))["places"][0]["title"] == "مشهد"
        assert (await call_tool(client, "ring_categories", query="خودرو"))["count"] >= 1
        filters = (await call_tool(client, "ring_filters", category="car"))["filters"]
        assert any(item["key"] == "price__buy" for item in filters)
        found = await call_tool(client, "ring_search", place="تهران", category="car", max_price=2_000_000_000, limit=10)
        assert found["ads"] and all(ad.get("price", 0) <= 2_000_000_000 for ad in found["ads"] if "price" in ad)
        ad = next(ad for ad in found["ads"] if not ad.get("pinned"))
        post = await call_tool(client, "ring_post", id=ad["id"], max_images=1)
        assert post["title"] and post["category"]
        assert (await call_tool(client, "ring_market", place="تهران", category="car", pages=1))["scanned"] > 0
        assert (await call_tool(client, "ring_appraise", id=ad["id"]))["verdict"]
