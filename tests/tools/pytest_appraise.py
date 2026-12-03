"""This module provides tests for the tool `ring_appraise`.

The following test cases are included:
    - test_success_appraises_a_price_without_an_ad
    - test_failed_needs_an_ad_id_or_a_price
"""


async def test_success_appraises_a_price_without_an_ad(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_appraise", {"price": 700_000_000, "category": "car"})
    payload = result.structured_content
    assert payload["verdict"] and 0 <= payload["percentile"] <= 100
    assert payload["fair_band"][0] <= payload["fair_band"][1]


async def test_failed_needs_an_ad_id_or_a_price(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_appraise", {})
    assert result.is_error
