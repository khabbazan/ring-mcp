"""This module provides tests for the text helpers `fold` and `to_integer`.

The following test cases are included:
    - test_success_fold_normalises_persian_and_arabic_letters_and_digits
    - test_success_fold_replaces_zero_width_non_joiner_with_space
    - test_success_to_integer_reads_persian_digits_with_separators
    - test_success_to_integer_returns_none_without_digits
"""

from ring_mcp.services.core import fold, to_integer


def test_success_fold_normalises_persian_and_arabic_letters_and_digits() -> None:
    """"""
    assert fold("كيا ۱۴۰۰") == "کیا 1400"


def test_success_fold_replaces_zero_width_non_joiner_with_space() -> None:
    """"""
    assert fold("بوستان‌ولایت") == "بوستان ولایت"


def test_success_to_integer_reads_persian_digits_with_separators() -> None:
    """"""
    assert to_integer("۳٬۵۰۰٬۰۰۰ تومان") == 3_500_000


def test_success_to_integer_returns_none_without_digits() -> None:
    """"""
    assert to_integer("رایگان") is None
