"""List a category's filters."""

from typing import Any

from ..registry import tool
from ..services.core import Category, filter_specs, resolve_category, slim
from ..services.result import ApiError, Err, Ok


@tool("Category filters")
async def ring_filters(category: Category) -> dict[str, Any]:
    """Every filter a category supports: key, kind, Persian label, unit and the allowed option values.

    Pass keys in `filters` of the search tools. Kinds: range ({'min','max'}), select (list of option values),
    switch (true). Long option lists (brands) are cut: use ring_filter_options.
    """
    code = (await resolve_category(category)).unwrap()
    if not code:
        raise ApiError("Give a category (see ring_categories); filters differ per category.")
    match await filter_specs(code):
        case Err():
            raise ApiError(f"Category '{code}' has no filter form (use a leaf category, see ring_categories).")
        case Ok(specs):
            pass
    out = []
    for spec in specs.values():
        options = [f"{value}={label}" if label != value else value for value, label in spec.options]
        out.append(
            slim(
                {
                    "key": spec.key,
                    "kind": spec.kind,
                    "label": spec.label,
                    "unit": spec.unit,
                    "options": options[:25],
                    "more_options": len(options) - 25 if len(options) > 25 else None,
                    "suggested_ranges": spec.steps[:5],
                    "note": "پشتیبانی نمی‌شود: از `place` استفاده کن" if spec.kind == "location" else None,
                }
            )
        )
    return {"category": code, "count": len(out), "filters": out}
