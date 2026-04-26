from unittest.mock import AsyncMock, patch
from uuid import uuid4

from apps.worker.nodes.draft_x import draft_x_node
from apps.worker.state import MarketerState


async def test_draft_x_emits_valid_xcontent():
    fake_resp = type("Msg", (), {"content": "Build for one student. Ship before lunch. /start"})()

    state: MarketerState = {
        "project_id": uuid4(),
        "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "memory_full": "## Brand & Voice\n- Tone: casual\n",
        "research": [],
        "chosen_topic": "Onboarding for students",
        "chosen_hypothesis": "tone:casual",
    }
    with patch("apps.worker.nodes.draft_x._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await draft_x_node(state)

    assert "body" in out["draft_x"]
    assert len(out["draft_x"]["body"]) <= 280


async def test_draft_x_truncates_oversize_output():
    fake_resp = type("Msg", (), {"content": "a" * 500})()
    state: MarketerState = {
        "project_id": uuid4(),
        "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "memory_full": "",
        "research": [],
        "chosen_topic": "t",
        "chosen_hypothesis": "tone:casual",
    }
    with patch("apps.worker.nodes.draft_x._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await draft_x_node(state)
    assert len(out["draft_x"]["body"]) <= 280
