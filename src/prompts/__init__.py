"""Prompt templates: ready-made starting messages that tell the model which Ring tools to use, in which order."""

import functools

from mcp.server import MCPServer

from ..services.table import RULE
from . import appraise_ad, find_deal, watch_search


def register(mcp: MCPServer) -> None:
    """Register every prompt on the server."""
    for module in (find_deal, appraise_ad, watch_search):
        mcp.prompt(name=module.NAME, title=module.TITLE, description=module.DESCRIPTION)(_with_rule(module.prompt))


def _with_rule(function):
    """The prompt text followed by the rule that the unofficial notice must end the final answer."""

    @functools.wraps(function)
    def prompt(*arguments, **keyword_arguments) -> str:
        """"""
        return f"{function(*arguments, **keyword_arguments)}\n\n{RULE}"

    return prompt
