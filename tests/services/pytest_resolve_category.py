"""This module provides tests for `resolve_category`.

The following test cases are included:
    - test_success_resolve_code_and_persian_name
    - test_success_resolve_nothing_means_all_categories
    - test_failed_unknown_category_lists_candidates
"""

from ring_mcp.services.core import match_categories, resolve_category
from ring_mcp.services.result import Err, Ok


async def test_success_resolve_code_and_persian_name(reference_api) -> None:
    """"""
    assert await resolve_category("car") == Ok("car")
    assert await resolve_category("سواری و وانت") == Ok("car")


async def test_success_resolve_nothing_means_all_categories(reference_api) -> None:
    """"""
    assert await resolve_category(None) == Ok(None)


async def test_failed_unknown_category_lists_candidates(reference_api) -> None:
    """"""
    result = await resolve_category("qqqzzz")
    assert isinstance(result, Err) and "Unknown category" in result.message


def test_success_multi_word_query_matches_any_word_best_first() -> None:
    """A phrase with one unknown word still finds the category of the known word."""
    flat = [
        {"code": "furniture", "name": "مبلمان خانگی", "keywords": "مبلمان خانگی", "level": 2},
        {"code": "car", "name": "سواری", "keywords": "خودرو", "level": 2},
    ]
    assert [category["code"] for category in match_categories("مبلمان راحتی", flat)] == ["furniture"]
