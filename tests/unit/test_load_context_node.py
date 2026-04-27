from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.memory_service import append_decision, upsert_memory
from apps.shared.db.models import Project, User
from apps.worker.nodes.load_context import load_context_node
from apps.worker.state import MarketerState


@pytest.fixture
async def project(session: AsyncSession) -> Project:
    u = User(email=f"lc-{uuid4().hex[:6]}@test.com", hashed_password="x")
    session.add(u)
    await session.flush()
    p = Project(
        slug=f"lc-{uuid4().hex[:6]}",
        display_name="Test",
        status="active",
        channels_active=["x"],
        owner_id=u.id,
    )
    session.add(p)
    await session.flush()
    return p


async def test_load_context_returns_memory_content(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- Tone: casual\n")
    state: MarketerState = {
        "project_id": project.id,
        "project_slug": project.slug,
        "run_id": uuid4(),
    }
    out = await load_context_node(state, db_session=session)
    assert "Tone: casual" in out["memory_full"]


async def test_load_context_includes_decisions(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- casual\n")
    await append_decision(
        session, project.id, topic="Old topic", decision="rejected", reason="too formal"
    )
    state: MarketerState = {
        "project_id": project.id,
        "project_slug": project.slug,
        "run_id": uuid4(),
    }
    out = await load_context_node(state, db_session=session)
    assert "Old topic" in out["memory_full"]
    assert "too formal" in out["memory_full"]


async def test_load_context_returns_empty_string_when_no_memory(
    session: AsyncSession, project: Project
):
    state: MarketerState = {
        "project_id": project.id,
        "project_slug": project.slug,
        "run_id": uuid4(),
    }
    out = await load_context_node(state, db_session=session)
    assert out["memory_full"] == ""
