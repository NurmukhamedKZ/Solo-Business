"""Plan 1: in-process re-exports of MCP server pure-Python entry points.

In Plan 6 we may swap to a remote FastMCP client. This module is the
single import surface so individual nodes don't depend on package paths.
"""

from apps.mcp_servers.memory_markdown.server import MemoryStore
from apps.mcp_servers.publisher_x.server import PublishError, XPublisher
from apps.mcp_servers.queue_postgres.server import (
    approve,
    enqueue_draft,
    list_pending,
    mark_published,
    reject,
)
from apps.mcp_servers.search_tavily.server import SearchService
from apps.mcp_servers.shortener_utm.server import create_short, get_clicks

__all__ = [
    "MemoryStore",
    "PublishError",
    "SearchService",
    "XPublisher",
    "approve",
    "create_short",
    "enqueue_draft",
    "get_clicks",
    "list_pending",
    "mark_published",
    "reject",
]
