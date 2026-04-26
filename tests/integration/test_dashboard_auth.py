import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret123")
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_health_is_public(client):
    r = await client.get("/health")
    assert r.status_code == 200


async def test_drafts_endpoint_rejects_no_token(client):
    r = await client.get("/api/projects/kbtu-bot/drafts")
    assert r.status_code == 401


async def test_drafts_endpoint_rejects_wrong_token(client):
    r = await client.get(
        "/api/projects/kbtu-bot/drafts",
        headers={"Authorization": "Bearer wrong"},
    )
    assert r.status_code == 401


async def test_drafts_endpoint_accepts_correct_token(client):
    r = await client.get(
        "/api/projects/kbtu-bot/drafts",
        headers={"Authorization": "Bearer secret123"},
    )
    assert r.status_code in (200, 404)
