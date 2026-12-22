"""This server's MCP tools. Replace the samples with your own."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from .caller import current_caller
from .items import ItemPage, ItemStore

INSTRUCTIONS = "Sample YAA\\F MCP server. Use template_list_items to look up catalog items."

# For tools that change nothing. A tool that writes must say so: set destructive_hint,
# and idempotent_hint when repeating a call is safe.
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


class Pong(BaseModel):
    message: str
    tenant_id: str
    timestamp: datetime


class Echo(BaseModel):
    text: str
    length: int = Field(description="number of characters")


def register_tools(server: MCPServer, items: ItemStore) -> None:
    """Add every tool to the server. Pass in the clients your tools need."""

    @server.tool(title="Ping", annotations=READ_ONLY)
    async def template_ping(
        message: Annotated[str, Field(description="text to return instead of pong")] = "pong",
    ) -> Pong:
        """Check that this MCP server is reachable. Returns the tenant the call was made for."""
        return Pong(message=message, tenant_id=current_caller().tenant_id, timestamp=datetime.now(UTC))

    @server.tool(title="Echo text", annotations=READ_ONLY)
    async def template_echo(
        text: Annotated[str, Field(description="text to return", min_length=1)],
    ) -> Echo:
        """Return the given text and its length in characters."""
        return Echo(text=text, length=len(text))

    @server.tool(title="List catalog items", annotations=READ_ONLY)
    async def template_list_items(
        query: Annotated[str, Field(description="only return items whose name contains this text")] = "",
        cursor: Annotated[str, Field(description="next_cursor from the previous page")] = "",
        limit: Annotated[int, Field(description="items per page", ge=1, le=100)] = 20,
    ) -> ItemPage:
        """List catalog items, optionally filtered by name.

        Returns one page; pass next_cursor back as cursor to read the next page.
        """
        return await items.list(query.strip(), cursor, limit)
