"""This module provides tests for the markdown rendering of ad lists.

The following test cases are included:
    - test_success_sale_rent_and_negotiable_prices_are_shown_in_words
    - test_success_flags_are_marked_on_the_row
    - test_success_pipes_in_text_do_not_break_the_table
    - test_success_score_columns_appear_only_when_cards_have_them
    - test_success_next_page_and_cursor_hints
    - test_success_empty_list_says_nothing_was_found
    - test_success_answer_without_an_ad_list_is_not_rendered
"""

from ring_mcp.services.table import SIGNATURE, ads_table, render


def _card(**overrides) -> dict:
    return {"id": "a1", "title": "پراید", "url": "https://ring.ir/a/a1", "age_h": 3, **overrides}


def test_success_sale_rent_and_negotiable_prices_are_shown_in_words() -> None:
    """"""
    table = ads_table([_card(price=650_000_000), _card(deposit=300_000_000, rent=10_000_000), _card(negotiable=True)])
    assert "۶۵۰ میلیون" in table
    assert "ودیعه ۳۰۰ میلیون / اجاره ۱۰ میلیون" in table
    assert "توافقی" in table


def test_success_flags_are_marked_on_the_row() -> None:
    """"""
    table = ads_table([_card(price=1000, suspect_price=["tiny"], pinned=True, urgent=True)])
    assert "📌" in table and "⚡" in table and "⚠️" in table


def test_success_pipes_in_text_do_not_break_the_table() -> None:
    """"""
    row = ads_table([_card(title="الف | ب", price=1)]).splitlines()[2]
    assert row.count("|") == ads_table([_card(price=1)]).splitlines()[2].count("|")


def test_success_score_columns_appear_only_when_cards_have_them() -> None:
    """"""
    assert "امتیاز" not in ads_table([_card(price=1)])
    scored = ads_table([_card(price=1, deal_score=80, below_median_pct=20)])
    assert "امتیاز" in scored and "زیر میانه" in scored


def test_success_table_ends_with_unofficial_signature() -> None:
    """Every table answer closes with the unofficial notice and the repo name."""
    text = render({"ads": [_card(price=1)], "next_page": 2})
    assert text.endswith(SIGNATURE) and "khabbazan/ring-mcp" in SIGNATURE


def test_failed_answer_without_ad_list_gets_no_signature() -> None:
    """Statistics and single ads stay compact JSON, without the footer."""
    assert render({"median": 5}) is None


def test_success_next_page_hides_cursor_hint() -> None:
    """Ranked tools page with `page`; the cursor hint would only confuse."""
    text = render({"ads": [_card(price=1)], "next_page": 2, "next_cursor": "abc"})
    assert "`page=2`" in text and "cursor" not in text


def test_success_cursor_hint_without_next_page() -> None:
    """"""
    assert 'cursor="abc"' in render({"ads": [_card(price=1)], "next_cursor": "abc"})


def test_success_dealer_labels_and_empty_columns_dropped() -> None:
    """"""
    text = render({"ads": [_card(price=1, seller_type="car_dealer", zone="سراسر ایران")]})
    assert "نمایندگی خودرو" in text and "car_dealer" not in text
    assert "محله" not in text and "توضیح" not in text


def test_success_compare_values_translated_and_grouped() -> None:
    """"""
    text = render({"ads": [_card(price=1)], "differences": {"کارکرد": {"a": "250000", "b": "healthy"}}})
    assert "۲۵۰٬۰۰۰ کیلومتر" in text and "سالم" in text


def test_success_compare_shows_the_seller_text_even_without_differing_specs() -> None:
    """Specs of goods live in the description: it is rendered although `differences` is empty."""
    text = render({"ads": [_card(price=1, id="a1")], "descriptions": {"a1": "cpu i7\nram 16"}})
    assert "cpu i7" in text and "ram 16" in text and text.count("> ") == 2


def test_success_compare_names_columns_by_the_row_number_not_the_id() -> None:
    """The differences table heads each column with the ad's row number in the ads table, never the raw id."""
    cards = [_card(price=1, id="x1"), _card(price=2, id="y2")]
    text = render({"ads": cards, "differences": {"رنگ": {"x1": "سفید", "y2": "مشکی"}}, "descriptions": {"y2": "متن"}})
    assert "| مشخصه | آگهی ۱ | آگهی ۲ |" in text and "x1 |" not in text and "**آگهی ۲: " in text


def test_success_empty_list_says_nothing_was_found() -> None:
    """"""
    assert "آگهی‌ای پیدا نشد." in render({"ads": []})


def test_success_answer_without_an_ad_list_is_not_rendered() -> None:
    """"""
    assert render({"stats": {"price": {"median": 1}}}) is None
    assert render([1, 2]) is None


def test_success_price_per_metre_median_is_labelled() -> None:
    """The deals footer says the median is per m2, not a total price."""
    text = render({"deals": [_card(price=1)], "ranked_by": "price_per_m2", "median": 242_000_000})
    assert "میانه‌ی قیمت هر متر" in text
    assert "میانه‌ی قیمت هر متر" not in render({"deals": [_card(price=1)], "ranked_by": "price", "median": 5})


def test_success_footer_asks_the_user_before_the_next_page() -> None:
    """A next page is offered as a question, for `page` and for `cursor` lists."""
    ranked = render({"ads": [_card(price=1)], "next_page": 2})
    assert "آیا صفحه بعدی را نشان بدهم؟" in ranked and "page=2" in ranked
    older = render({"ads": [_card(price=1)], "next_cursor": "abc"})
    assert "آیا صفحه بعدی را نشان بدهم؟" in older and 'cursor="abc"' in older


def test_success_table_itself_has_no_notice_row() -> None:
    """The notice is said once, as the last line of the answer; a row inside the table would be copied twice."""
    assert SIGNATURE not in ads_table([_card(price=1), _card(price=2)])


def test_success_long_titles_are_cut_but_error_messages_are_not() -> None:
    """A long ad title is shortened so narrow table renderers do not clip it; an error text stays whole."""
    long_title = "عنوان خیلی طولانی " * 6
    table = ads_table([_card(price=1) | {"title": long_title}, {"id": "x", "error": "removed " * 8, "url": "u"}])
    assert "…" in table and long_title not in table and ("removed " * 8).strip() in table
