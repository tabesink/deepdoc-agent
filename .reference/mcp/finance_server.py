from __future__ import annotations

from typing import Optional, Dict, Any, Callable, List
import re
import json
from pathlib import Path
import sys

from langchain.tools import tool as lc_tool
from pydantic import BaseModel, Field
from langchain_mcp_adapters.tools import to_fastmcp
from mcp.server.fastmcp import FastMCP

# Ensure the project `src` directory is importable when running this file directly
_SRC_DIR = Path(__file__).resolve().parents[2]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

# Reuse your existing tools and dataset utilities
from financial_analyst.tools.tool_registry import TOOLS as LC_TOOLS
from financial_analyst.tools.utils import load_default_excel_datasets
from financial_analyst.tools.readers.json_reader import (
    tool_list_tools_descriptions,
    tool_list_tools_inputs,
)
from financial_analyst.library.sheets import sheet_library
from financial_analyst.library.tools import tool_library
from financial_analyst.graphiti.server import GraphitiServer
from financial_analyst.config import (
    GRAPHITI_NEO4J_URI,
    GRAPHITI_NEO4J_USER,
    GRAPHITI_NEO4J_PASSWORD,
)


_DEFAULT_DATASETS: Optional[Dict[str, Any]] = None


def _unwrap(callable_or_tool: Callable) -> Callable:
    """Return underlying callable for a LangChain StructuredTool or function."""
    return getattr(callable_or_tool, "func", callable_or_tool)


def _bind_default_datasets(lc_tool_obj):
    """Wrap a LangChain tool so it falls back to default Excel datasets when
    dataset_paths are not provided. Keeps the original tool name and basic signature.
    """

    func = _unwrap(lc_tool_obj)
    name = getattr(lc_tool_obj, "name", getattr(func, "__name__", "finance_tool"))

    def _normalize_period(value: Optional[str]) -> Optional[str]:
        """Normalize various period formats to YYYY-MM using shared utils when available."""
        if value is None:
            return None
        try:
            # Prefer the shared implementation to avoid drift
            from financial_analyst.tools.utils import _normalize_period_string as _norm

            normalized = _norm(value)
            return normalized if normalized is not None else value
        except Exception:
            pass
        text = str(value).strip()
        return text if re.fullmatch(r"\d{4}-\d{2}", text) else value

    class WrapperArgs(BaseModel):
        period: Optional[str] = Field(default=None, description="Period in YYYY-MM format")
        dataset_paths: Optional[dict] = Field(default=None, description="Optional mapping of sheet name to CSV path")
        arguments: Optional[dict] = Field(default=None, description="Nested arguments dict as sent by MCP adapters")
        input: Optional[dict] = Field(default=None, description="Nested input dict as sent by some adapters")

        class Config:
            extra = "allow"

    @lc_tool(args_schema=WrapperArgs)
    def wrapper(
        period: Optional[str] = None,
        dataset_paths: Optional[dict] = None,
        arguments: Optional[dict] = None,
        input: Optional[dict] = None,
        # Commonly used tool parameters surfaced explicitly so LC passes them positionally
        account_code: Optional[str] = None,
        sheet_name: Optional[str] = None,
        account_column: Optional[str] = None,
        balance_column: Optional[str] = None,
        period_column: Optional[str] = None,
        **kwargs,
    ):
        """Run the underlying finance tool with default Excel datasets when dataset_paths are not provided.
        Also normalizes period and unwraps nested payloads like {input:{...}} or {arguments:{...}}.
        On failure, returns a structured error with hints about missing data.
        """
        try:
            # Unwrap nested envelopes
            # Prefer explicit payloads under 'input' or 'arguments'
            if isinstance(input, dict):
                kwargs.update(input)
            if isinstance(arguments, dict):
                kwargs.update(arguments)

            # Prefer explicit kwargs period if not provided directly
            if period is None and isinstance(kwargs.get("period"), str):
                period = kwargs.pop("period")

            # Normalize period to YYYY-MM
            period = _normalize_period(period)

            # Merge explicitly surfaced fields back into kwargs so downstream tool receives them
            if account_code is not None:
                kwargs.setdefault("account_code", account_code)
            if sheet_name is not None:
                kwargs.setdefault("sheet_name", sheet_name)
            if account_column is not None:
                kwargs.setdefault("account_column", account_column)
            if balance_column is not None:
                kwargs.setdefault("balance_column", balance_column)
            if period_column is not None:
                kwargs.setdefault("period_column", period_column)

            datasets = None
            if dataset_paths is None:
                global _DEFAULT_DATASETS
                if _DEFAULT_DATASETS is None:
                    _DEFAULT_DATASETS = load_default_excel_datasets()
                datasets = _DEFAULT_DATASETS

            result = func(datasets=datasets, dataset_paths=dataset_paths, period=period, **kwargs)

            # Enrich successful dict results with missing_inputs when detectable
            try:
                if isinstance(result, dict):
                    explanation = str(result.get("explanation", ""))
                    inputs = result.get("inputs", {}) or {}
                    missing: list[str] = []
                    # Pattern: No 'Column' found ...
                    for col in re.findall(r"No '([^']+)' found", explanation):
                        missing.append(col)
                    # Pattern: not computable due to missing data clues
                    if (result.get("value") is None) and not missing:
                        # Heuristic hints based on tool name
                        tname = getattr(lc_tool_obj, "name", getattr(func, "__name__", ""))
                        if tname:
                            missing.append(f"Required inputs missing for {tname}")
                    if missing:
                        result["missing_inputs"] = missing
            except Exception:
                pass

            # If result looks like an error or missing inputs, ensure hints are present
            try:
                if isinstance(result, dict) and result.get("error"):
                    if "missing_fields" not in result:
                        # Derive missing fields from the underlying tool schema
                        try:
                            args_schema = getattr(lc_tool_obj, "args_schema", None)
                            required: list[str] = []
                            if args_schema is not None and hasattr(args_schema, "__fields__"):
                                required = [name for name, fld in args_schema.__fields__.items() if getattr(fld, "required", False)]  # type: ignore[attr-defined]
                            provided_keys = set(kwargs.keys()) | ({"period"} if period else set())
                            result["missing_fields"] = [k for k in required if k not in provided_keys]
                        except Exception:
                            pass
            except Exception:
                pass

            return result
        except Exception as exc:
            message = str(exc)
            error_info: Dict[str, Any] = {
                "error": True,
                "message": message,
                "tool": getattr(lc_tool_obj, "name", getattr(func, "__name__", "tool")),
                "inputs": {
                    "period": period,
                    **{k: v for k, v in kwargs.items() if k not in ("datasets", "dataset_paths")},
                },
            }
            hints = []
            # Missing sheets message from validate_datasets
            if "Missing required sheets" in message:
                hints.append("Your Excel workbook is missing required sheets. Please include all required sheets.")
            if "Excel file not found" in message or "Failed to read Excel file" in message:
                hints.append("Ensure the default Excel exists under data/ and is readable (requires openpyxl).")
            if "Must provide either 'datasets' or 'dataset_paths'" in message:
                hints.append("Server-side default datasets failed to load; try reloading or provide dataset_paths.")
            if period is None:
                hints.append("Provide a period (YYYY-MM), e.g., {'period': '2025-06'}.")
            if hints:
                error_info["hints"] = hints
            return error_info

    # Preserve original tool metadata
    try:
        wrapper.name = name  # type: ignore[attr-defined]
    except Exception:
        pass
    try:
        wrapper.description = getattr(lc_tool_obj, "description", getattr(func, "__doc__", ""))  # type: ignore[attr-defined]
    except Exception:
        pass

    return wrapper


