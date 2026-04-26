from datetime import datetime, timezone
from uuid import UUID, uuid4

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from apps.worker.nodes.draft_x import draft_x_node
from apps.worker.nodes.enqueue import enqueue_node
from apps.worker.nodes.load_context import load_context_node
from apps.worker.nodes.research import research_node
from apps.worker.nodes.strategize import strategize_node
from apps.worker.state import MarketerState
from apps.shared.db.models import AgentRun, Project
from apps.shared.db.session import _get_factory


def _build_graph():
    g = StateGraph(MarketerState)
    g.add_node("load_context", load_context_node)
    g.add_node("research", research_node)
    g.add_node("strategize", strategize_node)
    g.add_node("draft_x", draft_x_node)
    g.add_node("enqueue", enqueue_node)
    g.add_edge(START, "load_context")
    g.add_edge("load_context", "research")
    g.add_edge("research", "strategize")
    g.add_edge("strategize", "draft_x")
    g.add_edge("draft_x", "enqueue")
    g.add_edge("enqueue", END)
    return g.compile()


_graph = _build_graph()


async def run_marketer_for_project(*, project_slug: str, target_url: str) -> UUID:
    """Run one cron-tick of the marketer graph. Returns agent_run id."""
    async with _get_factory()() as session:
        proj = (await session.execute(
            select(Project).where(Project.slug == project_slug)
        )).scalar_one()

        run = AgentRun(
            id=uuid4(),
            project_id=proj.id,
            agent_type="marketer",
            trigger="cron",
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        session.add(run)
        await session.commit()

    initial: MarketerState = {
        "project_id": proj.id,
        "project_slug": project_slug,
        "run_id": run.id,
        "target_url": target_url,
        "ceo_inputs": [],
    }

    error_msg: str | None = None
    try:
        await _graph.ainvoke(
            initial,
            config={"configurable": {"thread_id": str(run.id)}},
        )
        status = "success"
    except Exception as e:
        status = "failed"
        error_msg = str(e)

    async with _get_factory()() as session:
        r = await session.get(AgentRun, run.id)
        r.status = status
        r.error = error_msg
        r.finished_at = datetime.now(timezone.utc)
        await session.commit()

    return run.id