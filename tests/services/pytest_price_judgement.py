"""This module provides tests for the price helpers `price_flags`, `sane`, `distribution` and `flag_outliers`.

The following test cases are included:
    - test_success_price_flags_marks_token_and_placeholder_prices
    - test_success_price_flags_accepts_a_normal_price_and_no_price
    - test_success_sane_drops_prices_under_a_tenth_of_the_median
    - test_success_distribution_counts_and_orders_the_prices
    - test_success_distribution_of_nothing_is_none
    - test_success_flag_outliers_marks_both_extremes_only
"""

from ring_mcp.services.core import distribution, flag_outliers, price_flags, sane
from ring_mcp.services.pricing import is_bait


def test_success_price_flags_marks_token_and_placeholder_prices() -> None:
    """"""
    assert price_flags(1000) == ["tiny"]
    assert price_flags(1111111) == ["placeholder"]
    assert price_flags(12345678) == ["placeholder"]


def test_success_price_flags_accepts_a_normal_price_and_no_price() -> None:
    """"""
    assert price_flags(650_000_000) == []
    assert price_flags(None) == []


def test_success_sane_drops_prices_under_a_tenth_of_the_median() -> None:
    """"""
    assert sane([5, 1000, 1100, 1200]) == [1000, 1100, 1200]


def test_success_distribution_counts_and_orders_the_prices() -> None:
    """"""
    result = distribution([100, 200, 300, 400, 500])
    assert (result["n"], result["min"], result["median"], result["max"]) == (5, 100, 300, 500)


def test_success_distribution_of_nothing_is_none() -> None:
    """"""
    assert distribution([]) is None


def test_success_flag_outliers_marks_both_extremes_only() -> None:
    """"""
    cards = [{"price": price} for price in (500, 800_000_000, 820_000_000, 900_000_000, 950_000_000, 300_000_000_000)]
    flag_outliers(cards)
    assert "outlier" in cards[0]["suspect_price"] and "outlier" in cards[-1]["suspect_price"]
    assert all("suspect_price" not in card for card in cards[1:-1])


def test_success_instalments_are_bait_only_in_real_estate() -> None:
    """A car dealer's 'نقدواقساط' is a payment term; for a flat it is bait."""
    card = {"title": "پژو ۲۰۶ نقدواقساط"}
    assert is_bait(card) is False
    assert is_bait(card, real_estate=True) is True
    assert is_bait({"title": "فرصت طلایی"}) is True


def test_success_investor_bait_wording_is_caught() -> None:
    """"""
    assert is_bait({"title": "جذب سرمایه گذار/خرید و فروش آپارتمان سودماهانه"}) is True
