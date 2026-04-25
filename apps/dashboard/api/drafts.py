from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_bearer
from apps.worker.mcp_client import list_pending
from shared.db.models import Project
from shared.db.session import _get_factory


router = APIRouter(prefix="/api/projects/{slug}", dependencies=[Depends(require_bearer)])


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
