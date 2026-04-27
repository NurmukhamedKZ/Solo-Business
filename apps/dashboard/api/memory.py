from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_user
from apps.shared.db.memory_service import get_memory, upsert_memory
from apps.shared.db.models import Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


class SaveMemoryBody(BaseModel):
    content: str


async def _get_project_id(session: AsyncSession, slug: str, user_id: UUID) -> UUID:
    proj = (
        await session.execute(
            select(Project).where(Project.slug == slug, Project.owner_id == user_id)
        )
    ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")
    return proj.id


@router.get("/{slug}/memory")
async def get_memory_endpoint(slug: str, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        project_id = await _get_project_id(session, slug, user.id)
        row = await get_memory(session, project_id)
    if row is None:
        return {"content": "", "updated_at": None}
    return {
        "content": row.content,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.put("/{slug}/memory")
async def save_memory_endpoint(
    slug: str, body: SaveMemoryBody, user: User = Depends(require_user)
) -> dict:
    async with _get_factory()() as session:
        project_id = await _get_project_id(session, slug, user.id)
        await upsert_memory(session, project_id, content=body.content)
        await session.commit()
    return {"ok": True}
