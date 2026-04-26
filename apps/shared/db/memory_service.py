from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.models import DecisionLog, ProjectMemory


async def get_memory(session: AsyncSession, project_id: UUID) -> ProjectMemory | None:
    return (
        await session.execute(
            select(ProjectMemory).where(ProjectMemory.project_id == project_id)
        )
    ).scalar_one_or_none()


async def upsert_memory(session: AsyncSession, project_id: UUID, *, content: str) -> None:
    stmt = (
        pg_insert(ProjectMemory)
        .values(project_id=project_id, content=content, updated_at=datetime.now(UTC))
        .on_conflict_do_update(
            index_elements=["project_id"],
            set_={"content": content, "updated_at": datetime.now(UTC)},
        )
    )
    await session.execute(stmt)
    await session.flush()


async def append_decision(
    session: AsyncSession,
    project_id: UUID,
    *,
    topic: str,
    decision: str,
    reason: str | None = None,
    draft_id: UUID | None = None,
) -> DecisionLog:
    row = DecisionLog(
        project_id=project_id,
        draft_id=draft_id,
        topic=topic,
        decision=decision,
        reason=reason,
    )
    session.add(row)
    await session.flush()
    return row


async def get_decisions(
    session: AsyncSession, project_id: UUID, *, limit: int = 20
) -> list[DecisionLog]:
    result = await session.execute(
        select(DecisionLog)
        .where(DecisionLog.project_id == project_id)
        .order_by(DecisionLog.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def build_llm_context(session: AsyncSession, project_id: UUID) -> str:
    mem = await get_memory(session, project_id)
    if mem is None:
        return ""

    decisions = await get_decisions(session, project_id, limit=20)
    parts = [mem.content.rstrip()]

    if decisions:
        lines = ["\n## Decisions Log (recent)"]
        for d in reversed(decisions):
            ts = d.created_at.strftime("%Y-%m-%d") if d.created_at else "?"
            reason_part = f": {d.reason}" if d.reason else ""
            lines.append(f"- {ts} {d.decision.upper()} [{d.topic}]{reason_part}")
        parts.append("\n".join(lines))

    return "\n\n".join(parts)
