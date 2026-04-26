import datetime
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from apps.dashboard.api.auth import require_user
from apps.shared.config import get_settings
from apps.shared.db.models import Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


class SaveMemoryBody(BaseModel):
    content: str


def _marketer_path(slug: str) -> Path:
    return get_settings().data_dir / slug / "marketer.md"


async def _verify_project_owner(slug: str, user_id: UUID) -> None:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user_id)
            )
        ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")


@router.get("/{slug}/memory")
async def get_memory(slug: str, user: User = Depends(require_user)) -> dict:
    await _verify_project_owner(slug, user.id)
    path = _marketer_path(slug)
    if not path.exists():
        raise HTTPException(404, f"marketer.md not found for project {slug!r}")
    content = path.read_text(encoding="utf-8")
    updated_at = path.stat().st_mtime
    updated_iso = datetime.datetime.fromtimestamp(updated_at, tz=datetime.UTC).isoformat()
    return {"content": content, "updated_at": updated_iso}


@router.put("/{slug}/memory")
async def save_memory(slug: str, body: SaveMemoryBody, user: User = Depends(require_user)) -> dict:
    await _verify_project_owner(slug, user.id)
    path = _marketer_path(slug)
    if not path.parent.exists():
        raise HTTPException(404, f"project directory not found for {slug!r}")
    path.write_text(body.content, encoding="utf-8")
    return {"ok": True}
