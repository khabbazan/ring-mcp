"""Watch a search for new ads."""

NAME = "ring_watch_search"
TITLE = "Watch a Ring search"
DESCRIPTION = "Save a search and report only the ads that appeared since the last check."


def prompt(item: str, place: str = "سراسر ایران") -> str:
    """The starting message for watching a search."""
    return (
        f"Watch Ring for new «{item}» ads in {place}.\n"
        "1. ring_suggest for the category, then ring_watch action='create' with a narrow query.\n"
        "2. Whenever I ask, ring_watch action='check' and list only the new ads with price, age and link.\n"
        "Nothing runs by itself: tell me to ask again later."
    )
