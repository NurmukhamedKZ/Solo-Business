"""End-to-end smoke test for Plan 1 MVP.

Prereq:
- `docker compose up -d postgres` is running
- `uv run alembic upgrade head` was run
- `uv run python -m scripts.bootstrap_kbtu_project` was run

Run: `uv run python -m scripts.e2e_smoke`
"""

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, patch

from sqlalchemy import select

from apps.shared.db.models import AgentRun, Click, Draft, UtmLink
from apps.shared.db.session import _get_factory
from apps.worker.graphs.marketer import run_marketer_for_project
from apps.worker.graphs.publish import publish_approved_draft
from apps.worker.mcp_client import approve


class _FakeClient:
    """Stand-in tweepy.Client that doesn't hit the network."""

    def create_tweet(self, text: str):
        return type("R", (), {"data": {"id": f"tweet-{datetime.now().timestamp()}"}})()


async def main():
    print("== 1. Run marketer cron-tick (mocked search + LLM + publisher) ==")
    fake_search = [{"url": "https://example.com/a", "title": "A", "content": "..."}]
    fake_strat = type("M", (), {"content": '{"topic":"smoke","hypothesis":"tone:casual"}'})()
    fake_draft = type("M", (), {"content": "smoke tweet body <link>"})()

    with (
        patch(
            "apps.worker.nodes.research.SearchService.search_dedup",
            AsyncMock(return_value=fake_search),
        ),
        patch("apps.worker.nodes.strategize._invoke_llm", AsyncMock(return_value=fake_strat)),
        patch("apps.worker.nodes.draft_x._invoke_llm", AsyncMock(return_value=fake_draft)),
    ):
        run_id = await run_marketer_for_project(
            project_slug="kbtu-bot",
            target_url="https://kbtu.bot",
        )
    print(f"   run_id={run_id}")

    print("== 2. Verify draft is pending ==")
    async with _get_factory()() as s:
        rows = (await s.execute(select(Draft).where(Draft.run_id == run_id))).scalars().all()
        assert len(rows) == 1, f"expected 1 draft, got {len(rows)}"
        draft = rows[0]
        assert draft.status == "pending"
        print(f"   draft_id={draft.id} body={draft.content['body']!r}")

    print("== 3. Approve the draft ==")
    async with _get_factory()() as s:
        await approve(s, draft.id, edited_content=None)

    print("== 4. Publish (mocked X client) ==")
    with patch("apps.worker.nodes.publish_x._make_client", return_value=_FakeClient()):
        external_id = await publish_approved_draft(draft.id)
    print(f"   external_id={external_id}")

    print("== 5. Simulate a click ==")
    async with _get_factory()() as s:
        fresh_draft = (await s.execute(select(Draft).where(Draft.id == draft.id))).scalar_one()
        link_id = fresh_draft.utm_link_id
        assert link_id is not None, "draft has no utm_link_id"
        s.add(Click(utm_link_id=link_id, ip_hash="test", user_agent="smoke"))
        await s.commit()
        link = await s.get(UtmLink, link_id)

    print("== 6. Verify final state ==")
    async with _get_factory()() as s:
        d = (await s.execute(select(Draft).where(Draft.id == draft.id))).scalar_one()
        assert d.status == "published"
        assert d.external_id == external_id
        run = await s.get(AgentRun, run_id)
        assert run.status == "success"
        click = (
            (await s.execute(select(Click).where(Click.utm_link_id == link.id))).scalars().first()
        )
        assert click is not None
    print("\nALL CHECKS PASSED ✓")


if __name__ == "__main__":
    asyncio.run(main())
