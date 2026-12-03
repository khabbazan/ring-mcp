"""Is an ad fairly priced."""

NAME = "ring_appraise_ad"
TITLE = "Is this Ring ad fairly priced"
DESCRIPTION = "Check an ad's price against similar ads and say whether to buy, negotiate or skip."


def prompt(ad: str) -> str:
    """The starting message for checking one ad's price."""
    return (
        f"Is the Ring ad «{ad}» (id or ring.ir/a/<id> link) fairly priced?\n"
        "1. ring_post for the details and ring_appraise with its id for the percentile and fair band.\n"
        "2. ring_similar and ring_compare with the closest ads.\n"
        "Say whether to buy, negotiate (give a target price in Toman) or skip. Asking prices only: say what could not be compared."
    )
