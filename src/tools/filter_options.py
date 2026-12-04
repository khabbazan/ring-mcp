"""Allowed values of a select filter."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import Category, Page, filter_specs, fold, page_of, resolve_category, slim
from ..services.format import next_page_question
from ..services.result import ApiError


@tool("Filter options")
async def ring_filter_options(
    category: Category,
    filter: Annotated[str, Field(description="Filter key from ring_filters, e.g. 'brand'.", max_length=40)] = "brand",
    query: Annotated[str | None, Field(description="Text to look up, e.g. 'پژو'.", max_length=60)] = None,
    limit: Annotated[int, Field(ge=1, le=10)] = 10,
    page: Page = 1,
) -> dict[str, Any]:
    """Allowed values of a select filter (brands, years, colours...), searchable by Persian text.

    Pass the `value`s in `filters` of the search tools, e.g. {'brand': ['peugeot-parent']}. Next: ring_search.
    """
    code = (await resolve_category(category)).unwrap()
    if not code:
        raise ApiError("Give a category (see ring_categories); options differ per category.")
    spec = ((await filter_specs(code)).unwrap()).get(filter)
    if spec is None:
        raise ApiError(f"Category {code} has no filter '{filter}'. See ring_filters.")
    folded_query = fold(query or "")
    options = [
        {"value": value, "label": label}
        for value, label in spec.options
        if folded_query in fold(label) or folded_query in fold(value)
    ]
    shown, next_page = page_of(options, page, limit)
    return slim(
        {
            "filter": filter,
            "total": len(spec.options),
            "matching": len(options),
            "count": len(shown),
            "page": page,
            "next_page": next_page,
            "ask_user": next_page_question(next_page) if next_page else None,
            "options": shown,
        }
    )
