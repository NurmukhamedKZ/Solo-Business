from datetime import date
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_bearer
from apps.worker.graphs.publish import publish_approved_draft
from apps.worker.mcp_client import MemoryStore
from apps.worker.mcp_client import approve as approve_db
from apps.worker.mcp_client import list_pending
from apps.worker.mcp_client import reject as reject_db
from apps.shared.config import get_settings
from apps.shared.db.models import Draft, Project
from apps.shared.db.session import _get_factory


router = APIRouter(prefix="/api/projects/{slug}", dependencies=[Depends(require_bearer)])


class ApproveBody(BaseModel):
    edited_content: dict | None = None


class RejectBody(BaseModel):
    reason: str


async def _get_project(session: AsyncSession, slug: str) -> Project:
    proj = (await session.execute(select(Project).where(Project.slug == slug))).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")
    return proj


@router.get("/drafts")
async def list_drafts(slug: str) -> dict:
    async with _get_factory()() as session:
        proj = await _get_project(session, slug)
        rows = await list_pending(session, proj.id)
        return {
            "drafts": [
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
        }


@router.post("/drafts/{draft_id}/approve")
async def approve_draft(
    slug: str,
    draft_id: UUID,
    body: ApproveBody,
    bg: BackgroundTasks,
) -> dict:
    async with _get_factory()() as session:
        await _get_project(session, slug)
        await approve_db(session, draft_id, edited_content=body.edited_content)
    bg.add_task(publish_approved_draft, draft_id)
    return {"ok": True, "draft_id": str(draft_id)}


@router.post("/drafts/{draft_id}/reject")
async def reject_draft(slug: str, draft_id: UUID, body: RejectBody) -> dict:
    async with _get_factory()() as session:
        await _get_project(session, slug)
        await reject_db(session, draft_id, reason=body.reason)
        d = await session.get(Draft, draft_id)
        topic = d.topic if d else "(unknown)"

    store = MemoryStore(data_dir=get_settings().data_dir)
    line = f"- {date.today().isoformat()} REJECT [{slug}]: {topic}: {body.reason}"
    store.append_section(slug, "marketer", "Decisions Log", line)
    return {"ok": True, "draft_id": str(draft_id)}
