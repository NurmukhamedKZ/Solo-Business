import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    proj_dir = tmp_path / "mem-proj"
    proj_dir.mkdir()
    (proj_dir / "marketer.md").write_text(
        "# Marketer Memory: mem-proj\n\n## Brand & Voice\n- Tone: casual\n"
    )
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    get_settings.cache_clear()


async def test_get_memory_returns_content(client):
    r = await client.get("/api/projects/mem-proj/memory",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    assert "Brand & Voice" in data["content"]


async def test_put_memory_writes_file(client, tmp_path):
    new_content = "# Marketer Memory: mem-proj\n\n## Brand & Voice\n- Tone: formal\n"
    r = await client.put(
        "/api/projects/mem-proj/memory",
        json={"content": new_content},
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / "mem-proj" / "marketer.md").read_text() == new_content


async def test_get_memory_404_for_missing_file(client):
    r = await client.get("/api/projects/no-such/memory",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 404
