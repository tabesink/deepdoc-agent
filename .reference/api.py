from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator, Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from financial_analyst.runtime import init_runtime_async

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class InvokeRequest(BaseModel):
    task: str
    # history: list[str]


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _init_runtime() -> None:
    """Initialize shared runtime once and stash it in app state."""
    if getattr(app.state, "initialized", False):  # type: ignore[attr-defined]
        return
    runtime = await init_runtime_async()
    app.state.initialized = True  # type: ignore[attr-defined]
    app.state.mcp_client = runtime["client"]  # type: ignore[attr-defined]
    app.state.mcp_tools = runtime["tools"]  # type: ignore[attr-defined]
    app.state.rewoo_graph = runtime["graph"]  # type: ignore[attr-defined]


@app.on_event("startup")
async def on_startup() -> None:
    await _init_runtime()


@app.on_event("shutdown")
async def on_shutdown() -> None:
    # Best-effort cleanup if the client exposes a close() coroutine
    client = getattr(app.state, "mcp_client", None)
    close_coro = getattr(client, "close", None)
    if callable(close_coro):
        try:
            if asyncio.iscoroutinefunction(close_coro):
                await close_coro()
            else:
                close_coro()
        except Exception:
            pass

async def event_stream(task: str) -> AsyncIterator[str]:
    # Ensure runtime is ready (in case someone calls without startup)
    await _init_runtime()

    graph = app.state.rewoo_graph  # type: ignore[attr-defined]
    try:
        async for event in graph.astream_events({"task": task}, version="v1"):
            ev = event.get("event")
            name = event.get("name")

            # Stream token chunks from the LLMs
            if ev == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                content = getattr(chunk, "content", None)
                if content:
                    yield _sse("token", {"node": name, "content": str(content)})
                continue

            # High-level progress events
            if ev == "on_node_start" and name in {"plan", "parse", "run_tools", "solve"}:
                yield _sse("node_start", {"name": name})
                continue

            # Emit structured errors early if they occur
            if ev in {"on_chain_error", "on_tool_error"}:
                err = event.get("data", {}).get("error")
                yield _sse("error", {"node": name, "message": str(err) if err else "unknown error"})
                continue

            if ev == "on_node_end":
                output: Dict[str, Any] = event.get("data", {}).get("output", {})

                if name == "plan" and "plan_string" in output:
                    yield _sse("plan", {"plan": output["plan_string"]})
                elif name == "parse" and "steps" in output:
                    yield _sse("steps", output["steps"])
                elif name == "run_tools" and "results" in output:
                    yield _sse("observations", output["results"])
                elif name == "solve" and "result" in output:
                    yield _sse("final", output["result"])
    except Exception as exc:
        # Emit an error event and end the stream
        yield _sse("error", {"message": str(exc)})

@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/invoke")
async def invoke(req: InvokeRequest):
    if not req.task or not req.task.strip():
        raise HTTPException(status_code=400, detail="task is required")

    return StreamingResponse(
        event_stream(req.task.strip()),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )