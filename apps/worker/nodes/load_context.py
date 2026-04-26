from apps.worker.mcp_client import MemoryStore
from apps.worker.state import MarketerState
from apps.shared.config import get_settings


async def load_context_node(state: MarketerState) -> dict:
    store = MemoryStore(data_dir=get_settings().data_dir)
    memory_full = store.read_full(state["project_slug"], "marketer")
    return {"memory_full": memory_full}
