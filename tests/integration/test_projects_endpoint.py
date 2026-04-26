from uuid import UUID, uuid4

import pytest

from apps.shared.db.models import Project


@pytest.fixture
async def seed_project(session, authed_client):
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"proj-{uuid4().hex[:6]}"
    p = Project(
        slug=slug,
        display_name="Test",
        status="active",
        channels_active=["x"],
        target_url="https://test.com",
        owner_id=user_id,
    )
    session.add(p)
    await session.commit()
    return p


async def test_list_projects_returns_project(authed_client, seed_project):
    r = await authed_client.get("/api/projects")
    assert r.status_code == 200
    data = r.json()
    slugs = [p["slug"] for p in data["projects"]]
    assert seed_project.slug in slugs


async def test_list_projects_requires_auth(authed_client):
    authed_client.cookies.clear()
    r = await authed_client.get("/api/projects")
    assert r.status_code == 401


async def test_create_project_success(authed_client, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings

    get_settings.cache_clear()
    slug = f"new-{uuid4().hex[:6]}"
    r = await authed_client.post(
        "/api/projects",
        json={
            "slug": slug,
            "display_name": "New Project",
            "one_liner": "A test project",
            "target_url": "https://new.com",
            "channels_active": ["x"],
        },
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / slug / "marketer.md").exists()


async def test_create_project_duplicate_slug_returns_409(authed_client, seed_project):
    r = await authed_client.post(
        "/api/projects",
        json={
            "slug": seed_project.slug,
            "display_name": "Dupe",
            "one_liner": "x",
            "channels_active": ["x"],
        },
    )
    assert r.status_code == 409
