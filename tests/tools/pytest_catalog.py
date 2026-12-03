"""This module provides tests for the catalog tools `ring_places`, `ring_categories`, `ring_filter_options` and
`ring_suggest`.

The following test cases are included:
    - test_success_places_finds_a_province
    - test_success_categories_lists_the_children_of_a_parent
    - test_success_filter_options_lists_values_with_labels
    - test_success_suggest_removes_duplicate_categories
"""


async def test_success_places_finds_a_province(client, reference_api) -> None:
    """"""
    result = await client.call_tool("ring_places", {"query": "استان خراسان"})
    assert result.structured_content["places"][0]["level"] == "province"


async def test_success_categories_lists_the_children_of_a_parent(client, reference_api) -> None:
    """"""
    result = await client.call_tool("ring_categories", {"parent": "rent-residential"})
    assert [category["code"] for category in result.structured_content["categories"]] == ["rent-apartment"]


async def test_success_filter_options_lists_values_with_labels(client, reference_api) -> None:
    """"""
    result = await client.call_tool("ring_filter_options", {"category": "car", "filter": "gearbox_type"})
    assert {"value": "automatic", "label": "اتوماتیک"} in result.structured_content["options"]


async def test_success_suggest_removes_duplicate_categories(client, reference_api) -> None:
    """"""
    reference_api["/api/v1/search/suggestion"] = {
        "similar": None,
        "businesses": [],
        "in_categories": [],
        "categories": [{"code": "car", "name": "x"}, {"code": "car", "name": "x"}],
    }
    result = await client.call_tool("ring_suggest", {"query": "پژو"})
    assert len(result.structured_content["categories"]) == 1


async def test_success_lists_show_ten_and_ask_before_the_next_page(fake_api) -> None:
    """Places page by 10 and end with the question for the user."""
    from ring_mcp.tools.places import ring_places

    fake_api["/api/v1/zones"] = {
        "results": [
            {
                "id": f"p{index}",
                "title": f"استان {index}",
                "slug": f"province-{index}",
                "level": "province",
                "parent_id": None,
            }
            for index in range(25)
        ]
    }
    first = await ring_places()
    assert first["count"] == 10 and first["next_page"] == 2 and "آیا صفحه بعدی" in first["ask_user"]
    second = await ring_places(page=2)
    assert {place["id"] for place in second["places"]}.isdisjoint({place["id"] for place in first["places"]})
    assert (await ring_places(page=3))["count"] == 5
