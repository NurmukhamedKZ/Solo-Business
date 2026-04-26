# tests/integration/test_drafts_endpoint.py
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from apps.shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def seed(session):
    slug = f"proj-{uuid4().hex[:6]}"
    p = Project(slug=slug, display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.flush()
    r = AgentRun(project_id=p.id, agent_type="marketer", trigger="cron",
                 status="success", started_at=datetime.now(timezone.utc))
    session.add(r); await session.flush()
    d1 = Draft(project_id=p.id, run_id=r.id, channel="x", status="pending",
               topic="t1", content={"body": "first"})
    d2 = Draft(project_id=p.id, run_id=r.id, channel="x", status="approved",
               topic="t2", content={"body": "second"})
    session.add_all([d1, d2])
    await session.commit()
    return p


async def test_list_drafts_returns_only_pending(client, seed):
    r = await client.get(
        f"/api/projects/{seed.slug}/drafts",
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["drafts"]) == 1
    assert data["drafts"][0]["topic"] == "t1"


async def test_list_drafts_unknown_project_returns_404(client):
    r = await client.get(
        "/api/projects/no-such-project/drafts",
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 404
