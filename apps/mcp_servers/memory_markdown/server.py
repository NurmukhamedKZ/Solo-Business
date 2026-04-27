"""Memory MCP server — PostgreSQL backed.

Tools:
  get_memory(project_slug)                              → str
  save_memory(project_slug, content)                    → {"ok": True}
  get_decisions(project_slug, limit)                    → list[dict]
  append_decision(project_slug, topic, decision, reason) → {"ok": True}
"""
import asyncio

from fastmcp import FastMCP
from sqlalchemy import select

from apps.shared.db.memory_service import (
    append_decision as db_append_decision,
    get_decisions as db_get_decisions,
    get_memory as db_get_memory,
    upsert_memory,
)
from apps.shared.db.models import Project
from apps.shared.db.session import _get_factory

mcp = FastMCP("memory-postgres")


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


@mcp.tool
def get_memory(project_slug: str) -> str:
    """Return the full memory content for a project."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                return ""
            row = await db_get_memory(session, pid)
            return row.content if row else ""
    return _run(_inner())


@mcp.tool
def save_memory(project_slug: str, content: str) -> dict:
    """Replace the full memory content for a project."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                raise ValueError(f"Project {project_slug!r} not found")
            await upsert_memory(session, pid, content=content)
            await session.commit()
    _run(_inner())
    return {"ok": True}


@mcp.tool
def get_decisions(project_slug: str, limit: int = 20) -> list[dict]:
    """Return recent decisions for a project."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                return []
            rows = await db_get_decisions(session, pid, limit=limit)
            return [
                {
                    "topic": r.topic,
                    "decision": r.decision,
                    "reason": r.reason,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
    return _run(_inner())


@mcp.tool
def append_decision(
    project_slug: str, topic: str, decision: str, reason: str = ""
) -> dict:
    """Record an approve or reject decision."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                raise ValueError(f"Project {project_slug!r} not found")
            await db_append_decision(
                session, pid, topic=topic, decision=decision, reason=reason or None
            )
            await session.commit()
    _run(_inner())
    return {"ok": True}


if __name__ == "__main__":
    mcp.run()
