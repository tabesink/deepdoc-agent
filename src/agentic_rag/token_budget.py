from typing import Any, Dict, Iterable, List, Tuple

from .events import EventCallback, emit_event
from .llm import llm


ROUTER_CONTEXT_TOKENS = 24_000
ROUTER_CHUNK_PREVIEW_TOKENS = 240
ROUTER_SCRATCHPAD_TOKENS = 600
SYNTHESIS_CONTEXT_TOKENS = 48_000
SYNTHESIS_PARAGRAPH_TOKENS = 1_800
EVALUATION_CONTEXT_TOKENS = 24_000
EVALUATION_PARAGRAPH_TOKENS = 1_200


def estimate_tokens(text: str) -> int:
    return llm.count_tokens(text or "")


def trim_text_to_tokens(text: str, max_tokens: int) -> Tuple[str, bool]:
    if max_tokens <= 0:
        return "", bool(text)
    if estimate_tokens(text) <= max_tokens:
        return text, False

    max_chars = max(max_tokens * 4, 0)
    trimmed = text[:max_chars].rstrip()
    return f"{trimmed}\n[truncated]", True


def build_chunk_previews(
    chunks: Iterable[Dict[str, Any]],
    total_budget_tokens: int = ROUTER_CONTEXT_TOKENS,
    per_chunk_budget_tokens: int = ROUTER_CHUNK_PREVIEW_TOKENS,
) -> Tuple[str, Dict[str, Any]]:
    lines: List[str] = []
    used_tokens = 0
    included = 0
    trimmed_chunks = 0
    skipped_chunks = 0

    for chunk in chunks:
        preview, was_trimmed = trim_text_to_tokens(str(chunk.get("text", "")), per_chunk_budget_tokens)
        block = f"CHUNK {chunk['id']}:\n{preview}"
        block_tokens = estimate_tokens(block)
        if used_tokens + block_tokens > total_budget_tokens:
            skipped_chunks += 1
            continue
        lines.append(block)
        used_tokens += block_tokens
        included += 1
        if was_trimmed:
            trimmed_chunks += 1

    return "\n\n".join(lines), {
        "budget_tokens": total_budget_tokens,
        "used_tokens": used_tokens,
        "included": included,
        "trimmed": trimmed_chunks,
        "skipped": skipped_chunks,
    }


def build_paragraph_context(
    paragraphs: Iterable[Dict[str, Any]],
    total_budget_tokens: int,
    per_paragraph_budget_tokens: int,
) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
    blocks: List[str] = []
    kept: List[Dict[str, Any]] = []
    used_tokens = 0
    trimmed_paragraphs = 0
    skipped_paragraphs = 0

    for paragraph in paragraphs:
        paragraph_id = paragraph.get("display_id", paragraph.get("id"))
        text, was_trimmed = trim_text_to_tokens(str(paragraph.get("text", "")), per_paragraph_budget_tokens)
        block = f"PARAGRAPH {paragraph_id}:\n{text}"
        block_tokens = estimate_tokens(block)
        if used_tokens + block_tokens > total_budget_tokens:
            skipped_paragraphs += 1
            continue
        blocks.append(block)
        kept.append(paragraph)
        used_tokens += block_tokens
        if was_trimmed:
            trimmed_paragraphs += 1

    return "\n\n".join(blocks), kept, {
        "budget_tokens": total_budget_tokens,
        "used_tokens": used_tokens,
        "included": len(kept),
        "trimmed": trimmed_paragraphs,
        "skipped": skipped_paragraphs,
    }


def emit_budget_event(
    event_callback: EventCallback,
    stage: str,
    budget: Dict[str, Any],
) -> None:
    if not budget.get("trimmed") and not budget.get("skipped"):
        return
    emit_event(event_callback, "budget", stage=stage, **budget)

