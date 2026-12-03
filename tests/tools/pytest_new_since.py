"""This module provides tests for the tool `ring_new_since`.

The following test cases are included:
    - test_success_pinned_ads_do_not_move_the_cutoff
    - test_failed_since_without_an_offset_is_rejected
"""

from ring_mcp.tools.new_since import ring_new_since

from tests.factory import read_fixture


async def test_success_pinned_ads_do_not_move_the_cutoff(reference_api) -> None:
    """"""
    reference_api["/api/v1/posts"] = {"results": read_fixture("posts_car.json")["results"], "next_page": None}
    payload = await ring_new_since(category="car", since="2026-12-03T00:00:00+03:30")
    assert payload["count"] == len(payload["ads"]) and all(ad["age_h"] <= 12 for ad in payload["ads"])


async def test_failed_since_without_an_offset_is_rejected(client, reference_api) -> None:
    """"""
    result = await client.call_tool("ring_new_since", {"since": "yesterday"})
    assert result.is_error and "ISO time" in result.content[0].text
