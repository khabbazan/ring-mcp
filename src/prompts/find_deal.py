"""Find the best deal for a product."""

NAME = "ring_find_deal"
TITLE = "Find a deal on Ring"
DESCRIPTION = "Find the best-priced ads for a product, optionally within a budget and a place."


def prompt(item: str, place: str = "سراسر ایران", budget: str = "") -> str:
    """The starting message for finding deals on a product."""
    limit = f" with a budget of {budget} Toman" if budget else ""
    return (
        f"Find the best deals on Ring for «{item}» in {place}{limit}.\n"
        "1. ring_suggest to get the category code, then ring_filters / ring_filter_options if a brand or model filter helps.\n"
        "2. ring_market for the going price, then "
        + ("ring_best_for_budget" if budget else "ring_find_deals")
        + " with a narrow query.\n"
        "3. ring_post on the 2-3 best ads and ring_compare them. Skip ads marked `suspect_price` or `too_good`.\n"
        "Answer with the ad links, prices in Toman, and what to check with the seller."
    )
