"""This module provides tests for the prompt templates.

The following test cases are included:
    - test_success_prompts_are_listed
    - test_success_find_deal_with_a_budget_names_the_budget_tool
    - test_success_find_deal_without_a_budget_names_the_deals_tool
"""

from mcp import Client


async def test_success_prompts_are_listed(client: Client) -> None:
    """"""
    names = {prompt.name for prompt in (await client.list_prompts()).prompts}
    assert names == {"ring_find_deal", "ring_appraise_ad", "ring_watch_search"}


async def test_success_find_deal_with_a_budget_names_the_budget_tool(client: Client) -> None:
    """"""
    prompt = await client.get_prompt("ring_find_deal", {"item": "پژو 206", "budget": "500000000"})
    assert "ring_best_for_budget" in prompt.messages[0].content.text


async def test_success_find_deal_without_a_budget_names_the_deals_tool(client: Client) -> None:
    """"""
    prompt = await client.get_prompt("ring_find_deal", {"item": "پژو 206"})
    assert "ring_find_deals" in prompt.messages[0].content.text
