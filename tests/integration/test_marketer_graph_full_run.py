from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import select

from apps.worker.graphs.marketer import run_marketer_for_project
from apps.shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def project(session, tmp_path: Path, monkeypatch, test_user):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings
    get_settings.cache_clear()

    md = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    md.parent.mkdir(parents=True)
    md.write_text(
        "# Marketer Memory: kbtu-bot\n\n"
        "## Brand & Voice\n- Tone: casual\n\n"
        "## Content Strategy\n- Pillars: AI tutoring\n"
    )

    p = Project(slug=f"kbtu-{uuid4().hex[:4]}", display_name="K", status="active",
                channels_active=["x"], owner_id=test_user.id)
    session.add(p); await session.commit()
    return p


async def test_full_graph_run_creates_agent_run_and_draft(session, project):
    fake_search_results = [{"url": "https://a", "title": "x", "content": "y"}]
    fake_strategize = type("M", (), {"content": '{"topic": "T", "hypothesis": "tone:casual"}'})()
    fake_draft = type("M", (), {"content": "short tweet body"})()

    with (
        patch("apps.worker.nodes.research.SearchService.search_dedup",
              AsyncMock(return_value=fake_search_results)),
        patch("apps.worker.nodes.strategize._invoke_llm",
              AsyncMock(return_value=fake_strategize)),
        patch("apps.worker.nodes.draft_x._invoke_llm",
              AsyncMock(return_value=fake_draft)),
    ):
        run_id = await run_marketer_for_project(
            project_slug=project.slug,
            target_url="https://kbtu.bot",
        )

    runs = (await session.execute(
        select(AgentRun).where(AgentRun.id == run_id)
    )).scalars().all()
    assert len(runs) == 1
    assert runs[0].status == "success"
    assert runs[0].finished_at is not None

    drafts = (await session.execute(
        select(Draft).where(Draft.run_id == run_id)
    )).scalars().all()
    assert len(drafts) == 1
    assert drafts[0].channel == "x"
