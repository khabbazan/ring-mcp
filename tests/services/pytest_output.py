"""Tests for `services/output.py` and the relevance note.

- test_success_unrelated_results_get_a_note_but_stay
- test_success_related_results_get_no_note
- test_success_compact_adds_the_note_under_the_table
"""

from ring_mcp.services.core import relevance_note
from ring_mcp.services.output import compact


def _cards(*titles: str) -> list[dict]:
    """"""
    return [
        {"id": f"a{index}", "title": title, "url": f"https://ring.ir/a/a{index}", "price": 1}
        for index, title in enumerate(titles)
    ]


def test_success_unrelated_results_get_a_note_but_stay() -> None:
    """Two of three ads share no word with the query: the note says so and names the count."""
    note = relevance_note(_cards("سمند ال ایکس", "دنا پلاس", "پراید 111"), "سمند")
    assert note is not None and "۲ از ۳" not in note and "2 از 3" in note


def test_success_related_results_get_no_note() -> None:
    """"""
    assert relevance_note(_cards("پژو ۲۰۶", "پژو 206 تیپ ۲", "206 صندوقدار"), "پژو ۲۰۶") is None
    assert relevance_note(_cards("پژو ۲۰۶"), "سمند") is None  # too few ads to judge


async def test_success_compact_adds_the_note_under_the_table() -> None:
    """The wrapped tool keeps every ad and the footer carries the relevance line."""

    async def fake_tool(query: str | None = None) -> dict:
        """"""
        return {"ads": _cards("دنا", "پراید", "تیبا")}

    text = await compact(fake_tool)(query="سمند")
    assert text.count("(https://ring.ir/a/") == 3 and "🔎" in text and "به نظر من" in text


async def test_success_every_json_answer_carries_the_notice() -> None:
    """Statistics, one ad, place lists and the like are JSON: all carry the unofficial notice."""
    from ring_mcp.services.table import SIGNATURE

    async def ring_market() -> dict:
        """"""
        return {"stats": {}}

    async def ring_places() -> dict:
        """"""
        return {"places": []}

    assert SIGNATURE in await compact(ring_market)()
    assert SIGNATURE in await compact(ring_places)()
