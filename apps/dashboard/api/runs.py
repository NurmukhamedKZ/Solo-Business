from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select

from apps.dashboard.api.auth import require_user
from apps.shared.db.models import AgentRun, Draft, Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


@router.get("/{slug}/runs")
async def list_runs(slug: str, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")

        runs = (
            (
                await session.execute(
                    select(AgentRun)
                    .where(AgentRun.project_id == proj.id)
                    .order_by(AgentRun.started_at.desc())
                    .limit(50)
                )
            )
            .scalars()
            .all()
        )

        result = []
        for run in runs:
            drafts = (
                (await session.execute(select(Draft).where(Draft.run_id == run.id))).scalars().all()
            )
            duration_s = None
            if run.finished_at and run.started_at:
                duration_s = int((run.finished_at - run.started_at).total_seconds())
            result.append(
                {
                    "id": str(run.id),
                    "trigger": run.trigger,
                    "status": run.status,
                    "started_at": run.started_at.isoformat(),
                    "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                    "duration_s": duration_s,
                    "error": run.error,
                    "cost_usd": str(run.cost_usd) if run.cost_usd is not None else None,
                    "draft_count": len(drafts),
                }
            )
        return {"runs": result}


@router.post("/{slug}/runs")
async def trigger_run(slug: str, bg: BackgroundTasks, user: User = Depends(require_user)) -> dict:
    from apps.worker.graphs.marketer import run_marketer_for_project

    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")
        target_url = proj.target_url or f"https://{slug}.example.com"

    async def _run():
        await run_marketer_for_project(project_slug=slug, target_url=target_url)

    bg.add_task(_run)
    return {"ok": True}
