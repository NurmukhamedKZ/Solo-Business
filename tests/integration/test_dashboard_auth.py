import uuid

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-testing-only-32chars")
    from apps.shared.config import get_settings

    get_settings.cache_clear()
    from apps.dashboard.api.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


async def test_health_is_public(client):
    r = await client.get("/health")
    assert r.status_code == 200


async def test_register_creates_user_and_sets_cookie(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": unique_email("new"), "password": "testpass123"},
    )
    assert r.status_code == 201
    assert r.json() == {"ok": True}
    assert "access_token" in client.cookies


async def test_register_duplicate_email_returns_409(client):
    email = unique_email("dup")
    body = {"email": email, "password": "testpass123"}
    await client.post("/api/auth/register", json=body)
    r = await client.post("/api/auth/register", json=body)
    assert r.status_code == 409


async def test_login_valid_credentials_sets_cookie(client):
    email = unique_email("login")
    await client.post(
        "/api/auth/register",
        json={"email": email, "password": "testpass123"},
    )
    client.cookies.clear()
    r = await client.post(
        "/api/auth/login",
        json={"email": email, "password": "testpass123"},
    )
    assert r.status_code == 200
    assert "access_token" in client.cookies


async def test_login_wrong_password_returns_401(client):
    email = unique_email("wrong")
    await client.post(
        "/api/auth/register",
        json={"email": email, "password": "testpass123"},
    )
    r = await client.post(
        "/api/auth/login",
        json={"email": email, "password": "wrongpassword"},
    )
    assert r.status_code == 401


async def test_me_returns_current_user(client):
    email = unique_email("me")
    await client.post(
        "/api/auth/register",
        json={"email": email, "password": "testpass123"},
    )
    r = await client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["email"] == email


async def test_me_without_cookie_returns_401(client):
    r = await client.get("/api/auth/me")
    assert r.status_code == 401


async def test_drafts_without_cookie_returns_401(client):
    r = await client.get("/api/projects/any-slug/drafts")
    assert r.status_code == 401


async def test_logout_clears_cookie(client):
    email = unique_email("logout")
    await client.post(
        "/api/auth/register",
        json={"email": email, "password": "testpass123"},
    )
    r = await client.post("/api/auth/logout")
    assert r.status_code == 200
    assert client.cookies.get("access_token") is None
