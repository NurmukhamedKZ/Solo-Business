from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from apps.mcp_servers.shortener_utm.server import build_target_url, create_short, get_clicks
from apps.shared.db.models import Click, Project


@pytest.fixture
async def project(session, test_user):
    p = Project(
        slug=f"t-{uuid4().hex[:4]}",
        display_name="T",
        status="active",
        channels_active=["x"],
        owner_id=test_user.id,
    )
    session.add(p)
    await session.commit()
    return p


def test_build_target_url_appends_utm():
    out = build_target_url("https://kbtu.bot", source="x", medium="post", campaign="w17")
    assert "utm_source=x" in out
    assert "utm_medium=post" in out
    assert "utm_campaign=w17" in out


def test_build_target_url_preserves_existing_query():
    out = build_target_url("https://kbtu.bot/?ref=foo", source="x", medium="m", campaign="c")
    assert "ref=foo" in out
    assert "utm_source=x" in out


async def test_create_short_returns_unique_code(session, project):
    a = await create_short(
        session,
        project_id=project.id,
        target_url="https://a.com",
        source="x",
        medium="post",
        campaign="w17",
    )
    b = await create_short(
        session,
        project_id=project.id,
        target_url="https://b.com",
        source="x",
        medium="post",
        campaign="w17",
    )
    assert a.short_code != b.short_code
    assert len(a.short_code) == 6


async def test_get_clicks_aggregates_since_window(session, project):
    link = await create_short(
        session,
        project_id=project.id,
        target_url="https://x.com",
        source="x",
        medium="m",
        campaign="c",
    )
    now = datetime.now(UTC)
    session.add(Click(utm_link_id=link.id, ts=now - timedelta(days=10)))
    session.add(Click(utm_link_id=link.id, ts=now - timedelta(hours=1)))
    session.add(Click(utm_link_id=link.id, ts=now - timedelta(minutes=5)))
    await session.commit()

    cnt = await get_clicks(session, link.id, since=now - timedelta(days=1))
    assert cnt == 2
