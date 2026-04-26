from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.models import Draft
from apps.shared.db.session import _get_factory


class InvalidTransitionError(Exception):
    pass


_ALLOWED: dict[str, set[str]] = {
    "pending": {"approved", "rejected"},
    "approved": {"published", "failed"},
    "rejected": set(),
    "published": set(),
    "failed": {"approved"},  # allow retry
}


async def enqueue_draft(
    session: AsyncSession,
    *,
    project_id: UUID,
    run_id: UUID,
    channel: str,
    topic: str,
    content: dict,
    hypothesis_tag: str | None = None,
    utm_link_id: UUID | None = None,
) -> UUID:
    d = Draft(
        id=uuid4(),
        project_id=project_id,
        run_id=run_id,
        channel=channel,
        status="pending",
        topic=topic,
        content=content,
        hypothesis_tag=hypothesis_tag,
        utm_link_id=utm_link_id,
    )
    session.add(d)
    await session.commit()
    return d.id


async def list_pending(session: AsyncSession, project_id: UUID) -> list[Draft]:
    result = await session.execute(
        select(Draft)
        .where(Draft.project_id == project_id, Draft.status == "pending")
        .order_by(Draft.created_at.desc())
    )
    return list(result.scalars())


def _transition(current: str, target: str) -> None:
    if target not in _ALLOWED.get(current, set()):
        raise InvalidTransitionError(f"Cannot move from {current} to {target}")


async def approve(session: AsyncSession, draft_id: UUID, *, edited_content: dict | None) -> None:
    d = await session.get(Draft, draft_id)
    if d is None:
        raise ValueError(f"draft {draft_id} not found")
    _transition(d.status, "approved")
    d.status = "approved"
    d.decided_at = datetime.now(UTC)
    if edited_content is not None:
        d.edited_content = edited_content
    await session.commit()


async def reject(session: AsyncSession, draft_id: UUID, *, reason: str) -> None:
    d = await session.get(Draft, draft_id)
    if d is None:
        raise ValueError(f"draft {draft_id} not found")
    _transition(d.status, "rejected")
    d.status = "rejected"
    d.ceo_notes = reason
    d.decided_at = datetime.now(UTC)
    await session.commit()


async def mark_published(session: AsyncSession, draft_id: UUID, *, external_id: str) -> None:
    d = await session.get(Draft, draft_id)
    if d is None:
        raise ValueError(f"draft {draft_id} not found")
    _transition(d.status, "published")
    d.status = "published"
    d.external_id = external_id
    d.published_at = datetime.now(UTC)
    await session.commit()


# ---------- FastMCP wrapper ----------
mcp = FastMCP("queue-postgres")


async def _with_session(coro_factory):
    async with _get_factory()() as s:
        return await coro_factory(s)


@mcp.tool
async def mcp_enqueue_draft(
    project_id: str,
    run_id: str,
    channel: str,
    topic: str,
    content: dict,
    hypothesis_tag: str | None = None,
    utm_link_id: str | None = None,
) -> dict:
    pid = UUID(project_id)
    rid = UUID(run_id)
    uid = UUID(utm_link_id) if utm_link_id else None
    draft_id = await _with_session(
        lambda s: enqueue_draft(
            s,
            project_id=pid,
            run_id=rid,
            channel=channel,
            topic=topic,
            content=content,
            hypothesis_tag=hypothesis_tag,
            utm_link_id=uid,
        )
    )
    return {"ok": True, "draft_id": str(draft_id)}


@mcp.tool
async def mcp_list_pending(project_id: str) -> list[dict]:
    pid = UUID(project_id)
    rows = await _with_session(lambda s: list_pending(s, pid))
    return [
        {
            "id": str(d.id),
            "channel": d.channel,
            "topic": d.topic,
            "content": d.content,
            "hypothesis_tag": d.hypothesis_tag,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in rows
    ]


@mcp.tool
async def mcp_approve(draft_id: str, edited_content: dict | None = None) -> dict:
    await _with_session(lambda s: approve(s, UUID(draft_id), edited_content=edited_content))
    return {"ok": True}


@mcp.tool
async def mcp_reject(draft_id: str, reason: str) -> dict:
    await _with_session(lambda s: reject(s, UUID(draft_id), reason=reason))
    return {"ok": True}


@mcp.tool
async def mcp_mark_published(draft_id: str, external_id: str) -> dict:
    await _with_session(lambda s: mark_published(s, UUID(draft_id), external_id=external_id))
    return {"ok": True}


if __name__ == "__main__":
    mcp.run()
