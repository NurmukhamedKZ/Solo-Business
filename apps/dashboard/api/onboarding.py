from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from apps.dashboard.api.auth import require_user
from apps.shared.config import get_settings
from apps.shared.db.models import Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


class ConfirmBody(BaseModel):
    content: str
    answers: dict[str, str] = {}


@router.post("/{slug}/onboarding/confirm")
async def confirm_onboarding(
    slug: str, body: ConfirmBody, user: User = Depends(require_user)
) -> dict:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")
        proj.status = "active"
        await session.commit()

    marketer_path = get_settings().data_dir / slug / "marketer.md"
    marketer_path.write_text(body.content, encoding="utf-8")

    return {"ok": True}
