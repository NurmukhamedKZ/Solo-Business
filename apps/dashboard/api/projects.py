from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from apps.dashboard.api.auth import require_user
from apps.shared.config import get_settings
from apps.shared.db.models import AgentRun, Draft, Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])

_MARKETER_TEMPLATE = """\
# Marketer Memory: {slug}

## Brand & Voice
- Tone:
- Запретные темы:
- Глоссарий:

## ICP
- Кто: {one_liner}
- Боли:
- Где обитают:

## Content Strategy
- Pillars:
- Cadence:
- Forbidden formats:

## Email Strategy

## Research Notes

## Competitors

## Calendar

## Decisions Log

## Performance Log
"""


class CreateProjectBody(BaseModel):
    slug: str
    display_name: str
    one_liner: str
    target_url: str | None = None
    channels_active: list[str]


@router.get("")
async def list_projects(user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        projects = (
            (await session.execute(select(Project).where(Project.owner_id == user.id)))
            .scalars()
            .all()
        )
        result = []
        for p in projects:
            pending = (
                await session.execute(
                    select(func.count()).where(Draft.project_id == p.id, Draft.status == "pending")
                )
            ).scalar_one()
            published = (
                await session.execute(
                    select(func.count()).where(
                        Draft.project_id == p.id, Draft.status == "published"
                    )
                )
            ).scalar_one()
            last_run = (
                await session.execute(
                    select(func.max(AgentRun.started_at)).where(AgentRun.project_id == p.id)
                )
            ).scalar_one()
            result.append(
                {
                    "slug": p.slug,
                    "display_name": p.display_name,
                    "status": p.status,
                    "channels_active": p.channels_active,
                    "target_url": p.target_url,
                    "pending_count": pending,
                    "published_count": published,
                    "last_run_at": last_run.isoformat() if last_run else None,
                }
            )
        return {"projects": result}


@router.post("")
async def create_project(body: CreateProjectBody, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        existing = (
            await session.execute(select(Project).where(Project.slug == body.slug))
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(409, f"project {body.slug!r} already exists")
        p = Project(
            slug=body.slug,
            display_name=body.display_name,
            status="paused",
            channels_active=body.channels_active,
            target_url=body.target_url or "",
            owner_id=user.id,
        )
        session.add(p)
        await session.commit()

    data_dir: Path = get_settings().data_dir
    proj_dir = data_dir / body.slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    marketer_path = proj_dir / "marketer.md"
    if not marketer_path.exists():
        marketer_path.write_text(
            _MARKETER_TEMPLATE.format(slug=body.slug, one_liner=body.one_liner)
        )

    return {"ok": True, "slug": body.slug}
