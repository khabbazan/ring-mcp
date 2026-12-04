"""This module provides tests for the tool `ring_search`.

The following test cases are included:
    - test_success_answer_is_a_persian_table_with_prices_in_words
    - test_success_next_page_cursor_is_shown_under_the_table
    - test_success_ads_are_compact_cards
    - test_success_filters_the_category_lacks_are_reported_as_ignored
    - test_success_sort_cheapest_orders_the_priced_ads
    - test_failed_unknown_category_and_place_reach_the_model
    - test_success_few_ads_in_a_category_suggest_searching_without_it
"""

from ring_mcp.tools.search import ring_search

from tests.factory import read_fixture


async def test_success_answer_is_a_persian_table_with_prices_in_words(client, posts_api) -> None:
    """"""
    result = await client.call_tool("ring_search", {"place": "تهران", "category": "car", "limit": 5})
    text = result.content[0].text
    assert "| # | عنوان | قیمت (تومان) |" in text
    assert "میلیارد" in text or "میلیون" in text
    assert "](https://ring.ir/a/" in text and "لینک" not in text
    assert "events_payload" not in text and "published_at" not in text


async def test_success_next_page_cursor_is_shown_under_the_table(client, reference_api) -> None:
    """"""
    reference_api["/api/v1/posts"] = {
        **read_fixture("posts_car.json"),
        "next_page": "https://ring.ir/api/v1/posts?cursor=abc-1",
    }
    result = await client.call_tool("ring_search", {"category": "car", "limit": 5})
    assert 'cursor="abc-1"' in result.content[0].text


async def test_success_ads_are_compact_cards(posts_api) -> None:
    """"""
    payload = await ring_search(place="تهران", category="car", limit=5)
    assert payload["place"] == "تهران" and payload["count"] == 5
    ad = payload["ads"][0]
    assert ad["url"].startswith("https://ring.ir/a/") and "age_h" in ad


async def test_success_filters_the_category_lacks_are_reported_as_ignored(posts_api) -> None:
    """"""
    payload = await ring_search(category="car", filters={"nope": 1})
    assert payload["ignored"][0].startswith("nope")


async def test_success_sort_cheapest_orders_the_priced_ads(posts_api) -> None:
    """"""
    payload = await ring_search(category="car", sort="cheapest", limit=12)
    prices = [ad["price"] for ad in payload["ads"] if "price" in ad and "suspect_price" not in ad]
    assert prices == sorted(prices)


async def test_failed_unknown_category_and_place_reach_the_model(client, reference_api) -> None:
    """"""
    unknown_category = await client.call_tool("ring_search", {"category": "qqzz"})
    assert unknown_category.is_error
    assert "Unknown category" in unknown_category.content[0].text
    assert "ring_categories" in unknown_category.content[0].text
    unknown_place = await client.call_tool("ring_search", {"place": "ناکجاآباد"})
    assert unknown_place.is_error and "Unknown place" in unknown_place.content[0].text


def test_success_few_ads_in_a_category_suggest_searching_without_it() -> None:
    """Sellers file goods under other categories, so a thin category result says to retry without `category`."""
    from ring_mcp.tools.search import few_in_category_note

    note = few_in_category_note("watches", "ساعت هوشمند", 1, None)
    assert note and "فقط ۱" not in note and "فقط 1 آگهی" in note and "بدون `category`" in note
    assert few_in_category_note(None, "ساعت هوشمند", 1, None) is None  # no category chosen
    assert few_in_category_note("watches", None, 1, None) is None  # no text: the category alone is the question
    assert few_in_category_note("watches", "ساعت", 3, None) is None  # enough ads
    assert (
        few_in_category_note("watches", "ساعت", 1, "abc") is None
    )  # more pages exist, the scan was cut, not the category
