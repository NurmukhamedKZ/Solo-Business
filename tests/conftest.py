from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from unittest.mock import patch

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from apps.shared.config import get_settings
from apps.shared.db.models import Base, User

# Every module that calls _get_factory() — patch them all so API routes and
# worker nodes use the test session and never commit to the real DB.
_FACTORY_TARGETS = [
    "apps.dashboard.api.auth_router._get_factory",
    "apps.dashboard.api.auth._get_factory",
    "apps.dashboard.api.drafts._get_factory",
    "apps.dashboard.api.projects._get_factory",
    "apps.dashboard.api.memory._get_factory",
    "apps.dashboard.api.onboarding._get_factory",
    "apps.dashboard.api.shortener._get_factory",
    "apps.dashboard.api.analytics_router._get_factory",
    "apps.dashboard.api.runs._get_factory",
    "apps.worker.graphs.publish._get_factory",
    "apps.worker.graphs.marketer._get_factory",
    "apps.worker.nodes.enqueue._get_factory",
    "apps.worker.nodes.research._get_factory",
    "apps.mcp_servers.queue_postgres.server._get_factory",
    "apps.mcp_servers.search_tavily.server._get_factory",
    "apps.mcp_servers.shortener_utm.server._get_factory",
]


class _NoCloseSession:
    """Wraps AsyncSession so that async-context-manager exit is a no-op.
    Prevents API/worker code from closing or rolling back the test session."""

    def __init__(self, session: AsyncSession):
        self._session = session

    def __getattr__(self, item):
        return getattr(self._session, item)

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *args):
        pass


class _SessionFactory:
    def __init__(self, session: AsyncSession):
        self._session = session

    def __call__(self):
        return _NoCloseSession(self._session)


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


@pytest_asyncio.fixture(autouse=True)
async def _patch_all_factories(session: AsyncSession):
    """Redirect every _get_factory() call to the test session so no test
    data is ever committed to the real database."""
    mock_factory = _SessionFactory(session)
    async with AsyncExitStack() as stack:
        for target in _FACTORY_TARGETS:
            try:
                stack.enter_context(patch(target, return_value=mock_factory))
            except AttributeError:
                pass  # module not imported yet — skip
        yield


@pytest_asyncio.fixture
async def test_user(session: AsyncSession) -> User:
    import uuid

    u = User(email=f"worker-{uuid.uuid4().hex[:8]}@test.com", hashed_password="x")
    session.add(u)
    await session.flush()
    return u


@pytest_asyncio.fixture
async def authed_client(monkeypatch, _patch_all_factories):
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
