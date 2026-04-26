from uuid import UUID

from sqlalchemy import select

from apps.worker.nodes.publish_x import publish_x_node
from apps.shared.db.models import Draft
from apps.shared.db.session import _get_factory


async def publish_approved_draft(draft_id: UUID) -> str:
    """Pull approved draft and publish to its channel. Plan 1: only X."""
    async with _get_factory()() as session:
        d = (await session.execute(
            select(Draft).where(Draft.id == draft_id)
        )).scalar_one()
        if d.status != "approved":
            raise ValueError(f"draft {draft_id} is not approved (status={d.status})")
        if d.channel != "x":
            raise ValueError(f"channel {d.channel} not supported in Plan 1")
        try:
            return await publish_x_node(session, d)
        except Exception:
            d.status = "failed"
            await session.commit()
            raise
