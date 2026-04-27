from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.models import Project, User


@pytest.fixture
async def mem_project(session: AsyncSession, authed_client) -> tuple:
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"mem-{uuid4().hex[:6]}"
    p = Project(
        slug=slug,
        display_name="Mem",
        status="active",
        channels_active=["x"],
        owner_id=user_id,
    )
    session.add(p)
    await session.flush()
    return authed_client, slug, p.id


async def test_get_memory_returns_empty_string_when_no_row(mem_project):
    client, slug, _ = mem_project
    r = await client.get(f"/api/projects/{slug}/memory")
    assert r.status_code == 200
    assert r.json()["content"] == ""
    assert r.json()["updated_at"] is None


async def test_put_memory_creates_row(mem_project):
    client, slug, _ = mem_project
    r = await client.put(
        f"/api/projects/{slug}/memory",
        json={"content": "## Brand & Voice\n- formal\n"},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True


async def test_put_then_get_roundtrip(mem_project):
    client, slug, _ = mem_project
    content = "## Brand & Voice\n- Tone: casual\n"
    await client.put(f"/api/projects/{slug}/memory", json={"content": content})
    r = await client.get(f"/api/projects/{slug}/memory")
    assert r.status_code == 200
    assert r.json()["content"] == content
    assert r.json()["updated_at"] is not None


async def test_get_memory_404_for_unknown_project(authed_client):
    r = await authed_client.get("/api/projects/nonexistent-slug/memory")
    assert r.status_code == 404
