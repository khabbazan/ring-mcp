"""This module provides tests for `resolve_zone`.

The following test cases are included:
    - test_success_resolve_city_province_and_slug
    - test_success_resolve_all_iran_is_none
    - test_failed_unknown_place_gives_an_error_with_suggestions
"""

import pytest
from ring_mcp.services.core import resolve_zone
from ring_mcp.services.result import ApiError, Err, Ok


async def test_success_resolve_city_province_and_slug(reference_api) -> None:
    """"""
    assert (await resolve_zone("تهران")).unwrap()["level"] == "city"
    assert (await resolve_zone("استان تهران")).unwrap()["slug"] == "tehran-province"
    assert (await resolve_zone("tehran-province")).unwrap()["level"] == "province"


async def test_success_resolve_all_iran_is_none(reference_api) -> None:
    """"""
    assert await resolve_zone("سراسر ایران") == Ok(None)
    assert await resolve_zone(None) == Ok(None)


async def test_failed_unknown_place_gives_an_error_with_suggestions(reference_api) -> None:
    """"""
    result = await resolve_zone("ناکجاآباد")
    assert isinstance(result, Err) and "Unknown place" in result.message
    with pytest.raises(ApiError, match="Unknown place"):
        result.unwrap()
