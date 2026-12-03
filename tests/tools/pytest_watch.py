"""This module provides tests for the tools `ring_watch` and `ring_price_trend`.

The following test cases are included:
    - test_success_watch_roundtrip_and_price_trend
    - test_success_check_hands_out_oldest_first_and_loses_nothing
    - test_success_check_answer_is_a_table_per_watch
"""

import json
import os
from pathlib import Path

import pytest
from ring_mcp.services.result import ApiError
from ring_mcp.tools.price_trend import ring_price_trend
from ring_mcp.tools.watch import ring_watch

from tests.factory.ad_results import build_ad_results


async def test_success_watch_roundtrip_and_price_trend(posts_api) -> None:
    """"""
    created = await ring_watch(action="create", category="car", name="cars")
    watch_identifier = created["id"]
    assert (await ring_watch(action="list"))["count"] == 1
    assert (await ring_watch(action="check", watch_id=watch_identifier))["checked"] == 1
    assert (await ring_price_trend(category="car"))["today"]["median"] > 0
    await ring_watch(action="delete", watch_id=watch_identifier)
    assert (await ring_watch(action="list"))["count"] == 0
    with pytest.raises(ApiError):
        await ring_watch(action="check", watch_id="nope")


async def test_success_check_hands_out_oldest_first_and_loses_nothing(reference_api) -> None:
    """"""
    results = build_ad_results(3)
    reference_api["/api/v1/posts"] = {"results": list(reversed(results)), "next_page": None}  # newest first, like Ring
    watch_identifier = (await ring_watch(action="create", category="car"))["id"]
    state_path = Path(os.environ["RING_MCP_STATE"])
    state = json.loads(state_path.read_text())
    state["watches"][watch_identifier]["mark"] = "2026-12-03T00:00:00+03:30"
    state_path.write_text(json.dumps(state))
    first = await ring_watch(action="check", watch_id=watch_identifier, limit=2)
    assert [ad["id"] for ad in first["watches"][0]["ads"]] == ["ad0000000", "ad0000001"]
    assert first["watches"][0]["more"] is True
    second = await ring_watch(action="check", watch_id=watch_identifier, limit=2)
    assert [ad["id"] for ad in second["watches"][0]["ads"]] == ["ad0000002"]


async def test_success_check_answer_is_a_table_per_watch(client, posts_api) -> None:
    """"""
    created = await client.call_tool("ring_watch", {"action": "create", "category": "car", "name": "cars"})
    watch_identifier = created.structured_content["id"]
    state_path = Path(os.environ["RING_MCP_STATE"])
    state = json.loads(state_path.read_text())
    state["watches"][watch_identifier]["mark"] = "2026-12-02T00:00:00+03:30"
    state_path.write_text(json.dumps(state))
    result = await client.call_tool("ring_watch", {"action": "check", "watch_id": watch_identifier})
    assert "### cars" in result.content[0].text and "| # | عنوان |" in result.content[0].text


async def test_success_creating_the_same_search_twice_keeps_one_watch(posts_api) -> None:
    """"""
    first = await ring_watch(action="create", category="car", name="cars")
    second = await ring_watch(action="create", category="car", name="cars again")
    assert second["id"] == first["id"] and second["already_saved"] is True
    assert (await ring_watch(action="list"))["count"] == 1
