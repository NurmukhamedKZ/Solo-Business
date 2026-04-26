from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from apps.shared.db.models import Project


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
async def seed_project(session):
    slug = f"proj-{uuid4().hex[:6]}"
    p = Project(slug=slug, display_name="Test", status="active",
                channels_active=["x"], target_url="https://test.com")
    session.add(p)
    await session.commit()
    return p


async def test_list_projects_returns_project(client, seed_project):
    r = await client.get("/api/projects", headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    slugs = [p["slug"] for p in data["projects"]]
    assert seed_project.slug in slugs


async def test_list_projects_requires_auth(client):
    r = await client.get("/api/projects")
    assert r.status_code == 401


async def test_create_project_success(client, tmp_path):
    slug = f"new-{uuid4().hex[:6]}"
    r = await client.post(
        "/api/projects",
        json={
            "slug": slug,
            "display_name": "New Project",
            "one_liner": "A test project",
            "target_url": "https://new.com",
            "channels_active": ["x"],
        },
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / slug / "marketer.md").exists()


async def test_create_project_duplicate_slug_returns_409(client, seed_project):
    r = await client.post(
        "/api/projects",
        json={
            "slug": seed_project.slug,
            "display_name": "Dupe",
            "one_liner": "x",
            "channels_active": ["x"],
        },
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 409
