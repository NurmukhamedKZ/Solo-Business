from datetime import UTC, datetime
from uuid import uuid4

import pytest

from apps.mcp_servers.queue_postgres.server import (
    InvalidTransitionError,
    approve,
    enqueue_draft,
    list_pending,
    mark_published,
    reject,
)
from apps.shared.db.models import AgentRun, Project


@pytest.fixture
async def project_and_run(session, test_user):
    p = Project(
        slug=f"t-{uuid4().hex[:4]}",
        display_name="T",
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
    await session.commit()
    return p, r


async def test_enqueue_creates_pending_draft(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session,
        project_id=p.id,
        run_id=r.id,
        channel="x",
        topic="hello",
        content={"body": "hi"},
        hypothesis_tag="tone:casual",
    )
    rows = await list_pending(session, p.id)
    assert any(d.id == draft_id for d in rows)
    assert rows[0].status == "pending"


async def test_approve_transitions_to_approved(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await approve(session, draft_id, edited_content=None)
    rows = await list_pending(session, p.id)
    assert all(d.id != draft_id for d in rows)


async def test_reject_writes_notes_and_transitions(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await reject(session, draft_id, reason="too formal")
    from apps.shared.db.models import Draft

    d = await session.get(Draft, draft_id)
    assert d.status == "rejected"
    assert d.ceo_notes == "too formal"


async def test_mark_published_sets_external_id(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await approve(session, draft_id, edited_content=None)
    await mark_published(session, draft_id, external_id="tweet-12345")
    from apps.shared.db.models import Draft

    d = await session.get(Draft, draft_id)
    assert d.status == "published"
    assert d.external_id == "tweet-12345"


async def test_cannot_approve_already_published(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await approve(session, draft_id, edited_content=None)
    await mark_published(session, draft_id, external_id="x1")
    with pytest.raises(InvalidTransitionError):
        await approve(session, draft_id, edited_content=None)