def _format_tool_catalog_from_lc_tools() -> str:
    """Return a readable catalog of tools with names, descriptions, and input keys.

    Uses the original LangChain tools (`LC_TOOLS`) so inputs reflect domain schemas,
    not the MCP wrapper's convenience params.
    """
    def _get_desc(t: Any) -> str:
        return str(
            getattr(t, "description", "")
            or getattr(getattr(t, "func", None), "__doc__", "")
            or ""
        ).strip()

    def _get_name(t: Any) -> Optional[str]:
        return getattr(t, "name", None) or getattr(getattr(t, "func", None), "__name__", None)

    def _get_inputs(t: Any) -> List[str]:
        fields: List[str] = []
        args_schema = getattr(t, "args_schema", None)
        try:
            if args_schema is not None and hasattr(args_schema, "__fields__"):
                fields = list(args_schema.__fields__.keys())  # type: ignore[attr-defined]
        except Exception:
            fields = []
        return fields

    lines: List[str] = []
    for tool in LC_TOOLS:
        name = _get_name(tool)
        if not name:
            continue
        desc = _get_desc(tool)
        inputs = _get_inputs(tool)
        header = f"{name} - {desc}" if desc else f"{name}"
        lines.append(header)
        if inputs:
            lines.append(f"  inputs: {', '.join(inputs)}")
    return "\n".join(lines)


