from uuid import UUID, uuid4

import pytest

from apps.shared.db.models import Project


@pytest.fixture
async def memory_setup(session, authed_client, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings
    get_settings.cache_clear()

    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"mem-{uuid4().hex[:6]}"

    proj_dir = tmp_path / slug
    proj_dir.mkdir(parents=True)
    (proj_dir / "marketer.md").write_text(
        f"# Marketer Memory: {slug}\n\n## Brand & Voice\n- Tone: casual\n"
    )

    p = Project(slug=slug, display_name="Mem", status="active",
                channels_active=["x"], owner_id=user_id)
    session.add(p)
    await session.commit()

    return authed_client, tmp_path, slug


async def test_get_memory_returns_content(memory_setup):
    client, tmp_path, slug = memory_setup
    r = await client.get(f"/api/projects/{slug}/memory")
    assert r.status_code == 200
    data = r.json()
    assert "Brand & Voice" in data["content"]


async def test_put_memory_writes_file(memory_setup):
    client, tmp_path, slug = memory_setup
    new_content = f"# Marketer Memory: {slug}\n\n## Brand & Voice\n- Tone: formal\n"
    r = await client.put(
        f"/api/projects/{slug}/memory",
        json={"content": new_content},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / slug / "marketer.md").read_text() == new_content


async def test_get_memory_404_for_missing_file(memory_setup):
    client, tmp_path, slug = memory_setup
    # Remove the file so it's missing
    (tmp_path / slug / "marketer.md").unlink()
    r = await client.get(f"/api/projects/{slug}/memory")
    assert r.status_code == 404
