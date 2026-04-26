from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.memory_service import (
    append_decision,
    build_llm_context,
    get_decisions,
    get_memory,
    upsert_memory,
)
from apps.shared.db.models import Project, User


@pytest.fixture
async def project(session: AsyncSession) -> Project:
    u = User(email=f"ms-{uuid4().hex[:6]}@test.com", hashed_password="x")
    session.add(u)
    await session.flush()
    p = Project(
        slug=f"ms-{uuid4().hex[:6]}",
        display_name="Test",
        status="active",
        channels_active=["x"],
        owner_id=u.id,
    )
    session.add(p)
    await session.flush()
    return p


async def test_get_memory_returns_none_when_missing(session: AsyncSession, project: Project):
    result = await get_memory(session, project.id)
    assert result is None


async def test_upsert_creates_row(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- casual\n")
    result = await get_memory(session, project.id)
    assert result is not None
    assert "casual" in result.content


async def test_upsert_updates_existing(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="v1")
    await upsert_memory(session, project.id, content="v2")
    result = await get_memory(session, project.id)
    assert result.content == "v2"


async def test_append_decision_creates_row(session: AsyncSession, project: Project):
    await append_decision(
        session, project.id, topic="Test post", decision="rejected", reason="too formal"
    )
    rows = await get_decisions(session, project.id, limit=10)
    assert len(rows) == 1
    assert rows[0].topic == "Test post"
    assert rows[0].decision == "rejected"
    assert rows[0].reason == "too formal"


async def test_get_decisions_respects_limit(session: AsyncSession, project: Project):
    for i in range(5):
        await append_decision(session, project.id, topic=f"t{i}", decision="rejected")
    rows = await get_decisions(session, project.id, limit=3)
    assert len(rows) == 3


async def test_build_llm_context_with_no_memory_returns_empty(session: AsyncSession, project: Project):
    ctx = await build_llm_context(session, project.id)
    assert ctx == ""


async def test_build_llm_context_includes_memory_and_decisions(
    session: AsyncSession, project: Project
):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- casual\n")
    await append_decision(
        session, project.id, topic="Some topic", decision="rejected", reason="off-brand"
    )
    ctx = await build_llm_context(session, project.id)
    assert "casual" in ctx
    assert "Some topic" in ctx
    assert "off-brand" in ctx
    assert "Decisions Log" in ctx
