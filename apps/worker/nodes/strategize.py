import json

from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv
import os

from apps.worker.state import MarketerState

load_dotenv()

_SYSTEM = """You are the strategize-node of a marketer agent.
Given the agent's memory file and fresh research results, pick ONE topic and ONE hypothesis tag for today's content.

Output strictly valid JSON:
{"topic": "<one-sentence topic>", "hypothesis": ""}

Rules:
- Honor Brand & Voice constraints from memory.
- Avoid topics that match recent REJECT entries in Decisions Log.
- Prefer hypotheses with high recent CTR in Performance Log.
- If you have no data, default to hypothesis="tone:casual"."""


def _llm() -> ChatOpenAI:
    return ChatOpenAI(model="gpt-5.4-nano", api_key=os.getenv("OPENAI_API_KEY") ,temperature=0.4)


async def _invoke_llm(memory_full: str, research: list[dict]):
    msg = HumanMessage(content=(
        f"## MEMORY\n{memory_full}\n\n"
        f"## RESEARCH ({len(research)} items)\n"
        + "\n".join(f"- {r.get('title','')}: {r.get('url','')}" for r in research[:5])
    ))
    return await _llm().ainvoke([SystemMessage(content=_SYSTEM), msg])


async def strategize_node(state: MarketerState) -> dict:
    resp = await _invoke_llm(state.get("memory_full", ""), state.get("research", []))
    raw = resp.content if isinstance(resp.content, str) else str(resp.content)
    try:
        parsed = json.loads(raw)
        topic = str(parsed.get("topic") or "Why our product matters this week")
        hypothesis = str(parsed.get("hypothesis") or "tone:casual")
    except json.JSONDecodeError:
        topic = "Why our product matters this week"
        hypothesis = "tone:casual"
    print("STRATEGIZE:",state)
    return {"chosen_topic": topic, "chosen_hypothesis": hypothesis}
