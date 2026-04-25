"""Integration-test helpers: make _get_factory() reuse the test session
so that publish_approved_draft commits are visible in the same identity map."""
import contextlib
from collections.abc import AsyncIterator
from unittest.mock import patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession


class _NoCloseSession:
    """Wrap an AsyncSession so that async-context-manager exit is a no-op
    (prevents the session from being closed by external callers)."""

    def __init__(self, session: AsyncSession):
        self._session = session

    def __getattr__(self, item):
        return getattr(self._session, item)

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *args):
        # Do NOT close/rollback — the test fixture owns the session lifecycle.
        pass


class _SessionFactory:
    """Drop-in for async_sessionmaker: calling it returns a _NoCloseSession."""

    def __init__(self, session: AsyncSession):
        self._session = session

    def __call__(self):
        return _NoCloseSession(self._session)


@pytest_asyncio.fixture(autouse=True)
async def _patch_get_factory(session: AsyncSession):
    """Patch shared.db.session._get_factory to return the test session,
    ensuring that worker functions (publish_approved_draft, etc.) operate
    within the same identity map as the test."""
    factory = _SessionFactory(session)
    with patch("apps.worker.graphs.publish._get_factory", return_value=factory):
        yield
