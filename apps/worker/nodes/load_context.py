from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.memory_service import build_llm_context
from apps.shared.db.session import _get_factory
from apps.worker.state import MarketerState


async def load_context_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
) -> dict:
    if db_session is not None:
        memory_full = await build_llm_context(db_session, state["project_id"])
    else:
        async with _get_factory()() as s:
            memory_full = await build_llm_context(s, state["project_id"])
    return {"memory_full": memory_full}
