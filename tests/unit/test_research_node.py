from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from apps.shared.db.models import Project
from apps.worker.nodes.research import research_node
from apps.worker.state import MarketerState


@pytest.fixture
async def project(session, test_user):
    # Use upsert so this works even when the slug already exists in the shared DB.
    stmt = (
        pg_insert(Project)
        .values(
            slug="kbtu-bot",
            display_name="K",
            status="active",
            channels_active=["x"],
            owner_id=test_user.id,
        )
        .on_conflict_do_nothing(index_elements=["slug"])
    )
    await session.execute(stmt)
    await session.commit()
    result = await session.execute(select(Project).where(Project.slug == "kbtu-bot"))
    return result.scalar_one()


async def test_research_node_runs_search_and_writes_memory(
    session, project, tmp_path: Path, monkeypatch
):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings

    get_settings.cache_clear()

    md = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    md.parent.mkdir(parents=True)
    md.write_text("# Marketer Memory: kbtu-bot\n\n## Content Strategy\n- Pillars: AI tutoring\n")

    fake_results = [{"url": "https://a.com", "title": "x", "content": "y"}]

    state: MarketerState = {
        "project_id": project.id,
        "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "ceo_inputs": [],
        "memory_full": md.read_text(),
    }

    with patch(
        "apps.worker.nodes.research.SearchService.search_dedup",
        AsyncMock(return_value=fake_results),
    ):
        out = await research_node(state, db_session=session)

    assert out["research"] == fake_results
    # Memory updated
    assert "Research Notes" in md.read_text()
