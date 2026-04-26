from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from apps.worker.mcp_client import create_short, enqueue_draft
from apps.worker.state import MarketerState
from apps.shared.config import get_settings
from apps.shared.db.session import _get_factory


def _campaign_tag() -> str:
    return f"w{datetime.now(timezone.utc).isocalendar().week:02d}"


async def _do_enqueue(
    state: MarketerState, session: AsyncSession, target_url: str
) -> list:
    out_ids = []
    if "draft_x" in state and state["draft_x"]:
        link = await create_short(
            session,
            project_id=state["project_id"],
            target_url=target_url,
            source="x",
            medium="post",
            campaign=_campaign_tag(),
        )
        body = state["draft_x"]["body"]
        full_short = f"{get_settings().shortener_base_url}/r/{link.short_code}"
        body = body.replace("<link>", full_short) if "<link>" in body else f"{body} {full_short}"
        if len(body) > 280:
            body = body[:280]
        content = {"body": body}

        draft_id = await enqueue_draft(
            session,
            project_id=state["project_id"],
            run_id=state["run_id"],
            channel="x",
            topic=state["chosen_topic"],
            content=content,
            hypothesis_tag=state.get("chosen_hypothesis"),
            utm_link_id=link.id,
        )
        out_ids.append(draft_id)
    return out_ids


async def enqueue_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
    target_url: str | None = None,
) -> dict:
    print("ENQUEUE:", state)
    resolved_url = target_url or state.get("target_url", "https://example.com")
    if db_session is not None:
        ids = await _do_enqueue(state, db_session, resolved_url)
    else:
        async with _get_factory()() as s:
            ids = await _do_enqueue(state, s, resolved_url)
    return {"enqueued_draft_ids": ids}
