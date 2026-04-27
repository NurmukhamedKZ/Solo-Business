import os
import re

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.session import _get_factory
from apps.worker.mcp_client import SearchService
from apps.worker.state import MarketerState

_QUERY_SYSTEM = """You are a research assistant for a content marketer.
Given the project memory, web tools, and any CEO inputs, find fresh, relevant content ideas for today's post.
Output the research content such that the next llm will generate the ideas for the post.

Your task is research"""


async def _research_ainvoke(memory_full: str, ceo_inputs: list[str]) -> str:
    llm = ChatOpenAI(model="gpt-5.4-mini", api_key=os.getenv("OPENAI_API_KEY"), temperature=0.3)

    mcp_client = MultiServerMCPClient(
        {
            "search": {
                "command": "uv",
                "args": ["run", "python", "-m", "apps.mcp_servers.web_search.server"],
                "transport": "stdio",
            }
        }
    )

    tools = await mcp_client.get_tools()

    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=_QUERY_SYSTEM
    )
    human_content = f"## Project Memory\n{memory_full}"
    if ceo_inputs:
        human_content += f"\n\n## Latest CEO Input\n{ceo_inputs[-1]}"

    print("HUMAN_CONTENT:", human_content)
    resp = await agent.ainvoke({"messages":[HumanMessage(content=human_content)]})
    return resp["messages"]


async def research_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
) -> dict:
    results = await _research_ainvoke(state.get("memory_full", ""), state.get("ceo_inputs", []))
    text = results[-1].content.strip().strip('"').strip("'")
    queries = []
    for message in results:
        if isinstance(message, ToolMessage):
            if match := re.search(r"Search results for: (.*)\n", message.content):
                query = match.group(1)
                print(f"Extracted Query: {query}")
                queries.append(query)

    return {"research": [text]}
