from collections.abc import AsyncIterator
from uuid import UUID

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from apps.shared.config import get_settings
from apps.shared.db.models import Base, User


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(get_settings().database_url, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine) -> AsyncIterator[AsyncSession]:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
        await s.rollback()


@pytest_asyncio.fixture
async def test_user(session: AsyncSession) -> User:
    """Creates a real User row for worker/node tests that need owner_id."""
    import uuid
    u = User(email=f"worker-{uuid.uuid4().hex[:8]}@test.com", hashed_password="x")
    session.add(u)
    await session.flush()
    return u


@pytest_asyncio.fixture
async def authed_client(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-testing-only-32chars")
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        import uuid
        email = f"test-{uuid.uuid4().hex[:8]}@example.com"
        r = await c.post("/api/auth/register", json={"email": email, "password": "testpass123"})
        assert r.status_code == 201, f"register failed: {r.text}"
        yield c
