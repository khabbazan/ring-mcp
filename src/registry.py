"""Collects tool functions from the tool modules; server.py registers them."""

from collections.abc import Callable
from typing import Any

TOOLS: list[tuple[Callable[..., Any], str]] = []
LOCAL: set[Callable[..., Any]] = set()  # tools that write a local state file (never anything on Ring)


def tool(title: str, *, local: bool = False) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Mark an async function as an MCP tool with a human-readable title."""

    def register(function: Callable[..., Any]) -> Callable[..., Any]:
        """Record the function and its title."""
        TOOLS.append((function, title))
        if local:
            LOCAL.add(function)
        return function

    return register
