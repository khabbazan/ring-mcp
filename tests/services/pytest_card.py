"""This module provides tests for the function `card`, which turns one `/posts` result into a compact ad card.

The following test cases are included:
    - test_success_sale_card_is_compact_and_links_to_the_ad
    - test_success_rent_cards_carry_deposit_and_rent
    - test_success_tiny_rent_is_marked_suspect_and_not_ranked
"""

from ring_mcp.services import core
from ring_mcp.services.core import card, main_price

from tests.factory import read_fixture


def test_success_sale_card_is_compact_and_links_to_the_ad() -> None:
    """"""
    sale = card(read_fixture("posts_car.json")["results"][0], core.now())
    assert sale["url"] == f"https://ring.ir/a/{sale['id']}"
    assert isinstance(sale["price"], int)
    assert "events_payload" not in sale and "featured_media" not in sale


def test_success_rent_cards_carry_deposit_and_rent() -> None:
    """"""
    rent_cards = [card(row, core.now()) for row in read_fixture("posts_rent.json")["results"]]
    assert all("deposit" in rent_card or "rent" in rent_card for rent_card in rent_cards)


def test_success_tiny_rent_is_marked_suspect_and_not_ranked() -> None:
    """"""
    rent_cards = [card(row, core.now()) for row in read_fixture("posts_rent.json")["results"]]
    tiny = next(rent_card for rent_card in rent_cards if rent_card.get("rent") == 10000)
    assert "tiny_rent" in tiny["suspect_price"] and main_price(tiny) is None
