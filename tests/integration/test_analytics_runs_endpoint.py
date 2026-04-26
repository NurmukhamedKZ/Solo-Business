from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from apps.shared.db.models import AgentRun, Click, Draft, Project, UtmLink


@pytest.fixture
async def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture
async def analytics_seed(session):
    p = Project(slug=f"an-{uuid4().hex[:6]}", display_name="A", status="active",
                channels_active=["x"], target_url="")
    session.add(p)
    await session.flush()
    r = AgentRun(project_id=p.id, agent_type="marketer", trigger="cron",
                 status="success", started_at=datetime.now(timezone.utc),
                 finished_at=datetime.now(timezone.utc), cost_usd="0.04")
    session.add(r)
    await session.flush()
    d1 = Draft(project_id=p.id, run_id=r.id, channel="x",
               status="published", topic="t1", content={"body": "x"})
    d2 = Draft(project_id=p.id, run_id=r.id, channel="x",
               status="rejected", topic="t2", content={"body": "y"})
    session.add_all([d1, d2])
    await session.flush()
    utm = UtmLink(project_id=p.id, draft_id=d1.id,
                  short_code=uuid4().hex[:8], target_url="https://t.com")
    session.add(utm)
    await session.flush()
    c1 = Click(utm_link_id=utm.id)
    c2 = Click(utm_link_id=utm.id)
    session.add_all([c1, c2])
    await session.commit()
    return p


async def test_analytics_returns_correct_stats(client, analytics_seed):
    r = await client.get(f"/api/projects/{analytics_seed.slug}/analytics",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    assert data["total_clicks"] == 2
    assert data["approve_rate"] == 0.5
    assert len(data["drafts_by_clicks"]) == 1
    assert data["drafts_by_clicks"][0]["clicks"] == 2


async def test_list_runs_returns_runs(client, analytics_seed):
    r = await client.get(f"/api/projects/{analytics_seed.slug}/runs",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    assert len(data["runs"]) == 1
    run = data["runs"][0]
    assert run["status"] == "success"
    assert run["trigger"] == "cron"
    assert run["cost_usd"] == "0.0400"
