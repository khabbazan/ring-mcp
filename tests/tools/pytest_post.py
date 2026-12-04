"""This module provides tests for the tools `ring_post`, `ring_posts` and `ring_compare`.

The following test cases are included:
    - test_success_post_returns_the_ad_details
    - test_failed_post_of_a_removed_ad_says_it_was_removed
    - test_success_posts_reports_a_removed_ad_inside_the_batch
    - test_failed_ids_are_validated_before_use
    - test_success_compare_keeps_whole_descriptions_when_they_fit
    - test_success_compare_cuts_descriptions_evenly_only_when_too_long
"""


async def test_success_post_returns_the_ad_details(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_post", {"id": "vlvx8zyr1jWW", "max_images": 0})
    assert result.structured_content["title"].startswith("معاوضه")


async def test_failed_post_of_a_removed_ad_says_it_was_removed(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_post", {"id": "doesnotexist"})
    assert result.is_error and "removed" in result.content[0].text


async def test_success_posts_reports_a_removed_ad_inside_the_batch(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_posts", {"ids": ["vlvx8zyr1jWW", "doesnotexist"]})
    assert "خطا:" in result.content[0].text and "removed" in result.content[0].text


async def test_failed_ids_are_validated_before_use(client, posts_api) -> None:
    """"""
    posts_result = await client.call_tool("ring_posts", {"ids": ["../api/v1/events"]})
    assert posts_result.is_error
    compare_result = await client.call_tool("ring_compare", {"ids": ["vlvx8zyr1jWW", "a/b/../../x"]})
    assert compare_result.is_error


def test_success_compare_keeps_whole_descriptions_when_they_fit() -> None:
    """Few and short texts are returned whole, so no spec is cut off."""
    from ring_mcp.tools.compare import _descriptions

    ads = [{"id": "a", "description": "cpu i7\nram 16"}, {"id": "b", "description": " "}, {"id": "c"}]
    assert _descriptions(ads) == {"a": "cpu i7\nram 16"}


def test_success_compare_cuts_descriptions_evenly_only_when_too_long() -> None:
    """A lot over the budget is cut to an even share, so one long ad cannot crowd out the others."""
    from ring_mcp.tools.compare import _DESCRIPTION_BUDGET, _descriptions

    ads = [{"id": "a", "description": "x" * _DESCRIPTION_BUDGET}, {"id": "b", "description": "short"}]
    cut = _descriptions(ads)
    assert cut["b"] == "short" and len(cut["a"]) == _DESCRIPTION_BUDGET // 2 and cut["a"].endswith("…")
