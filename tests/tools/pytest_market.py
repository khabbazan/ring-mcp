"""This module provides tests for the tool `ring_market`.

The following test cases are included:
    - test_success_statistics_and_zone_split
    - test_success_answer_has_sample_links_and_notice
"""


async def test_success_statistics_and_zone_split(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_market", {"category": "car", "pages": 1})
    payload = result.structured_content
    assert payload["scanned"] == 12 and payload["stats"]["price"]["median"] > 0 and payload["by_zone"]


async def test_success_answer_has_sample_links_and_notice(client, posts_api) -> None:
    """The JSON answer carries linked sample ads and the unofficial notice the agent must end with."""
    payload = (await client.call_tool("ring_market", {"category": "car", "pages": 1})).structured_content
    assert payload["source_notice"].startswith("توجه:") and "khabbazan/ring-mcp" in payload["source_notice"]
    assert payload["sample"] and all(row["url"].startswith("https://ring.ir/a/") for row in payload["sample"])
