import asyncio
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from apps.shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def pending_draft(session, authed_client, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings

    get_settings.cache_clear()
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"kbtu-{uuid4().hex[:4]}"
    p = Project(
        slug=slug, display_name="K", status="active", channels_active=["x"], owner_id=user_id
    )
    session.add(p)
    await session.flush()
    r = AgentRun(
        project_id=p.id,
        agent_type="marketer",
        trigger="cron",
        status="success",
        started_at=datetime.now(UTC),
    )
    session.add(r)
    await session.flush()
    d = Draft(
        project_id=p.id,
        run_id=r.id,
        channel="x",
        status="pending",
        topic="t",
        content={"body": "hello"},
    )
    session.add(d)
    await session.commit()
    return d, p.slug


async def test_approve_marks_approved_and_schedules_publish(authed_client, pending_draft):
    draft, slug = pending_draft
    fake_publish = AsyncMock(return_value="tweet-1")
    with patch("apps.dashboard.api.drafts.publish_approved_draft", fake_publish):
        r = await authed_client.post(
            f"/api/projects/{slug}/drafts/{draft.id}/approve",
            json={},
        )
    assert r.status_code == 200
    await asyncio.sleep(0.05)
    fake_publish.assert_awaited_once()


async def test_approve_with_edits_stores_edited_content(authed_client, pending_draft, session):
    draft, slug = pending_draft
    with patch("apps.dashboard.api.drafts.publish_approved_draft", AsyncMock(return_value="t")):
        r = await authed_client.post(
            f"/api/projects/{slug}/drafts/{draft.id}/approve",
            json={"edited_content": {"body": "edited body"}},
        )
    assert r.status_code == 200
    fresh = (await session.execute(select(Draft).where(Draft.id == draft.id))).scalar_one()
    assert fresh.edited_content == {"body": "edited body"}


async def test_reject_writes_decisions_log(authed_client, pending_draft, tmp_path: Path):
    draft, slug = pending_draft
    md = tmp_path / "projects" / slug / "marketer.md"
    md.parent.mkdir(parents=True, exist_ok=True)
    md.write_text(f"# Marketer Memory: {slug}\n\n## Decisions Log\n")

    r = await authed_client.post(
        f"/api/projects/{slug}/drafts/{draft.id}/reject",
        json={"reason": "too formal"},
    )
    assert r.status_code == 200
    text = md.read_text()
    assert "REJECT" in text
    assert "too formal" in text
