from datetime import UTC, datetime
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import select

from apps.shared.db.models import AgentRun, Draft, Project
from apps.worker.graphs.publish import publish_approved_draft


@pytest.fixture
async def approved_draft(session, test_user):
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
        trigger="manual",
        status="success",
        started_at=datetime.now(UTC),
    )
    session.add(r)
    await session.flush()
    d = Draft(
        project_id=p.id,
        run_id=r.id,
        channel="x",
        status="approved",
        topic="t",
        content={"body": "hello"},
    )
    session.add(d)
    await session.commit()
    return d


async def test_publish_x_marks_draft_published(session, approved_draft):
    class FakeXPub:
        def post_tweet(self, text):
            return {"ok": True, "external_id": "tweet-9999"}

    with patch("apps.worker.nodes.publish_x.XPublisher", return_value=FakeXPub()):
        await publish_approved_draft(approved_draft.id)

    d = (await session.execute(select(Draft).where(Draft.id == approved_draft.id))).scalar_one()
    assert d.status == "published"
    assert d.external_id == "tweet-9999"


async def test_publish_x_marks_failed_on_error(session, approved_draft):
    class BoomPub:
        def post_tweet(self, text):
            from apps.mcp_servers.publisher_x.server import PublishError

            raise PublishError("rate limited")

    with patch("apps.worker.nodes.publish_x.XPublisher", return_value=BoomPub()):
        with pytest.raises(Exception):
            await publish_approved_draft(approved_draft.id)

    d = (await session.execute(select(Draft).where(Draft.id == approved_draft.id))).scalar_one()
    assert d.status == "failed"
