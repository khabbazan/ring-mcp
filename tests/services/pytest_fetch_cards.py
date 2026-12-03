"""This module provides tests for `fetch_cards`.

The following test cases are included:
    - test_success_pages_are_followed_by_cursor_and_duplicates_are_dropped
"""

import httpx
from ring_mcp.services import core
from ring_mcp.services.core import build_query

from tests.factory import read_fixture


async def test_success_pages_are_followed_by_cursor_and_duplicates_are_dropped(reference_api) -> None:
    """"""
    first_page = read_fixture("posts_car.json")
    second_page = {"results": first_page["results"][:2], "next_page": None}  # repeats two ads: must be deduped

    def posts(request: httpx.Request) -> httpx.Response:
        """"""
        cursor = request.url.params.get("cursor")
        following = {**first_page, "next_page": "https://ring.ir/api/v1/posts?cursor=abc-1&limit=50"}
        return httpx.Response(200, json=second_page if cursor else following)

    reference_api["/api/v1/posts"] = posts
    search_query = (await build_query("تهران", "car")).unwrap()
    fetched = (await core.fetch_cards(search_query, pages=3)).unwrap()
    identifiers = [card["id"] for card in fetched["cards"]]
    assert len(identifiers) == len(set(identifiers)) == len(first_page["results"])
    assert fetched["pages"] == 2 and fetched["next_cursor"] is None
    assert reference_api.query(-1)["cursor"] == ["abc-1"]
