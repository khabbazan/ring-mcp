"""Find provinces and cities."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services.core import Page, fold, page_of, rank, slim, zones
from ..services.format import next_page_question


@tool("Find places")
async def ring_places(
    query: Annotated[
        str | None,
        Field(description="Name or slug, e.g. 'مشهد', 'استان فارس', 'kar'. Omit for the provinces.", max_length=60),
    ] = None,
    limit: Annotated[int, Field(ge=1, le=10)] = 10,
    page: Page = 1,
) -> dict[str, Any]:
    """Provinces and cities of Ring (31 provinces, 1,173 cities) with ids and URL slugs.

    Search tools take the name directly; `استان <name>` searches the whole province. Next: ring_search.
    """
    rows = [zone for zone in (await zones()).unwrap() if zone["level"] in ("city", "province")]
    provinces = {zone["id"]: zone["title"] for zone in rows if zone["level"] == "province"}
    if query:
        folded_query = fold(query)
        hits = sorted(
            ((rank(folded_query, [fold(zone["title"]), zone["slug"]]), zone) for zone in rows),
            key=lambda scored_item: (scored_item[0], len(scored_item[1]["title"])),
        )
        matching = [zone for match_rank, zone in hits if match_rank < 9]
    else:
        matching = [zone for zone in rows if zone["level"] == "province"]
    picked, next_page = page_of(matching, page, limit)
    return slim(
        {
            "total": len(rows),
            "matching": len(matching),
            "count": len(picked),
            "page": page,
            "next_page": next_page,
            "ask_user": next_page_question(next_page) if next_page else None,
            "places": [slim({**zone, "province": provinces.get(zone["parent_id"])}) for zone in picked],
        }
    )
