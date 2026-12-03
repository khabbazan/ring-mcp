"""This module provides tests for `build_query`.

The following test cases are included:
    - test_success_filters_are_encoded_and_unknown_keys_are_ignored
    - test_success_unknown_option_is_ignored_not_sent
    - test_success_rent_category_uses_rent_price_keys
    - test_success_all_iran_sends_no_zone
"""

from ring_mcp.services.core import build_query


async def test_success_filters_are_encoded_and_unknown_keys_are_ignored(reference_api) -> None:
    """"""
    search_query = (
        await build_query(
            "تهران", "car", " پراید ", min_price=100, max_price=900,
            filters={"mileage": {"max": 50000}, "gearbox_type": ["automatic"], "has_escrow_payment": True, "bogus": 1},
        )
    ).unwrap()  # fmt: skip
    parameters = search_query.params()
    assert ("category_code", "car") in parameters and ("q", "پراید") in parameters
    assert ("price__buy", "100-900") in parameters and ("mileage", "-50000") in parameters
    assert ("gearbox_type", "automatic") in parameters and ("has_escrow_payment", "true") in parameters
    assert ("limit", "50") in parameters
    assert any(key == "zone" for key, _ in parameters)
    assert search_query.ignored and search_query.ignored[0].startswith("bogus")


async def test_success_unknown_option_is_ignored_not_sent(reference_api) -> None:
    """"""
    search_query = (await build_query("تهران", "car", filters={"gearbox_type": ["warp-drive"]})).unwrap()
    assert ("gearbox_type", "warp-drive") not in search_query.params()
    assert "warp-drive" in search_query.ignored[0]


async def test_success_rent_category_uses_rent_price_keys(reference_api) -> None:
    """"""
    search_query = (
        await build_query(None, "rent-apartment", min_price=5, max_price=9, min_deposit=1, max_deposit=2)
    ).unwrap()
    assert ("price__rent", "5-9") in search_query.params()
    assert ("price__deposit", "1-2") in search_query.params()


async def test_success_all_iran_sends_no_zone(reference_api) -> None:
    """"""
    search_query = (await build_query(None, "rent-apartment")).unwrap()
    assert not any(key == "zone" for key, _ in search_query.params())
