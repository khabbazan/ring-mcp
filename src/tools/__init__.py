"""One module per MCP tool. Importing a module registers its tool (see `registry.py`); `server.py` imports this package."""

from . import (  # noqa: F401
    appraise,
    best_for_budget,
    categories,
    cheapest,
    compare,
    export,
    filter_options,
    filters,
    find_deals,
    market,
    new_since,
    places,
    post,
    posts,
    price_trend,
    search,
    similar,
    status,
    suggest,
    watch,
)
