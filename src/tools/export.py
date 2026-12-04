"""Export ads as CSV or JSON lines."""

import csv
import io
import json
from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services.core import (
    Category,
    Exclude,
    Filters,
    HasImage,
    Keywords,
    MaxAge,
    MaxDeposit,
    MaxPrice,
    MinDeposit,
    MinPrice,
    Neighbourhoods,
    Pages,
    Place,
    QueryText,
    build_query,
    fetch_cards,
    make_keep,
    slim,
)

_COLUMNS = ["id", "title", "price", "deposit", "rent", "zone", "published_at", "photos", "seller_type", "info", "url"]


@tool("Export ads")
async def ring_export(
    place: Place = "سراسر ایران",
    category: Category = None,
    query: QueryText = None,
    min_price: MinPrice = None,
    max_price: MaxPrice = None,
    min_deposit: MinDeposit = None,
    max_deposit: MaxDeposit = None,
    has_image: HasImage = None,
    filters: Filters = None,
    max_age_hours: MaxAge = None,
    keywords: Keywords = None,
    exclude: Exclude = None,
    neighbourhoods: Neighbourhoods = None,
    format: Annotated[Literal["csv", "jsonl"], Field(description="'csv' or 'jsonl' (one JSON ad per line).")] = "csv",
    pages: Pages = 4,
    limit: Annotated[int, Field(ge=1, le=300, description="Max rows.")] = 100,
) -> dict[str, Any]:
    """The ads of a search as CSV or JSON lines text, ready to save to a spreadsheet or analyse.

    Columns: id, title, price, deposit, rent, zone, published_at, photos, seller_type, info, url. Text in `data`. Specs of goods are not in it: ring_post / ring_compare.
    """
    search_query = (await build_query(
        place, category, query, min_price=min_price, max_price=max_price, min_deposit=min_deposit,
        max_deposit=max_deposit, has_image=has_image, filters=filters,
    )).unwrap()  # fmt: skip
    got = (
        await fetch_cards(
            search_query, pages=pages, want=limit, keep=make_keep(max_age_hours, keywords, exclude, neighbourhoods)
        )
    ).unwrap()
    rows = got["cards"][:limit]
    if format == "jsonl":
        text = "\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows)
    else:
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=_COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        text = buffer.getvalue()
    return slim(
        {**search_query.head(), "format": format, "rows": len(rows), "next_cursor": got["next_cursor"], "data": text}
    )
