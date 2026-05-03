from typing import Any, Dict, List

from ..config import model_config
from ..events import EventCallback, emit_event
from ..llm import llm
from ..token_budget import (
    SYNTHESIS_CONTEXT_TOKENS,
    SYNTHESIS_PARAGRAPH_TOKENS,
    build_paragraph_context,
    emit_budget_event,
)
from ..utils import parse_json_from_response


def generate_answer(
    question: str,
    paragraphs: List[Dict[str, Any]],
    metrics_log: List[Dict[str, Any]],
    event_callback: EventCallback = None,
) -> Dict[str, Any]:
    print("\n--- Synthesizing Final Answer ---")
    emit_event(
        event_callback,
        "step",
        step="synthesis",
        status="started",
        message=f"Synthesizing answer from {len(paragraphs)} retrieved paragraphs",
        paragraphs=len(paragraphs),
    )

    if not paragraphs:
        result = {"answer": "I could not find relevant information to answer the question.", "citations": []}
        emit_event(event_callback, "answer", **result)
        return result

    context, kept_paragraphs, budget = build_paragraph_context(
        paragraphs,
        total_budget_tokens=SYNTHESIS_CONTEXT_TOKENS,
        per_paragraph_budget_tokens=SYNTHESIS_PARAGRAPH_TOKENS,
    )
    emit_budget_event(event_callback, "synthesis_context", budget)
    if not kept_paragraphs:
        result = {"answer": "I could not fit relevant document evidence into the model context budget.", "citations": []}
        emit_event(event_callback, "answer", **result)
        return result

    system_prompt = """
You are a legal research assistant. Your task is to answer the user's question based *only* on the provided paragraphs from a legal manual.
- Synthesize the information from the paragraphs into a clear and concise answer.
- For every statement you make, you MUST cite the paragraph ID(s) it is based on in parentheses, like (ID: 1.2.5).
- If the provided paragraphs do not contain enough information, state that clearly.
- Do not use any external knowledge.
- Respond with a JSON object containing 'answer' and 'citations' (a list of all unique IDs you cited).
"""

    user_prompt = f"""
USER QUESTION: "{question}"

SOURCE PARAGRAPHS:
{context}

Please provide your answer in the required JSON format.
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    resp = llm.chat(model=model_config.synthesis_model, messages=messages, temperature=0.0)

    metrics_log.append(
        {
            "step": "synthesis",
            "model": model_config.synthesis_model,
            "latency_s": resp["latency_s"],
            "prompt_tokens": resp["prompt_tokens"],
            "completion_tokens": resp["completion_tokens"],
            "total_tokens": resp["total_tokens"],
        }
    )

    parsed = parse_json_from_response(resp["text"])
    result = {
        "answer": parsed.get("answer", "Failed to generate a valid answer."),
        "citations": sorted(list(set(str(citation) for citation in parsed.get("citations", [])))),
    }
    emit_event(
        event_callback,
        "answer",
        answer=result["answer"],
        citations=result["citations"],
        metrics=metrics_log[-1],
    )
    emit_event(
        event_callback,
        "step",
        step="synthesis",
        status="completed",
        message=f"Generated answer with {len(result['citations'])} citations",
    )
    return result


