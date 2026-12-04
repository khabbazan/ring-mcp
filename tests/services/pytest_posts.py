"""This module provides tests for `parse_post`, which reads the server-rendered ad page.

The following test cases are included:
    - test_success_car_ad_price_category_place_and_specs
    - test_success_map_point_and_full_description
    - test_success_description_is_the_body_text_not_the_meta_tag
"""

import pytest
from ring_mcp.services import posts
from ring_mcp.services.posts import NO_AD_DATA, fetch_post, parse_post
from ring_mcp.services.result import Err, Ok

from tests.factory import read_fixture


def test_success_car_ad_price_category_place_and_specs() -> None:
    """"""
    post = parse_post("vlvx8zyr1jWW", read_fixture("ad_car.html"))
    assert post["price"] == 650_000_000 and post["category"] == "car"
    assert post["category_path"] == ["وسایل نقلیه", "خودرو", "سواری و وانت"]
    assert post["location_text"] == "استان چهارمحال و بختیاری، شهرکرد"
    assert post["specs"]["کارکرد"] == "400000" and "قیمت" not in post["specs"]
    assert post["place_slug"] == "chahar-mahaal-and-bakhtiari-province"
    assert post["images"] and not any("بیعانه" in key for key in post["specs"])


def test_success_map_point_and_full_description() -> None:
    """"""
    post = parse_post("3130hcUzospV", read_fixture("ad_map.html"))
    assert (post["lat"], post["lon"]) == (31.32299, 48.67939) and not post.get("approximate_location")
    assert post["title"] == "ظروف رزینی" and post["price"] == 1_000_000
    assert post["description"].startswith("ساخت انواع ظروف رزینی")


def test_success_description_is_the_body_text_not_the_meta_tag() -> None:
    """"""
    car = parse_post("vlvx8zyr1jWW", read_fixture("ad_car.html"))
    assert car["lat"] and car["lon"] and car["description"].count("\n") > 5


def test_success_price_per_metre_tile_is_not_the_ad_price() -> None:
    """A villa ad shows both 'قیمت' and 'قیمت هر متر'; the ad price is the first, the second stays a spec."""
    tiles = "".join(
        f'<div><span class="MuiTypography a">{label}</span></div><p class="MuiTypography b">{value}</p>'
        for label, value in (("قیمت", "۲٬۰۰۰٬۰۰۰٬۰۰۰ تومان"), ("قیمت هر متر", "۱۶٬۶۶۶٬۶۶۷ تومان"))
    )
    post = parse_post("abc", f"<html><body>{tiles}</body></html>")
    assert post["price"] == 2_000_000_000
    assert "قیمت هر متر" in post["specs"]


async def test_failure_a_page_without_ad_data_is_not_reported_as_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 200 page without `og:title` says the site gave no data, not that the ad is gone."""

    async def bare_shell(path: str) -> Ok[str]:
        """"""
        return Ok("<html><head><title>Ring</title></head><body></body></html>")

    monkeypatch.setattr(posts, "page", bare_shell)
    result = await fetch_post("abc")
    assert isinstance(result, Err) and result.message == NO_AD_DATA
    assert "removed" not in result.message and "without the ad's data" in result.message


async def test_failure_a_real_404_still_says_the_ad_may_be_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The 404 message of the HTTP layer is unchanged."""

    async def gone(path: str) -> Err:
        """"""
        return Err("Not found on ring.ir (HTTP 404). The ad may have been removed.", 404)

    monkeypatch.setattr(posts, "page", gone)
    result = await fetch_post("abc")
    assert isinstance(result, Err) and "may have been removed" in result.message