def build_server() -> FastMCP:
    """Build and return the FastMCP server exposing finance tools."""
    # Prefer wrappers so calls can be made with just period by default
    fastmcp_tools = []
    for t in LC_TOOLS:
        # Arithmetic tools are marked to skip dataset binding
        if getattr(t, "_no_dataset_binding", False):
            fastmcp_tools.append(to_fastmcp(t))
        else:
            fastmcp_tools.append(to_fastmcp(_bind_default_datasets(t)))
    # Add JSON reader tools without dataset binding
    fastmcp_tools += [
        to_fastmcp(tool_list_tools_descriptions),
        to_fastmcp(tool_list_tools_inputs),
    ]

    mcp = FastMCP("Finance", tools=fastmcp_tools)

    # Single GraphitiServer instance with lazy init to avoid unsupported startup hooks
    _graphiti_server: GraphitiServer | None = None

    def _get_graphiti_server() -> GraphitiServer:
        nonlocal _graphiti_server
        if _graphiti_server is not None:
            return _graphiti_server
        server = GraphitiServer()
        try:
            # Connect to persistent Graphiti if creds provided; else fallback
            if GRAPHITI_NEO4J_URI and GRAPHITI_NEO4J_USER and GRAPHITI_NEO4J_PASSWORD:
                server.connect(GRAPHITI_NEO4J_URI, GRAPHITI_NEO4J_USER, GRAPHITI_NEO4J_PASSWORD)
            else:
                server.connect()
        except Exception:
            # Proceed in in-memory mode
            pass
        # Ingest the static libraries into the graph/index
        try:
            server.ingest_libraries(sheet_library, tool_library)
        except Exception:
            pass
        _graphiti_server = server
        return server

    @mcp.tool()
    def reload_default_excel() -> str:
        """Reload default Excel workbook used by server-side tool fallbacks."""
        global _DEFAULT_DATASETS
        _DEFAULT_DATASETS = load_default_excel_datasets()
        return "Default datasets reloaded."

    @mcp.tool()
    def list_tool_catalog() -> str:
        """List tools with descriptions and input keys via runtime introspection."""
        return _format_tool_catalog_from_lc_tools()

    @mcp.tool()
    def graphiti_rag(question: str, top_k: int = 8) -> Dict[str, Any]:
        """Run a lightweight Graphiti-style RAG over the finance sheet/tool libraries.

        - question: Natural-language question to search for relevant schema/tool hints
        - top_k: Number of context hits to return

        Returns a dict with keys: value (string answer) and contexts (list of hits)

        Based on Graphiti patterns described in the Graphiti project.
        """
        server = _get_graphiti_server()
        return server.rag_query(question, top_k=top_k)

    @mcp.tool()
    def get_planning_context(task: Optional[str] = None, history: Optional[list] = None) -> Dict[str, Any]:
        """Return planning context synthesizing chat history, sheet schema, and tool specs.

        - task: Optional user task text to filter relevant sheets/columns and tools
        - history: Optional chat history list of {"role": str, "content": str}

        Returns a dict with keys:
          - task
          - history_excerpt
          - relevant_sheets: {sheet_name: [columns...]}
          - tool_specs: {tool_name: {description, inputs}}
        """
        import re as _re
        import json as _json

        text = (task or "").lower()

        # Select relevant sheets based on simple keyword heuristics
        def _sheet_matchers(t: str) -> Dict[str, list]:
            selected: Dict[str, list] = {}
            def add(name: str):
                entry = sheet_library.get(name, {})
                cols = entry.get("column", {}) if isinstance(entry, dict) else {}
                selected[name] = list(cols.keys())
            if ("income" in t and "statement" in t) or ("margin" in t) or ("revenue" in t) or ("cogs" in t):
                add("Income Statement")
            if "balance" in t and "sheet" in t:
                add("Balance Sheet")
            if "trial" in t and "balance" in t:
                add("Trial Balance Actual")
            if "cash" in t and ("flow" in t or "cfo" in t):
                add("Cash Flow")
            if not selected:
                # Default to Income Statement for general finance tasks
                add("Income Statement")
            return selected

        relevant_sheets = _sheet_matchers(text)

        # Prepare tool specs from the canonical library
        tool_specs: Dict[str, Any] = {}
        for name, spec in tool_library.items():
            try:
                desc = str(spec.get("description", "")).strip()
                inputs = spec.get("inputs", {})
                tool_specs[name] = {"description": desc, "inputs": inputs}
            except Exception:
                continue

        # Build short history excerpt
        history_excerpt = []
        try:
            if isinstance(history, list):
                for msg in history[-8:]:  # last 8 messages
                    role = str(getattr(msg, "get", lambda k, d=None: msg[k] if isinstance(msg, dict) else None)("role", ""))
                    content = str(getattr(msg, "get", lambda k, d=None: msg[k] if isinstance(msg, dict) else None)("content", ""))
                    if content:
                        # Compact whitespace
                        content = _re.sub(r"\s+", " ", content).strip()
                        history_excerpt.append({"role": role or "user", "content": content[:1000]})
        except Exception:
            history_excerpt = []

        return {
            "task": task,
            "history_excerpt": history_excerpt,
            "relevant_sheets": relevant_sheets,
            "tool_specs": tool_specs,
        }

    return mcp


if __name__ == "__main__":
    server = build_server()
    # Use stdio for local spawned client connections
    server.run(transport="stdio")
    # For HTTP transport instead, comment the above line and uncomment below:
    # server.run(transport="streamable-http", host="127.0.0.1", port=8000)

