from __future__ import annotations

import asyncio
import sys
from pathlib import Path
import os

from dotenv import load_dotenv

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.prebuilt import create_react_agent


async def main() -> None:
    # Load environment variables from project root .env (e.g., OPENAI_API_KEY)
    project_root = Path(__file__).resolve().parents[3]
    load_dotenv(project_root / ".env")

    # Point to the local MCP finance server (finance_server.py)
    server_script = str(Path(__file__).resolve().parents[0] / "finance_server.py")

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_script],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize the connection
            await session.initialize()

            # Get MCP tools as LangChain tools
            tools = await load_mcp_tools(session)

            # Create and run a simple ReAct agent over the tools
            # Ensure OPENAI_API_KEY is available in the environment
            if not os.getenv("OPENAI_API_KEY"):
                raise RuntimeError("OPENAI_API_KEY not found in environment. Create a .env at project root with OPENAI_API_KEY=...")
            agent = create_react_agent("openai:gpt-4o-mini", tools)
            response = await agent.ainvoke({"messages":  "For period 2025-06, compute Gross Margin and Operating Margin"})
            # Print only the final answer content
            final_message = (
                response.get("messages")[-1]
                if isinstance(response, dict) and "messages" in response
                else response
            )
            final_text = getattr(final_message, "content", str(final_message))
            print(final_text)


if __name__ == "__main__":
    asyncio.run(main())

