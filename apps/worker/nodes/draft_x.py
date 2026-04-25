from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from apps.worker.state import MarketerState
from shared.schemas.drafts import XContent


_SYSTEM = """You write a single tweet (≤ 280 characters).
Honor the Brand & Voice from memory and the chosen hypothesis.
Output ONLY the tweet text. No quotes, no preamble, no hashtags unless they fit."""


def _llm() -> ChatAnthropic:
    return ChatAnthropic(model="claude-haiku-4-5-20251001", temperature=0.7)


async def _invoke_llm(memory_full: str, topic: str, hypothesis: str):
    msg = HumanMessage(content=(
        f"## MEMORY\n{memory_full}\n\n"
        f"## TOPIC\n{topic}\n\n"
        f"## HYPOTHESIS\n{hypothesis}\n\n"
        "Write the tweet now."
    ))
    return await _llm().ainvoke([SystemMessage(content=_SYSTEM), msg])


async def draft_x_node(state: MarketerState) -> dict:
    resp = await _invoke_llm(
        state.get("memory_full", ""),
        state["chosen_topic"],
        state["chosen_hypothesis"],
    )
    raw = resp.content if isinstance(resp.content, str) else str(resp.content)
    body = raw.strip().strip('"').strip("'")
    if len(body) > 280:
        body = body[:277] + "..."
    validated = XContent(body=body)
    return {"draft_x": validated.model_dump()}
