from typing import TypedDict
from uuid import UUID


class MarketerState(TypedDict, total=False):
    """LangGraph state for the marketer cron-tick graph."""

    project_id: UUID
    project_slug: str
    run_id: UUID
    target_url: str
    memory_full: str
    ceo_inputs: list[str]
    research: list[dict]
    chosen_topic: str
    chosen_hypothesis: str
    draft_x: dict
    enqueued_draft_ids: list[UUID]
