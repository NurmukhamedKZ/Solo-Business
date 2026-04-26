import json
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from apps.worker.nodes.strategize import strategize_node
from apps.worker.state import MarketerState


async def test_strategize_returns_topic_and_hypothesis():
    fake_resp = type(
        "Msg",
        (),
        {
            "content": json.dumps(
                {
                    "topic": "Onboarding flow that students actually finish",
                    "hypothesis": "tone:casual",
                }
            )
        },
    )()

    state: MarketerState = {
        "project_id": uuid4(),
        "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "memory_full": "## Brand & Voice\n- Tone: casual\n",
        "research": [{"url": "https://a", "title": "x", "content": "y"}],
    }
    with patch("apps.worker.nodes.strategize._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await strategize_node(state)

    assert out["chosen_topic"] == "Onboarding flow that students actually finish"
    assert out["chosen_hypothesis"] == "tone:casual"


async def test_strategize_handles_malformed_json_gracefully():
    fake_resp = type("Msg", (), {"content": "not json at all"})()
    state: MarketerState = {
        "project_id": uuid4(),
        "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "memory_full": "",
        "research": [],
    }
    with patch("apps.worker.nodes.strategize._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await strategize_node(state)
    # Falls back to a generic topic, not None
    assert out["chosen_topic"]
    assert out["chosen_hypothesis"] == "tone:casual"
