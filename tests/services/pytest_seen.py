"""This module provides tests for the ads remembered from searches and the ad answers built from them.

The following test cases are included:
    - test_success_category_is_read_from_the_row_payload
    - test_success_remember_and_recall_keep_the_search_context
    - test_success_the_store_keeps_only_the_newest_ads
    - test_success_page_with_data_is_used_first
    - test_success_page_without_data_falls_back_to_the_search_card
    - test_failure_page_without_data_and_unseen_ad_says_so
    - test_success_page_is_not_asked_again_after_it_came_back_empty
    - test_success_similar_search_works_from_a_card
"""

import base64
import json

import pytest
from ring_mcp.services import posts, seen
from ring_mcp.services.posts import NO_AD_DATA, comparables, get_post
from ring_mcp.services.result import Err, Ok

from tests.factory import read_fixture

SHELL = "<html><head><title>Ring</title></head><body></body></html>"


def _token(codes: list[str]) -> str:
    """A fake `ad_impressed` token: base64 JSON, a dot and a signature."""
    body = base64.urlsafe_b64encode(json.dumps({"category_codes": codes}).encode()).decode().rstrip("=")
    return f"{body}.signature"


def _card(ad_id: str = "ad1") -> dict:
    return {
        "id": ad_id,
        "title": "مبل هفت نفره",
        "price": 8_000_000,
        "info": "در حد نو",
        "zone": "قیام‌دشت",
        "photos": 3,
        "age_h": 5.0,
        "seller_type": "personal",
        "url": f"https://ring.ir/a/{ad_id}",
    }


@pytest.fixture(autouse=True)
def _clean() -> None:
    """Start every test with an empty store and a page that is asked."""
    seen.forget_all()
    posts._page_empty_until = 0.0


def test_success_category_is_read_from_the_row_payload() -> None:
    """The first category code of the token is the leaf; a broken token gives None."""
    row = {"events_payload": {"ad_impressed": _token(["furniture", "home"])}}
    assert seen.category_of(row) == "furniture"
    assert seen.category_of({"events_payload": {"ad_impressed": "garbage"}}) is None
    assert seen.category_of({}) is None


def test_success_remember_and_recall_keep_the_search_context() -> None:
    """The search's category wins; the searched place slug is kept; unseen ids give None."""
    row = {"events_payload": {"ad_impressed": _token(["furniture"])}}
    seen.remember(_card(), row, None, {"slug": "mashhad"})
    seen.remember(_card("ad2"), row, "desk", None)
    assert seen.recall("ad1")["category"] == "furniture" and seen.recall("ad1")["place_slug"] == "mashhad"
    assert seen.recall("ad2")["category"] == "desk" and seen.recall("ad2")["place_slug"] is None
    assert seen.recall("nope") is None


def test_success_the_store_keeps_only_the_newest_ads(monkeypatch: pytest.MonkeyPatch) -> None:
    """Past the cap the oldest ad goes first."""
    monkeypatch.setattr(seen, "_MAX_ADS", 3)
    for number in range(5):
        seen.remember(_card(f"ad{number}"), {}, "x", None)
    assert seen.recall("ad0") is None and seen.recall("ad1") is None and seen.recall("ad4") is not None


async def test_success_page_with_data_is_used_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """When the ad page holds the data, the answer is the full parsed page, not the card."""

    async def good_page(path: str) -> Ok[str]:
        """"""
        return Ok(read_fixture("ad_car.html"))

    monkeypatch.setattr(posts, "page", good_page)
    seen.remember(_card("vlvx8zyr1jWW"), {}, "furniture", None)
    result = await get_post("vlvx8zyr1jWW", max_images=0)
    assert isinstance(result, Ok) and result.value["title"].startswith("معاوضه") and "source" not in result.value


async def test_success_page_without_data_falls_back_to_the_search_card(monkeypatch: pytest.MonkeyPatch) -> None:
    """A bare page plus a remembered card answers with the card, marked as from search and saying what is missing."""

    async def shell(path: str) -> Ok[str]:
        """"""
        return Ok(SHELL)

    monkeypatch.setattr(posts, "page", shell)
    seen.remember(_card(), {}, "furniture", {"slug": "mashhad"})
    result = await get_post("ad1")
    assert isinstance(result, Ok)
    post = result.value
    assert post["source"] == "search" and post["price"] == 8_000_000 and post["category"] == "furniture"
    assert post["specs"] == {"وضعیت": "در حد نو"} and post["location_text"] == "قیام‌دشت"
    assert post["url"] == "https://ring.ir/a/ad1" and "description" in post["note"]


async def test_failure_page_without_data_and_unseen_ad_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    """No page data and no remembered card: the clear message, nothing invented."""

    async def shell(path: str) -> Ok[str]:
        """"""
        return Ok(SHELL)

    monkeypatch.setattr(posts, "page", shell)
    result = await get_post("never-seen")
    assert isinstance(result, Err) and result.message == NO_AD_DATA and "ring_search" in result.message


async def test_success_page_is_not_asked_again_after_it_came_back_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    """One data-less page pauses page requests, so a run of ads does not download a shell each."""
    calls: list[str] = []

    async def shell(path: str) -> Ok[str]:
        """"""
        calls.append(path)
        return Ok(SHELL)

    monkeypatch.setattr(posts, "page", shell)
    for number in range(4):
        seen.remember(_card(f"ad{number}"), {}, "furniture", None)
    for number in range(4):
        assert isinstance(await get_post(f"ad{number}"), Ok)
    assert calls == ["/a/ad0"]


async def test_success_similar_search_works_from_a_card(monkeypatch: pytest.MonkeyPatch) -> None:
    """A card-based post has a category, so the comparable search runs; the first two title words stand in for the brand."""
    searched: list[tuple] = []

    async def fake_fetch_cards(search_query, **kwargs):  # noqa: ANN001, ANN003
        """"""
        searched.append((search_query.category, search_query.query))
        cards = [{"id": f"c{n}", "title": "x", "price": 1_000_000 + n} for n in range(5)]
        return Ok({"cards": cards, "next_cursor": None, "pages": 1, "stopped": False})

    monkeypatch.setattr(posts, "fetch_cards", fake_fetch_cards)
    post = {"id": "ad1", "title": "مبل هفت نفره", "category": "furniture", "source": "search"}
    result = await comparables("ad1", post, need=3, pages=1)
    assert isinstance(result, Ok) and len(result.value[0]) == 5
    assert searched[0] == ("furniture", "مبل هفت")
