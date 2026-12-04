"""Static usage guide."""

from ..services.offers import OFFERS_RULE
from ..services.table import RULE

GUIDE = """\
# Ring MCP guide

1. Find codes: ring_places (place), ring_categories / ring_suggest (category).
2. Search: ring_search. Filters: ring_filters lists keys, ring_filter_options lists values.
3. Prices: ring_cheapest, ring_best_for_budget, ring_find_deals, ring_market, ring_appraise.
4. Ads: ring_post, ring_posts, ring_compare, ring_similar.
5. Monitor: ring_new_since, ring_watch, ring_price_trend (local file only).

Ring sorts newest first only: price tools rank the pages fetched in the call. Prices are asking prices in Toman.
"""


def read() -> str:
    """The usage guide as markdown."""
    return f"{GUIDE}\n{RULE}\n{OFFERS_RULE}\n"
