import os
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession
from tavily import AsyncTavilyClient

from apps.shared.config import get_settings
from apps.shared.db.session import _get_factory
from apps.worker.mcp_client import MemoryStore, SearchService
from apps.worker.state import MarketerState


def _derive_query(memory_full: str, ceo_inputs: list[str]) -> str:
    pillars = ""
    for line in memory_full.splitlines():
        if line.strip().lower().startswith("- pillars"):
            pillars = line.split(":", 1)[1].strip() if ":" in line else ""
            break
    latest = ceo_inputs[-1] if ceo_inputs else ""
    base = pillars or "trends in education technology"
    return f"{base} {latest}".strip()


async def research_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
) -> dict:
    query = _derive_query(state.get("memory_full", ""), state.get("ceo_inputs", []))
    api_key = get_settings().tavily_api_key or os.getenv("TAVILI_API_KEY")
    svc = SearchService(client=AsyncTavilyClient(api_key=api_key))

    if db_session is not None:
        results = await svc.search_dedup(db_session, project_id=state["project_id"], query=query)
    else:
        async with _get_factory()() as s:
            results = await svc.search_dedup(s, project_id=state["project_id"], query=query)

    if results:
        store = MemoryStore(data_dir=get_settings().data_dir)
        bullet = f"- {date.today().isoformat()} q={query!r}: {len(results)} new sources"
        store.append_section(state["project_slug"], "marketer", "Research Notes", bullet)

    return {"research": results}
