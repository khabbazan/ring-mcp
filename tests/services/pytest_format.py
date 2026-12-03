"""This module provides tests for the Persian display formats.

The following test cases are included:
    - test_success_format_toman_uses_billion_million_and_thousand
    - test_success_format_toman_keeps_up_to_two_decimals
    - test_success_format_toman_of_nothing_is_a_dash
    - test_success_format_age_uses_hours_then_days
"""

import pytest
from ring_mcp.services.format import format_age, format_toman


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (1_750_000_000, "۱٫۷۵ میلیارد"),
        (9_000_000_000, "۹ میلیارد"),
        (650_000_000, "۶۵۰ میلیون"),
        (12_500_000, "۱۲٫۵ میلیون"),
        (950_000, "۹۵۰ هزار"),
        (500, "۵۰۰"),
    ],
)
def test_success_format_toman_uses_billion_million_and_thousand(amount: int, expected: str) -> None:
    """"""
    assert format_toman(amount) == expected


def test_success_format_toman_keeps_up_to_two_decimals() -> None:
    """"""
    assert format_toman(6_093_000_000) == "۶٫۰۹ میلیارد"


def test_success_format_toman_of_nothing_is_a_dash() -> None:
    """"""
    assert format_toman(None) == "—"


@pytest.mark.parametrize(
    ("hours", "expected"),
    [(0.2, "کمتر از ۱ ساعت پیش"), (3.4, "۳ ساعت پیش"), (50, "۲ روز پیش"), (None, "—")],
)
def test_success_format_age_uses_hours_then_days(hours: float | None, expected: str) -> None:
    """"""
    assert format_age(hours) == expected
