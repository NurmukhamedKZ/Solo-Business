import hashlib
from typing import Protocol
from uuid import UUID

from fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tavily import AsyncTavilyClient

from apps.shared.config import get_settings
from apps.shared.db.models import ResearchSeen
from apps.shared.db.session import _get_factory


class _TavilyLike(Protocol):
    async def search(self, query: str, max_results: int = 5) -> dict: ...


def _hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:64]


class SearchService:
    def __init__(self, client: _TavilyLike):
        self.client = client

    async def search_dedup(
        self, session: AsyncSession, *, project_id: UUID, query: str, max_results: int = 5
    ) -> list[dict]:
        raw = await self.client.search(query=query, max_results=max_results)
        results = raw.get("results", [])
        if not results:
            return []
        hashes = [_hash(r["url"]) for r in results]
        existing_q = await session.execute(
            select(ResearchSeen.url_hash).where(
                ResearchSeen.project_id == project_id, ResearchSeen.url_hash.in_(hashes)
            )
        )
        seen = set(existing_q.scalars())
        new_results = [r for r, h in zip(results, hashes) if h not in seen]
        for r in new_results:
            session.add(ResearchSeen(
                project_id=project_id, url=r["url"], url_hash=_hash(r["url"])
            ))
        await session.commit()
        return new_results


# FastMCP wrapper
mcp = FastMCP("search-tavily")


def _service() -> SearchService:
    client = AsyncTavilyClient(api_key=get_settings().tavily_api_key)
    return SearchService(client=client)


@mcp.tool
async def search(project_id: str, query: str, max_results: int = 5) -> list[dict]:
    """Web search with project-scoped deduplication."""
    pid = UUID(project_id)
    async with _get_factory()() as s:
        return await _service().search_dedup(s, project_id=pid, query=query, max_results=max_results)


if __name__ == "__main__":
    mcp.run()
