from pathlib import Path
from uuid import uuid4

import pytest

from apps.worker.nodes.load_context import load_context_node
from apps.worker.state import MarketerState


@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    p = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    p.parent.mkdir(parents=True)
    p.write_text(
        "# Marketer Memory: kbtu-bot\n\n"
        "## Brand & Voice\n- Tone: casual\n\n"
        "## ICP\n- Students\n"
    )
    return tmp_path


async def test_load_context_returns_full_memory(memory_dir, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(memory_dir))
    # clear settings cache
    from apps.shared.config import get_settings
    get_settings.cache_clear()

    state: MarketerState = {
        "project_id": uuid4(), "project_slug": "kbtu-bot", "run_id": uuid4(),
    }
    out = await load_context_node(state)
    assert "Tone: casual" in out["memory_full"]
    assert "Students" in out["memory_full"]
