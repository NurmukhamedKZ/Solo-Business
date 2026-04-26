from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from apps.shared.db.models import Click, Project, UtmLink


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "s")
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def link(session):
    p = Project(slug=f"kbtu-{uuid4().hex[:4]}", display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.flush()
    lnk = UtmLink(project_id=p.id, short_code=f"ab{uuid4().hex[:4]}",
                  target_url="https://kbtu.bot/?utm_source=x")
    session.add(lnk); await session.commit()
    return lnk


async def test_redirect_returns_302_and_logs_click(client, link, session):
    r = await client.get(f"/r/{link.short_code}", follow_redirects=False,
                         headers={"User-Agent": "test-agent"})
    assert r.status_code == 302
    assert r.headers["location"] == link.target_url

    rows = (await session.execute(
        select(Click).where(Click.utm_link_id == link.id)
    )).scalars().all()
    assert len(rows) == 1
    assert rows[0].user_agent == "test-agent"


async def test_redirect_unknown_code_404(client):
    r = await client.get("/r/no-such")
    assert r.status_code == 404
