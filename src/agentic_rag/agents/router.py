from typing import Any, Dict, List

from ..config import model_config
from ..events import EventCallback, emit_event
from ..llm import llm
from ..token_budget import (
    ROUTER_CONTEXT_TOKENS,
    ROUTER_SCRATCHPAD_TOKENS,
    build_chunk_previews,
    emit_budget_event,
    trim_text_to_tokens,
)
from ..utils import parse_json_from_response


def route_to_chunks(
    question: str,
    chunks: List[Dict[str, Any]],
    scratchpad: str,
    depth: int,
    metrics_log: List[Dict[str, Any]],
    max_selected: int = 4,
    event_callback: EventCallback = None,
) -> Dict[str, Any]:
    print(f"\n--- Routing at Depth {depth}: Evaluating {len(chunks)} chunks ---")
    emit_event(
        event_callback,
        "step",
        step="navigation",
        status="running",
        message=f"Routing depth {depth}: evaluating {len(chunks)} chunks",
        depth=depth,
        chunks_evaluated=len(chunks),
    )

    chunks_formatted, chunk_budget = build_chunk_previews(chunks, total_budget_tokens=ROUTER_CONTEXT_TOKENS)
    emit_budget_event(event_callback, "router_chunks", chunk_budget)
    bounded_scratchpad, scratchpad_trimmed = trim_text_to_tokens(scratchpad, ROUTER_SCRATCHPAD_TOKENS)
    if scratchpad_trimmed:
        emit_budget_event(
            event_callback,
            "router_scratchpad",
            {
                "budget_tokens": ROUTER_SCRATCHPAD_TOKENS,
                "used_tokens": ROUTER_SCRATCHPAD_TOKENS,
                "included": 1,
                "trimmed": 1,
                "skipped": 0,
            },
        )

    routing_prompt = f"""
You are an expert document analyst. Your goal is to find information to answer the user's question:
'{question}'

Here is your reasoning so far:
{bounded_scratchpad}

Review the following text chunks and select only the chunks most likely to contain evidence for the answer.
Return at most {max_selected} chunk IDs. If no chunk is relevant, return an empty list.

TEXT CHUNKS:
{chunks_formatted}

Respond with ONLY a valid JSON object:
{{"reasoning": "brief reasoning", "selected_chunk_ids": [1, 5]}}
"""

    routing = llm.chat(
        model=model_config.router_model,
        messages=[{"role": "user", "content": routing_prompt}],
        temperature=0.0,
    )

    response_text = routing["text"]
    parsed_output = parse_json_from_response(response_text)
    new_reasoning = parsed_output.get("reasoning") or response_text
    updated_scratchpad = scratchpad + f"\n[Depth {depth} Reasoning]: {new_reasoning}"
    print(f"LLM Reasoning: {new_reasoning}")
    raw_selected_ids = parsed_output.get("selected_chunk_ids", [])
    selected_ids = []
    for selected_id in raw_selected_ids:
        try:
            selected_ids.append(int(selected_id))
        except (TypeError, ValueError):
            continue
    selected_ids = selected_ids[:max_selected]
    print(f"Selected chunk IDs: {selected_ids}")

    metrics_log.append(
        {
            "step": f"route_depth_{depth}",
            "model": model_config.router_model,
            "latency_s": routing["latency_s"],
            "prompt_tokens": routing["prompt_tokens"],
            "completion_tokens": routing["completion_tokens"],
            "total_tokens": routing["total_tokens"],
        }
    )
    emit_event(
        event_callback,
        "navigation_reasoning",
        depth=depth,
        reasoning=new_reasoning,
        metrics=metrics_log[-1],
    )
    emit_event(
        event_callback,
        "navigation_selection",
        depth=depth,
        selected_ids=selected_ids,
        metrics=metrics_log[-1],
    )

    return {"selected_ids": selected_ids, "scratchpad": updated_scratchpad}


