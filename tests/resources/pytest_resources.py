"""This module provides tests for the resources.

The following test cases are included:
    - test_success_resources_are_listed
    - test_success_guide_lists_the_workflow
    - test_success_categories_resource_lists_top_level_categories
    - test_success_provinces_resource_lists_provinces
"""

import json

from mcp import Client


async def test_success_resources_are_listed(client: Client) -> None:
    """"""
    uris = {str(resource.uri) for resource in (await client.list_resources()).resources}
    assert uris == {"ring://guide", "ring://categories", "ring://provinces"}


async def test_success_guide_lists_the_workflow(client: Client) -> None:
    """"""
    guide = await client.read_resource("ring://guide")
    assert "ring_search" in guide.contents[0].text


async def test_success_categories_resource_lists_top_level_categories(client: Client, reference_api) -> None:
    """"""
    resource = await client.read_resource("ring://categories")
    assert json.loads(resource.contents[0].text)


async def test_success_provinces_resource_lists_provinces(client: Client, reference_api) -> None:
    """"""
    resource = await client.read_resource("ring://provinces")
    assert all(province["slug"] for province in json.loads(resource.contents[0].text))
