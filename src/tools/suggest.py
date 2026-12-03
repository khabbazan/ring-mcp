"""Search-box suggestions."""

import json
from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import categories, slim
from ..services.http import api


@tool("Search suggestions")
async def ring_suggest(
    query: Annotated[
        str, Field(min_length=2, max_length=80, description="Text as typed in the Ring search box, e.g. 'پژو'.")
    ],
) -> dict[str, Any]:
    """What Ring's search box suggests for some text: matching categories and business accounts.

    Use to find `category` and `query` from a product name. Next: ring_search.
    """
    data = (await api("/search/suggestion", [("q", query)])).unwrap()
    category_entries = data.get("categories") or data.get("in_categories") or []
    flat = {category_entry["code"]: category_entry for category_entry in (await categories()).unwrap()}

    def one(category_entry: Any) -> dict[str, Any]:
        """One suggested category as a dict."""
        if isinstance(category_entry, dict):
            code = category_entry.get("code") or category_entry.get("category_code") or ""
            return slim(
                {
                    "code": code,
                    "name": category_entry.get("name") or category_entry.get("title") or flat.get(code, {}).get("name"),
                }
            )
        return {"text": str(category_entry)}

    return slim(
        {
            "query": query,
            "similar": data.get("similar"),
            "categories": list(
                {json.dumps(entry, sort_keys=True): entry for entry in map(one, category_entries)}.values()
            ),
            "businesses": [
                slim(
                    {
                        "id": business.get("id"),
                        "handle": business.get("handle"),
                        "title": business.get("title"),
                        "type": business.get("type"),
                    }
                )
                for business in data.get("businesses") or []
            ],
        }
    )
