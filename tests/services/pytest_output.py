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


async def test_success_every_tool_has_three_offers() -> None:
    """Each scenario (tool) has exactly three offers, so none can be forgotten when a tool is added."""
    from ring_mcp import tools  # noqa: F401  (importing registers every tool)
    from ring_mcp.registry import TOOLS
    from ring_mcp.services.offers import QUIET, offers_for

    assert all(len(offers_for(function.__name__)) == 3 for function, _ in TOOLS if function.__name__ not in QUIET)


async def test_success_a_table_shows_the_offers_above_the_notice() -> None:
    """The three bullets sit between the table and the notice, which stays the last line."""
    from ring_mcp.services.offers import offers_block
    from ring_mcp.services.table import SIGNATURE

    async def ring_search() -> dict:
        """"""
        return {"ads": _cards("دنا", "پراید", "تیبا")}

    text = await compact(ring_search)()
    assert offers_block("ring_search") in text and text.endswith(SIGNATURE)
    assert text.index("follow_up_options:") < text.rindex(SIGNATURE) and text.count("\n- ") == 3


async def test_success_a_json_answer_carries_the_offers() -> None:
    """Statistics and other JSON answers list the offers in a `follow_up_options` field."""
    import json

    async def ring_market() -> dict:
        """"""
        return {"stats": {}}

    assert len(json.loads(await compact(ring_market)())["follow_up_options"]) == 3


async def test_success_the_status_answer_has_no_notice_and_no_offers() -> None:
    """ring_status is a health check: its answer carries neither the notice nor the offers."""

    async def ring_status() -> dict:
        """"""
        return {"version": "x"}

    text = await compact(ring_status)()
    assert "توجه" not in text and "follow_up_options" not in text and "source_notice" not in text


async def test_success_offers_follow_the_number_of_ads_found() -> None:
    """No result, one ad and several ads each get their own three offers, under the fixed lead-in line."""
    from ring_mcp.services.offers import offers_for

    async def ring_search(count: int) -> dict:
        """"""
        return {"ads": _cards(*["مبل"] * count)}

    none = await compact(ring_search)(count=0)
    one = await compact(ring_search)(count=1)
    many = await compact(ring_search)(count=3)
    assert "بازتر کنم" in none and offers_for("ring_search", "one")[0] in one and "کنار هم مقایسه" in many
    assert all("follow_up_options:" in text and text.count("\n- ") == 3 for text in (none, one, many))


def test_success_offers_follow_the_situation_of_every_kind_of_answer() -> None:
    """Each tool picks its offers from what its answer holds: nothing found, a thin sample, a low price..."""
    from ring_mcp.services.offers import VARIANTS, offers_for, state_of

    cases = [
        ("ring_places", {"count": 0}, {}, "none"),
        ("ring_categories", {"count": 0}, {}, "none"),
        ("ring_filters", {"count": 0}, {}, "none"),
        ("ring_filter_options", {"count": 0}, {}, "none"),
        ("ring_suggest", {"categories": [], "businesses": []}, {}, "none"),
        ("ring_market", {"priced": 0}, {}, "none"),
        ("ring_market", {"priced": 3}, {}, "thin"),
        ("ring_market", {"priced": 30}, {}, None),
        ("ring_appraise", {"verdict": "insufficient comparables"}, {}, "thin"),
        ("ring_appraise", {"verdict": "well below market"}, {}, "low"),
        ("ring_appraise", {"verdict": "above market"}, {}, "high"),
        ("ring_appraise", {"verdict": "fair"}, {}, None),
        ("ring_watch", {"count": 0}, {"action": "list"}, "empty"),
        ("ring_watch", {"id": "a"}, {"action": "create"}, "created"),
        ("ring_watch", {"deleted": "a"}, {"action": "delete"}, "deleted"),
        ("ring_watch", {"checked": 1, "new_ads": 0}, {"action": "check"}, "nothing_new"),
        ("ring_watch", {"checked": 1, "new_ads": 4}, {"action": "check"}, None),
        ("ring_price_trend", {"points": 1}, {}, "first"),
        ("ring_posts", {"ads": [{"id": "a", "error": "x"}]}, {}, "errors"),
        ("ring_new_since", {"ads": []}, {}, "none"),
        ("ring_export", {"rows": 0}, {}, "none"),
        ("ring_cheapest", {"ads": []}, {}, "none"),
        ("ring_cheapest", {"ads": _cards("a"), "next_page": 2}, {"limit": 1}, None),  # one shown, more exist
        ("ring_search", {"ads": _cards("a"), "next_cursor": "c"}, {"limit": 1}, None),
        ("ring_cheapest", {"ads": _cards("a")}, {}, "one"),
        ("ring_search", {"ads": _cards("a")}, {"limit": 1}, None),  # the cap, not the search, made it one ad
        ("ring_post", {"id": "a"}, {}, None),
        ("ring_compare", {"ads": []}, {}, None),
    ]
    for name, data, arguments, expected in cases:
        assert state_of(name, data, arguments) == expected, (name, data)
        assert len(offers_for(name, expected)) == 3
    assert all(len(offers) == 3 for offers in VARIANTS.values())


def test_success_offers_are_filled_with_the_item_and_the_place() -> None:
    """The search text and the place come into the offers; without an item the «…» phrase disappears."""
    from ring_mcp.services.offers import context_of, offers_for

    context = context_of({}, {"query": "مبل هفت نفره", "place": "مشهد"})
    filled = " ".join(offers_for("ring_search", None, context))
    assert "«مبل هفت نفره»" in filled and "مشهد" in filled and "{" not in filled
    bare = " ".join(offers_for("ring_search", None, context_of({}, {})))
    assert "«" not in bare and "{" not in bare and "کل ایران" in bare


def test_success_no_offer_keeps_a_placeholder_in_any_state() -> None:
    """Every offer of every tool and state comes out without a `{...}` left in it."""
    from ring_mcp.services.offers import OFFERS, VARIANTS, offers_for

    context = {"what": "پراید", "place": "کرج"}
    for name, state in [(n, None) for n in OFFERS] + list(VARIANTS):
        for text in offers_for(name, state, context) + offers_for(name, state, {}):
            assert "{" not in text and "}" not in text, (name, state, text)


async def test_success_a_healthy_status_is_ready_to_show_with_the_examples() -> None:
    """A reachable Ring gives a Persian markdown answer whose last bullets are the three example requests."""
    from ring_mcp.tools import status

    async def ring_status() -> dict:
        """"""
        return {
            "example_requests": status.EXAMPLES,
            "version": "1",
            "ring": {"ok": True, "latency_ms": 400},
            "proxy": False,
            "watches": 1,
            "price_histories": 5,
        }

    text = await compact(ring_status)()
    assert all(f"- {example}" in text for example in status.EXAMPLES) and "400" in text and "توجه" not in text
