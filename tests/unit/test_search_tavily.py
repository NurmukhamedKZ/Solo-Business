import hashlib
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from apps.mcp_servers.search_tavily.server import SearchService
from apps.shared.db.models import Project, ResearchSeen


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


async def test_dedups_already_seen_urls(session, project):
    seen_url = "https://example.com/a"
    session.add(
        ResearchSeen(
            project_id=project.id,
            url_hash=hashlib.sha256(seen_url.encode()).hexdigest()[:64],
            url=seen_url,
        )
    )
    await session.commit()

    fake_tavily = AsyncMock()
    fake_tavily.search.return_value = {
        "results": [
            {"url": seen_url, "title": "A", "content": "old"},
            {"url": "https://example.com/b", "title": "B", "content": "new"},
        ]
    }

    svc = SearchService(client=fake_tavily)
    new_results = await svc.search_dedup(session, project_id=project.id, query="q")

    urls = [r["url"] for r in new_results]
    assert seen_url not in urls
    assert "https://example.com/b" in urls


async def test_marks_new_urls_as_seen(session, project):
    fake_tavily = AsyncMock()
    fake_tavily.search.return_value = {
        "results": [{"url": "https://x.com/c", "title": "C", "content": "..."}]
    }
    svc = SearchService(client=fake_tavily)
    await svc.search_dedup(session, project_id=project.id, query="q")

    from sqlalchemy import select

    rows = (
        (await session.execute(select(ResearchSeen).where(ResearchSeen.project_id == project.id)))
        .scalars()
        .all()
    )
    assert any(r.url == "https://x.com/c" for r in rows)
