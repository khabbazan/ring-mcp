"""This module provides tests for the tool `ring_best_for_budget`.

The following test cases are included:
    - test_success_note_points_to_the_market_median_when_nothing_fits
    - test_success_answer_has_a_table_per_list
"""

from ring_mcp.tools.best_for_budget import ring_best_for_budget

from tests.factory import read_fixture


async def test_success_note_points_to_the_market_median_when_nothing_fits(posts_api) -> None:
    """"""
    payload = await ring_best_for_budget(budget=1, category="car")
    assert "market_median" in payload["note"] and "بودجه" in payload["note"]


async def test_success_answer_has_a_table_per_list(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_best_for_budget", {"budget": 5_000_000_000, "category": "car"})
    text = result.content[0].text
    assert "### بهترین ارزش" in text and "امتیاز" in text


async def test_success_rental_without_rent_basis_asks_the_user(reference_api) -> None:
    """A rental search must say whether the deposit counts; nothing is fetched before the user answers."""
    answer = await ring_best_for_budget(budget=10_000_000, category="rent-apartment")
    assert "question" in answer and set(answer["options"]) == {"rent_only", "with_deposit"}


async def test_success_with_deposit_ranks_by_equivalent_rent(reference_api) -> None:
    """The deposit counts as monthly cost: 150m deposit at 3% adds 4.5m to a 5m rent."""
    reference_api["/api/v1/posts"] = read_fixture("posts_rent.json")
    answer = await ring_best_for_budget(
        budget=10_000_000_000, category="rent-apartment", rent_basis="with_deposit", pages=1
    )
    assert answer["ranked_by"] == "effective_rent"
    cards = answer["closest_to_budget"] + answer["best_value"]
    assert any(card.get("effective_rent") for card in cards)
