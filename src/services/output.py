"""How tool results are sent: a Persian table for an ad list, otherwise one compact JSON text block."""

import functools
import json

from .core import relevance_note
from .offers import QUIET, context_of, offers_block, offers_for, state_of
from .table import SIGNATURE, render

_AD_LISTS = ("ads", "best_value", "closest_to_budget", "deals")


def _rows(data):
    """Trim ad rows (dicts with an `id` and `title`): no `published_at` next to `age_h`, no false or empty flags."""
    if isinstance(data, list):
        return [_rows(value) for value in data]
    if not isinstance(data, dict):
        return data
    row = "id" in data and "title" in data and "url" in data
    out = {}
    for key, value in data.items():
        if row and (
            (key == "published_at" and "age_h" in data) or value is None or value is False or value == "" or value == []
        ):
            continue
        out[key] = _rows(value)
    return out


def compact(function):
    """Return the tool result as a markdown table when it lists ads, else as one compact JSON text block."""

    @functools.wraps(function)
    async def run(*arguments, **keyword_arguments):
        """"""
        data = await function(*arguments, **keyword_arguments)
        if isinstance(data, dict) and keyword_arguments.get("query"):
            shown = [card for key in _AD_LISTS for card in data.get(key) or []]
            if note := relevance_note(shown, keyword_arguments["query"]):
                data["relevance_note"] = note
        name = function.__name__
        if name in QUIET:
            return json.dumps(_rows(data), ensure_ascii=False, separators=(",", ":"))
        state = None
        if isinstance(data, dict):
            state = state_of(name, data, keyword_arguments)
            context = context_of(data, keyword_arguments)
            if offers := offers_for(name, state, context):
                data["follow_up_options"] = offers
            data["source_notice"] = SIGNATURE
        if text := render(data):  # the offers go above the notice, which stays the last line
            block = offers_block(name, state, context)
            return text[: -len(SIGNATURE)] + (block + "\n\n" if block else "") + f"source_notice: {SIGNATURE}"
        return json.dumps(_rows(data), ensure_ascii=False, separators=(",", ":"))

    return run
