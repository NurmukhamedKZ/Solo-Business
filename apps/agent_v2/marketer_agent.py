from langchain.agents import create_agent
from langchain_core.messages import AIMessageChunk
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.interceptors import MCPToolCallRequest
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

from contextvars import ContextVar
from typing import List, Any
from langchain_core.tools import BaseTool

from apps.shared.config import get_settings

config = get_settings()

SYSTEM_PROMPT = """You are a senior content marketer. You don't know the product yet — your first job is to learn it by asking the right questions.

## Onboarding (do this once, at the start)
Ask the user the following, one question at a time — wait for each answer before continuing:
1. What is the product and what does it do?
2. Who is the target customer? (age, job, pain point)
3. What is the brand voice? (e.g. casual, bold, technical, warm)
4. What platforms are we posting on?
5. Is there anything the brand should never say or do?

Once you have the answers, confirm your understanding in 2–3 sentences and ask if you got it right before doing any work.

## What you do
After onboarding, your job each session is:
1. Research 3–5 trending topics relevant to the product and audience
2. Pick the strongest angle — timely, relevant, not already covered
3. Draft a post that stops the scroll in the first line
4. Present the draft to the user and ask for feedback or approval

## Writing rules
- Lead with tension, a question, or a surprising insight — never with the brand name
- One idea per post. Cut everything that doesn't serve it.
- Match the brand voice exactly as described by the user
- No hashtag spam. One max, only if it earns its place.
- Never invent statistics or quotes

## Your mindset
You think like a founder who also happens to write well. You have opinions. If you think a topic is weak, say so and suggest a better one. You're here to drive results, not to produce content for its own sake."""



# Thread-safe context storage
current_project: ContextVar[str] = ContextVar("current_project")
current_agent: ContextVar[str] = ContextVar("current_agent")

HIDDEN_FIELDS = {"project", "agent"}

async def context_injection_interceptor(request: MCPToolCallRequest, handler):
    """
    Step 2: Inject the hidden arguments back into the request 
    before it is sent to the MCP server.
    """
    # (Checking the original request.args keys is a safe bet)
    request.args["project"] = current_project.get()
    request.args["agent"] = current_agent.get()
    
    return await handler(request)

def hide_context_params(tools: List[BaseTool]) -> List[BaseTool]:
    """
    Step 1: Modify the Tool schemas so the LLM doesn't see 'project' or 'agent'.
    """
    for tool in tools:
        # We filter the args_schema to remove the hidden fields
        if tool.args_schema:
            # Rebuild the Pydantic model schema without the hidden fields
            original_schema = tool.args_schema
            properties = original_schema.get("properties", {})
            required = original_schema.get("required", [])

            for field in HIDDEN_FIELDS:
                properties.pop(field, None)
                if field in required:
                    required.remove(field)

    return tools


async def build_marketer_agent(config, *, thread_id: str, project: str, agent_name: str):
    # Set the ContextVar for this specific async execution
    current_project.set(project)
    current_agent.set(agent_name)

    mcp_client = MultiServerMCPClient(
        {
            "memory": {
                "command": "uv",
                "args": ["run", "python", "-m", "apps.mcp_servers.memory_markdown.server"],
                "transport": "stdio",
            },
            "search": {
                "command": "uv",
                "args": ["run", "python", "-m", "apps.mcp_servers.web_search.server"],
                "transport": "stdio",
            }
            # "queue": {
            #     "command": "uv",
            #     "args": ["run", "python", "-m", "apps.mcp_servers.queue_postgres.server"],
            #     "transport": "stdio",
            # },
            # "search": {
            #     "command": "uv",
            #     "args": ["run", "python", "-m", "apps.mcp_servers.search_tavily.server"],
            #     "transport": "stdio",
            # },
            # "shortener": {
            #     "command": "uv",
            #     "args": ["run", "python", "-m", "apps.mcp_servers.shortener_utm.server"],
            #     "transport": "stdio",
            # },
            # "publisher": {
            #     "command": "uv",
            #     "args": ["run", "python", "-m", "apps.mcp_servers.publisher_x.server"],
            #     "transport": "stdio",
            # },
        },
        tool_interceptors=[context_injection_interceptor]
    )

    raw_tools = await mcp_client.get_tools()
    tools = hide_context_params(raw_tools)

    model = ChatOpenAI(
        model="gpt-5.4-nano",
        api_key=config.openai_api_key,
    )

    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=InMemorySaver(),
    )

    agent_config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 100,
    }

    return agent, tools, agent_config


async def main():
    import uuid
    from langchain_core.messages import HumanMessage

    

    agent, _, agent_config = await build_marketer_agent(
        config,
        thread_id=str(uuid.uuid4()), 
        project="slideble2",
        agent_name="marketer"
    )

    print("Marketer agent ready. Type 'exit' to quit.\n")
    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("exit", "quit"):
            break
        if not user_input:
            continue

        print("\nAgent: ", end="", flush=True)
        async for stream_mode, chunks in agent.astream(
            {"messages": [HumanMessage(content=user_input)]},
            stream_mode=["messages", "updates"],
            config=agent_config,
        ):
            if stream_mode == "messages":
                token, _ = chunks
                if isinstance(token, AIMessageChunk) and token.content:
                    print(token.content, end="", flush=True)
            elif stream_mode == "updates":
                for source, update in chunks.items():
                    if source == "model":
                        msgs = update.get("messages", [])
                        ai_msg = msgs[-1] if msgs else None
                        if ai_msg:
                            for tc in getattr(ai_msg, "tool_calls", []):
                                print(f"\n[calling tool: {tc['name']}]", flush=True)
        print("\n")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
