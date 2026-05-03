from typing import Any, Dict, List

from ..config import model_config
from ..events import EventCallback, emit_event
from ..llm import llm
from ..token_budget import (
    EVALUATION_CONTEXT_TOKENS,
    EVALUATION_PARAGRAPH_TOKENS,
    build_paragraph_context,
    emit_budget_event,
)
from ..utils import parse_json_from_response


def evaluate_faithfulness(
    question: str,
    answer: str,
    citations: List[str],
    paragraphs: List[Dict[str, Any]],
    metrics_log: List[Dict[str, Any]],
    event_callback: EventCallback = None,
) -> Dict[str, Any]:
    print("\n--- Evaluating Answer Faithfulness ---")
    emit_event(
        event_callback,
        "step",
        step="faithfulness",
        status="started",
        message="Checking whether the answer is supported by cited paragraphs",
    )

    if not citations or not answer:
        result = {"is_faithful": False, "explanation": "No answer or citations provided."}
        emit_event(event_callback, "evaluation", step="faithfulness", **result)
        return result

    citation_ids = {str(citation) for citation in citations}
    cited_paragraphs = [p for p in paragraphs if str(p.get("display_id")) in citation_ids]
    if not cited_paragraphs:
        result = {"is_faithful": False, "explanation": f"Cited IDs {citations} not found."}
        emit_event(event_callback, "evaluation", step="faithfulness", **result)
        return result

    context, _, budget = build_paragraph_context(
        cited_paragraphs,
        total_budget_tokens=EVALUATION_CONTEXT_TOKENS,
        per_paragraph_budget_tokens=EVALUATION_PARAGRAPH_TOKENS,
    )
    emit_budget_event(event_callback, "faithfulness_context", budget)

    prompt = f"""
You are a meticulous fact-checker. Determine if the 'ANSWER' is fully supported by the 'SOURCE PARAGRAPHS'.
The answer is 'faithful' only if every single piece of information it contains is directly stated or logically derived from the source paragraphs.

QUESTION: "{question}"
ANSWER TO VERIFY: "{answer}"
SOURCE PARAGRAPHS:
{context}

Respond with a JSON object: {{"is_faithful": boolean, "explanation": "brief reasoning"}}.
"""

    resp = llm.chat(model=model_config.evaluation_model, messages=[{"role": "user", "content": prompt}], temperature=0.0)

    metrics_log.append(
        {
            "step": "eval_faithfulness",
            "model": model_config.evaluation_model,
            "latency_s": resp["latency_s"],
            "prompt_tokens": resp["prompt_tokens"],
            "completion_tokens": resp["completion_tokens"],
            "total_tokens": resp["total_tokens"],
        }
    )
    result = parse_json_from_response(resp["text"])
    emit_event(event_callback, "evaluation", step="faithfulness", metrics=metrics_log[-1], **result)
    return result


def evaluate_answer_relevance(
    question: str,
    answer: str,
    metrics_log: List[Dict[str, Any]],
    event_callback: EventCallback = None,
) -> Dict[str, Any]:
    print("\n--- Evaluating Answer Relevance ---")
    emit_event(
        event_callback,
        "step",
        step="answer_relevance",
        status="started",
        message="Scoring how directly the answer addresses the question",
    )
    prompt = f"""
Score how well the 'ANSWER' addresses the 'ORIGINAL QUESTION' on a scale from 0.0 to 1.0.
- A score of 1.0 means the answer completely and directly answers the question.
- A score of 0.0 means the answer is completely irrelevant.

ORIGINAL QUESTION: "{question}"
ANSWER: "{answer}"

Respond with a JSON object: {{"score": float, "justification": "brief reasoning"}}.
"""

    resp = llm.chat(model=model_config.evaluation_model, messages=[{"role": "user", "content": prompt}], temperature=0.0)

    metrics_log.append(
        {
            "step": "eval_answer_relevance",
            "model": model_config.evaluation_model,
            "latency_s": resp["latency_s"],
            "prompt_tokens": resp["prompt_tokens"],
            "completion_tokens": resp["completion_tokens"],
            "total_tokens": resp["total_tokens"],
        }
    )
    parsed = parse_json_from_response(resp["text"])
    result = {"score": parsed.get("score", 0.0), "justification": parsed.get("justification", "")}
    emit_event(event_callback, "evaluation", step="answer_relevance", metrics=metrics_log[-1], **result)
    return result


def evaluate_retrieval_relevance(
    question: str,
    paragraphs: List[Dict[str, Any]],
    metrics_log: List[Dict[str, Any]],
    event_callback: EventCallback = None,
) -> Dict[str, Any]:
    print("\n--- Evaluating Retrieval Relevance ---")
    emit_event(
        event_callback,
        "step",
        step="retrieval_relevance",
        status="started",
        message="Scoring whether retrieved paragraphs contain useful evidence",
        paragraphs=len(paragraphs),
    )
    context, _, budget = build_paragraph_context(
        paragraphs,
        total_budget_tokens=EVALUATION_CONTEXT_TOKENS,
        per_paragraph_budget_tokens=EVALUATION_PARAGRAPH_TOKENS,
    )
    emit_budget_event(event_callback, "retrieval_relevance_context", budget)

    prompt = f"""
Score how relevant the provided 'RETRIEVED PARAGRAPHS' are for answering the 'ORIGINAL QUESTION' on a scale from 0.0 to 1.0.
- A score of 1.0 means the paragraphs contain all the necessary information.
- A score of 0.0 means the paragraphs are completely irrelevant.

ORIGINAL QUESTION: "{question}"
RETRIEVED PARAGRAPHS:
{context}

Respond with a JSON object: {{"score": float, "justification": "brief reasoning"}}.
"""

    resp = llm.chat(model=model_config.evaluation_model, messages=[{"role": "user", "content": prompt}], temperature=0.0)

    metrics_log.append(
        {
            "step": "eval_retrieval_relevance",
            "model": model_config.evaluation_model,
            "latency_s": resp["latency_s"],
            "prompt_tokens": resp["prompt_tokens"],
            "completion_tokens": resp["completion_tokens"],
            "total_tokens": resp["total_tokens"],
        }
    )
    parsed = parse_json_from_response(resp["text"])
    result = {"score": parsed.get("score", 0.0), "justification": parsed.get("justification", "")}
    emit_event(event_callback, "evaluation", step="retrieval_relevance", metrics=metrics_log[-1], **result)
    return result


