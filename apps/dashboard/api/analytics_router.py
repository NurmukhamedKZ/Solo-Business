from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select

from apps.dashboard.api.auth import require_user
from apps.shared.db.models import AgentRun, Click, Draft, Project, User, UtmLink
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


@router.get("/{slug}/analytics")
async def get_analytics(slug: str, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")

        total_clicks = (
            await session.execute(
                select(func.count(Click.id))
                .join(UtmLink, Click.utm_link_id == UtmLink.id)
                .where(UtmLink.project_id == proj.id)
            )
        ).scalar_one()

        decided = (
            await session.execute(
                select(Draft.status, func.count().label("cnt"))
                .where(Draft.project_id == proj.id, Draft.status.in_(["published", "rejected"]))
                .group_by(Draft.status)
            )
        ).all()
        decided_map = {row.status: row.cnt for row in decided}
        published = decided_map.get("published", 0)
        rejected = decided_map.get("rejected", 0)
        total_decided = published + rejected
        approve_rate = round(published / total_decided, 4) if total_decided > 0 else 0.0

        costs = (
            (
                await session.execute(
                    select(AgentRun.cost_usd)
                    .where(AgentRun.project_id == proj.id, AgentRun.cost_usd.isnot(None))
                    .order_by(AgentRun.started_at.desc())
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        avg_cost = float(sum(costs) / len(costs)) if costs else None

        click_rows = (
            await session.execute(
                select(Draft.id, Draft.topic, Draft.channel, func.count(Click.id).label("clicks"))
                .join(UtmLink, UtmLink.draft_id == Draft.id, isouter=True)
                .join(Click, Click.utm_link_id == UtmLink.id, isouter=True)
                .where(Draft.project_id == proj.id, Draft.status == "published")
                .group_by(Draft.id, Draft.topic, Draft.channel)
                .order_by(func.count(Click.id).desc())
            )
        ).all()

        return {
            "total_clicks": total_clicks,
            "approve_rate": approve_rate,
            "avg_cost_usd": avg_cost,
            "drafts_by_clicks": [
                {
                    "draft_id": str(row.id),
                    "topic": row.topic,
                    "channel": row.channel,
                    "clicks": row.clicks,
                }
                for row in click_rows
            ],
        }
