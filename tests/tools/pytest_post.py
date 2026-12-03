"""This module provides tests for the tools `ring_post`, `ring_posts` and `ring_compare`.

The following test cases are included:
    - test_success_post_returns_the_ad_details
    - test_failed_post_of_a_removed_ad_says_it_was_removed
    - test_success_posts_reports_a_removed_ad_inside_the_batch
    - test_failed_ids_are_validated_before_use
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
