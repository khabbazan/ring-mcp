"""Read-only reference data the client can attach to a conversation."""

from mcp.server import MCPServer

from . import categories, guide, provinces


def register(mcp: MCPServer) -> None:
    """Register every resource on the server."""
    mcp.resource("ring://guide", name="guide", title="Ring MCP guide", mime_type="text/markdown")(guide.read)
    mcp.resource(
        "ring://categories", name="categories", title="Top-level Ring categories", mime_type="application/json"
    )(categories.read)
    mcp.resource("ring://provinces", name="provinces", title="Ring provinces", mime_type="application/json")(
        provinces.read
    )
