"""This module provides tests for the tool `ring_cheapest`.

The following test cases are included:
    - test_success_skips_suspect_prices_and_sorts_ascending
    - test_success_second_page_continues_the_same_ranking
    - test_success_answer_is_a_table_with_the_next_page_hint
"""

from ring_mcp.tools.cheapest import ring_cheapest


async def test_success_skips_suspect_prices_and_sorts_ascending(posts_api) -> None:
    """"""
    payload = await ring_cheapest(category="car", limit=3)
    ads = payload["ads"]
    assert ads and all("suspect_price" not in ad for ad in ads)
    assert [ad["price"] for ad in ads] == sorted(ad["price"] for ad in ads)


async def test_success_second_page_continues_the_same_ranking(posts_api) -> None:
    """"""
    first = await ring_cheapest(category="car", limit=3, page=1)
    second = await ring_cheapest(category="car", limit=3, page=2)
    assert first["next_page"] == 2 and second["page"] == 2
    assert not {ad["id"] for ad in first["ads"]} & {ad["id"] for ad in second["ads"]}
    assert max(ad["price"] for ad in first["ads"]) <= min(ad["price"] for ad in second["ads"])


async def test_success_answer_is_a_table_with_the_next_page_hint(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_cheapest", {"category": "car", "limit": 3})
    text = result.content[0].text
    assert "| # | عنوان | قیمت (تومان) |" in text and "`page=2`" in text
