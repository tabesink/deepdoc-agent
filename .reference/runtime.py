from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_mcp_adapters.client import MultiServerMCPClient

from .rewoo import build_rewoo_graph
from .plan_execute_refine import build_plan_execute_refine_graph
from .config import (
    ensure_env_loaded,
    DEFAULT_PLANNER_MODEL,
    DEFAULT_SOLVER_MODEL,
    DEFAULT_EXECUTOR_MODEL,
    DEFAULT_REPLANNER_MODEL,
)


async def init_runtime_async(*, project_root: Path | None = None, agent: str = "plan") -> Dict[str, Any]:
    """Async initializer: spawn Finance MCP server, load tools, and compile selected graph.

    agent: "rewoo" or "plan" (plan-and-execute-refine)
    """
    if project_root is None:
        project_root = Path(__file__).resolve().parents[2]
    # Centralized env load
    ensure_env_loaded()

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY not found in environment")

    finance_server_path = (
        Path(__file__).resolve().parent / "mcp" / "finance_server.py"
    ).resolve()
    if not finance_server_path.exists():
        raise RuntimeError(f"Finance MCP server not found at {finance_server_path}")

    client = MultiServerMCPClient(
        {
            "finance": {
                "command": sys.executable,
                "args": [str(finance_server_path)],
                "transport": "stdio",
            }
        }
    )

    mcp_tools = await client.get_tools()
    # Re-add human assistance tool for clarification prompts
    try:
        from financial_analyst.plan_execute_refine.agent import human_assistance
        mcp_tools = list(mcp_tools) + [human_assistance]
    except Exception:
        pass
    # Attempt to preload default datasets via MCP tool
    try:
        reload_tool = next((t for t in mcp_tools if getattr(t, "name", "") == "reload_default_excel"), None)
        if reload_tool is not None and hasattr(reload_tool, "ainvoke"):
            _ = await reload_tool.ainvoke({})  # type: ignore[attr-defined]
    except Exception:
        pass

    planner_llm = ChatOpenAI(model=DEFAULT_PLANNER_MODEL, temperature=0, streaming=True)
    solver_llm = ChatOpenAI(model=DEFAULT_SOLVER_MODEL, temperature=0, streaming=True)

    agent_choice = (agent or "rewoo").lower()
    if agent_choice == "plan":
        # Plan-and-Execute-Refine uses planner/executor/replanner; reuse same LLM config
        executor_llm = ChatOpenAI(model=DEFAULT_EXECUTOR_MODEL, temperature=0, streaming=True)
        replanner_llm = ChatOpenAI(model=DEFAULT_REPLANNER_MODEL, temperature=0, streaming=True)
        graph = build_plan_execute_refine_graph(
            planner_llm,
            executor_llm,
            replanner_llm,
            mcp_tools,
        )
        invoke_key = "input"
    else:
        graph = build_rewoo_graph(planner_llm, solver_llm, mcp_tools)
        invoke_key = "task"

    return {
        "client": client,
        "tools": mcp_tools,
        "graph": graph,
        "agent": agent_choice,
        "invoke_key": invoke_key,
    }


def init_runtime(*, project_root: Path | None = None, agent: str = "plan") -> Dict[str, Any]:
    """Sync wrapper for environments where async isn't convenient."""
    import asyncio

    return asyncio.run(init_runtime_async(project_root=project_root, agent=agent))


