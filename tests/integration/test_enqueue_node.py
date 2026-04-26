from datetime import UTC, datetime
from uuid import uuid4

import pytest

from apps.shared.db.models import AgentRun, Draft, Project, UtmLink
from apps.worker.nodes.enqueue import enqueue_node
from apps.worker.state import MarketerState


@pytest.fixture
async def project_and_run(session, test_user):
    p = Project(
        slug=f"kbtu-{uuid4().hex[:4]}",
        display_name="K",
        status="active",
        channels_active=["x"],
        owner_id=test_user.id,
    )
    session.add(p)
    await session.flush()
    r = AgentRun(
        project_id=p.id,
        agent_type="marketer",
        trigger="cron",
        status="running",
        started_at=datetime.now(UTC),
    )
    session.add(r)
    await session.commit()
    return p, r


async def test_enqueue_creates_utm_and_pending_draft(session, project_and_run):
    p, r = project_and_run
    state: MarketerState = {
        "project_id": p.id,
        "project_slug": "kbtu-bot",
        "run_id": r.id,
        "chosen_topic": "Onboarding",
        "chosen_hypothesis": "tone:casual",
        "draft_x": {"body": "Hello world. <link>"},
    }
    out = await enqueue_node(state, db_session=session, target_url="https://kbtu.bot")
    assert len(out["enqueued_draft_ids"]) == 1

    from sqlalchemy import select

    drafts = (
        (await session.execute(select(Draft).where(Draft.project_id == p.id, Draft.run_id == r.id)))
        .scalars()
        .all()
    )
    assert len(drafts) == 1
    assert drafts[0].status == "pending"
    assert drafts[0].channel == "x"
    assert drafts[0].utm_link_id is not None

    utm = (await session.execute(select(UtmLink).where(UtmLink.project_id == p.id))).scalars().all()
    assert len(utm) == 1
    assert "utm_source=x" in utm[0].target_url
