"""Browse the category tree."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import Page, categories, match_categories, page_of, resolve_category, slim
from ..services.format import next_page_question


@tool("Browse categories")
async def ring_categories(
    query: Annotated[
        str | None, Field(description="Part of a category name or code: 'موبایل', 'apartment'.", max_length=60)
    ] = None,
    parent: Annotated[
        str | None,
        Field(description="List the children of this code, e.g. 'vehicles'. Omit for the 10 top-level categories."),
    ] = None,
    limit: Annotated[int, Field(ge=1, le=10)] = 10,
    page: Page = 1,
) -> dict[str, Any]:
    """The Ring category tree (240 nodes): code, Persian name, path and whether it is a leaf.

    Gives the `category` code for the search tools (`car` = cars and vans). Next: ring_filters.
    """
    flat = (await categories()).unwrap()
    if query:
        rows = match_categories(query, flat, 100)
    elif parent:
        code = (await resolve_category(parent)).unwrap()
        rows = [category for category in flat if category["parent"] == code]
    else:
        rows = [category for category in flat if category["level"] == 1]
    rows, next_page = page_of(rows, page, limit)
    return {
        "total_categories": len(flat),
        "count": len(rows),
        "page": page,
        "next_page": next_page,
        "ask_user": next_page_question(next_page) if next_page else None,
        "categories": [
            slim(
                {
                    "code": category["code"],
                    "name": category["name"],
                    "path": " > ".join(category["path"][:-1]),
                    "leaf": category["leaf"],
                }
            )
            for category in rows
        ],
    }
