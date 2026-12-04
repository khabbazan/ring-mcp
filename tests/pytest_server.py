"""This module provides tests for the server setup: the tool list and its documentation.

The following test cases are included:
    - test_success_every_tool_is_read_only_except_the_local_state_tools
    - test_success_readme_tool_tables_match_the_served_tools
    - test_success_the_notice_rule_is_in_every_tool_prompt_and_the_guide
"""

import re
from pathlib import Path


async def test_success_every_tool_is_read_only_except_the_local_state_tools(client) -> None:
    """"""
    tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert len(tools) == 20 and all(name.startswith("ring_") for name in tools)
    local_tools = {name for name, tool in tools.items() if not tool.annotations.read_only_hint}
    assert local_tools == {"ring_watch", "ring_price_trend"}
    assert all(tool.output_schema is None for tool in tools.values())


async def test_success_readme_tool_tables_match_the_served_tools(client) -> None:
    """"""
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    tools_section = readme.split("## Tools", 1)[1].split("## Prompts and resources", 1)[0]
    documented = set(re.findall(r"^\| `(ring_\w+)` \|", tools_section, re.MULTILINE))
    served = {tool.name for tool in (await client.list_tools()).tools}
    assert documented == served


async def test_success_the_notice_rule_is_in_every_tool_prompt_and_the_guide(client) -> None:
    """The «show this line, never drop it» rule is stated in every tool description, prompt and the guide."""
    from ring_mcp.server import INSTRUCTIONS
    from ring_mcp.services.offers import OFFERS_RULE, STATUS_RULE
    from ring_mcp.services.table import COMPARE_RULE, RULE, SIGNATURE

    tools = (await client.list_tools()).tools
    answering = [tool for tool in tools if tool.name != "ring_status"]  # the status check is quiet
    assert answering and all(RULE in (tool.description or "") for tool in answering)
    assert all(OFFERS_RULE in (tool.description or "") for tool in answering)
    status = next(tool.description for tool in tools if tool.name == "ring_status")
    assert RULE not in status and STATUS_RULE in status  # the status check is quiet but must show its examples
    assert STATUS_RULE in INSTRUCTIONS
    compare = next(tool.description for tool in tools if tool.name == "ring_compare")
    assert COMPARE_RULE in compare and COMPARE_RULE in INSTRUCTIONS  # the seller texts are raw material
    assert all(COMPARE_RULE not in tool.description for tool in tools if tool.name != "ring_compare")
    for prompt in (await client.list_prompts()).prompts:
        arguments = {argument.name: "x" for argument in prompt.arguments or [] if argument.required}
        assert RULE in (await client.get_prompt(prompt.name, arguments)).messages[0].content.text
    assert SIGNATURE in (await client.read_resource("ring://guide")).contents[0].text
