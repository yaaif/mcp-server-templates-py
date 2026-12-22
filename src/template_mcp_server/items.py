"""The sample domain: a catalog of items. Replace it with yours."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

from .errors import CodedToolError, ErrorCode
from .upstream import UpstreamClient


class Item(BaseModel):
    id: str
    name: str


class ItemPage(BaseModel):
    items: list[Item]
    next_cursor: str | None = Field(default=None, description="set when more items are available")


class ItemStore(Protocol):
    """What the tools need from the outside world. Small, so tests need no network."""

    async def list(self, query: str, cursor: str, limit: int) -> ItemPage: ...


class HTTPItemStore:
    """Reads items from UPSTREAM_BASE_URL."""

    def __init__(self, client: UpstreamClient) -> None:
        self._client = client

    async def list(self, query: str, cursor: str, limit: int) -> ItemPage:
        params = {"limit": str(limit), "query": query, "cursor": cursor}
        data = await self._client.get_json("/items", {key: value for key, value in params.items() if value})
        return ItemPage.model_validate(data)


class MemoryItemStore:
    """Serves fixed items when no upstream is configured. The cursor is an offset."""

    def __init__(self, names: tuple[str, ...] = ("Bearing", "Gasket", "Gear")) -> None:
        self._items = [Item(id=str(number), name=name) for number, name in enumerate(names, start=1)]

    async def list(self, query: str, cursor: str, limit: int) -> ItemPage:
        if cursor and not cursor.isdecimal():
            raise CodedToolError(ErrorCode.INVALID_INPUT, "cursor is not valid")
        start = int(cursor or 0)
        matches = [item for item in self._items if query.lower() in item.name.lower()]
        end = start + limit
        return ItemPage(items=matches[start:end], next_cursor=str(end) if end < len(matches) else None)
