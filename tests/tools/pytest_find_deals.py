"""This module provides tests for the tool `ring_find_deals`.

The following test cases are included:
    - test_success_too_few_priced_ads_gives_a_note_and_no_deals
"""

from ring_mcp.tools.find_deals import ring_find_deals

from tests.factory import read_fixture


async def test_success_too_few_priced_ads_gives_a_note_and_no_deals(reference_api) -> None:
    """"""
    reference_api["/api/v1/posts"] = {"results": read_fixture("posts_car.json")["results"][:3], "next_page": None}
    payload = await ring_find_deals(category="car")
    assert payload["deals"] == [] and "کافی نیست" in payload["note"]


async def test_success_cars_without_a_model_get_a_fair_comparison_note(reference_api) -> None:
    """Every model shares one median, so the answer tells the agent to pass `query`."""
    results = [
        {**row, "id": f"ad{index:07d}", "prices": [{"label": "قیمت", "amount": str(500_000_000 + index * 10_000_000)}]}
        for index, row in enumerate(read_fixture("posts_car.json")["results"][:1] * 12)
    ]
    reference_api["/api/v1/posts"] = {"results": results, "next_page": None}
    payload = await ring_find_deals(category="car")
    assert "query" in payload["note"]
    assert "note" not in await ring_find_deals(category="car", query="پژو")
