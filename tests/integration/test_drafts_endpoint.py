# tests/integration/test_drafts_endpoint.py
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from apps.shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def seed(session, authed_client):
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"proj-{uuid4().hex[:6]}"
    p = Project(
        slug=slug, display_name="K", status="active", channels_active=["x"], owner_id=user_id
    )
    session.add(p)
    await session.flush()
    r = AgentRun(
        project_id=p.id,
        agent_type="marketer",
        trigger="cron",
        status="success",
        started_at=datetime.now(UTC),
    )
    session.add(r)
    await session.flush()
    d1 = Draft(
        project_id=p.id,
        run_id=r.id,
        channel="x",
        status="pending",
        topic="t1",
        content={"body": "first"},
    )
    d2 = Draft(
        project_id=p.id,
        run_id=r.id,
        channel="x",
        status="approved",
        topic="t2",
        content={"body": "second"},
    )
    session.add_all([d1, d2])
    await session.commit()
    return p


async def test_list_drafts_returns_only_pending(authed_client, seed):
    r = await authed_client.get(f"/api/projects/{seed.slug}/drafts")
    assert r.status_code == 200
    data = r.json()
    assert len(data["drafts"]) == 1
    assert data["drafts"][0]["topic"] == "t1"


async def test_list_drafts_unknown_project_returns_404(authed_client):
    r = await authed_client.get("/api/projects/no-such-project/drafts")
    assert r.status_code == 404
