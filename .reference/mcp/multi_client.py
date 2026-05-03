from __future__ import annotations

import asyncio
import sys
from pathlib import Path
import os

from dotenv import load_dotenv

from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent


async def main() -> None:
    # Load environment variables (e.g., OPENAI_API_KEY)
    project_root = Path(__file__).resolve().parents[3]
    load_dotenv(project_root / ".env")

    # Resolve the finance server path
    finance_server_path = str(Path(__file__).resolve().parent / "finance_server.py")

    client = MultiServerMCPClient(
        {
            # Spawn our local finance server via stdio, mirroring the docs pattern
            # "math" in the docs -> here we use "finance"
            "finance": {
                "command": sys.executable,
                "args": [finance_server_path],
                "transport": "stdio",
            },
            # Example of connecting to a remote HTTP MCP server if you add one later:
            # "weather": {
            #     "url": "http://localhost:8000/mcp/",
            #     "transport": "streamable_http",
            # },
        }
    )

    tools = await client.get_tools()

    # Requires OPENAI_API_KEY. Use any model supported by your environment
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(
            "OPENAI_API_KEY not found. Create a .env at project root with OPENAI_API_KEY=..."
        )

    agent = create_react_agent("openai:gpt-4.1", tools)

    # Example invocations similar to the docs
    # 1) Call any of your finance tools via ReAct agent
    finance_response = await agent.ainvoke(
        {"messages": "For period 2025-06, compute Gross Margin and Operating Margin"}
    )
    print("Finance agent response:")
    print(getattr(finance_response, "content", finance_response))


if __name__ == "__main__":
    asyncio.run(main())


