from typing import Any, Dict, List

from tqdm.auto import tqdm

from ..events import EventCallback, emit_event
from ..llm import llm
from ..retriever.chunker import split_text_into_chunks
from ..token_budget import SYNTHESIS_PARAGRAPH_TOKENS, trim_text_to_tokens
from .router import route_to_chunks


def navigate_document(
    question: str,
    initial_chunks: List[Dict[str, Any]],
    max_depth: int,
    metrics_log: List[Dict[str, Any]],
    max_selected_per_depth: int = 4,
    max_children_per_chunk: int = 6,
    event_callback: EventCallback = None,
) -> Dict[str, Any]:
    scratchpad = ""
    current_chunks = initial_chunks
    final_paragraphs: List[Dict[str, Any]] = []
    selected_paths: List[str] = []

    chunk_paths = {chunk["id"]: str(chunk["id"]) for chunk in initial_chunks}
    emit_event(
        event_callback,
        "step",
        step="navigation",
        status="started",
        message=f"Navigating {len(initial_chunks)} chunks with max depth {max_depth}",
        chunks=len(initial_chunks),
        max_depth=max_depth,
    )

    for depth in tqdm(range(max_depth), desc="Navigating Document"):
        emit_event(
            event_callback,
            "navigation_depth",
            depth=depth,
            status="started",
            chunks_evaluated=len(current_chunks),
        )
        result = route_to_chunks(
            question,
            current_chunks,
            scratchpad,
            depth,
            metrics_log,
            max_selected=max_selected_per_depth,
            event_callback=event_callback,
        )
        scratchpad = result["scratchpad"]
        selected_ids = result["selected_ids"]

        if not selected_ids:
            print("\nNavigation stopped: No relevant chunks selected.")
            emit_event(
                event_callback,
                "navigation_depth",
                depth=depth,
                status="stopped",
                selected_ids=[],
                message="No relevant chunks selected",
            )
            final_paragraphs = []
            break

        selected_chunks = [c for c in current_chunks if c["id"] in selected_ids]
        depth_selected_paths = [chunk_paths[chunk["id"]] for chunk in selected_chunks if chunk["id"] in chunk_paths]
        selected_paths.extend(depth_selected_paths)
        emit_event(
            event_callback,
            "navigation_depth",
            depth=depth,
            status="selected",
            selected_ids=selected_ids,
            selected_paths=depth_selected_paths,
            selected_count=len(selected_chunks),
        )

        next_level_chunks: List[Dict[str, Any]] = []
        next_chunk_id_counter = 0
        for chunk in selected_chunks:
            parent_path = chunk_paths[chunk["id"]]
            sub_chunks = split_text_into_chunks(chunk["text"], num_chunks=max_children_per_chunk)

            for i, sub_chunk in enumerate(sub_chunks[:max_children_per_chunk]):
                new_id = next_chunk_id_counter
                sub_chunk["id"] = new_id
                sub_chunk["text"], _ = trim_text_to_tokens(sub_chunk["text"], SYNTHESIS_PARAGRAPH_TOKENS)
                chunk_paths[new_id] = f"{parent_path}.{i}"
                next_level_chunks.append(sub_chunk)
                next_chunk_id_counter += 1

        current_chunks = next_level_chunks
        final_paragraphs = current_chunks
        emit_event(
            event_callback,
            "navigation_depth",
            depth=depth,
            status="expanded",
            next_chunks=len(next_level_chunks),
        )

    print(f"\nNavigation finished. Returning {len(final_paragraphs)} retrieved paragraphs.")
    for chunk in final_paragraphs:
        if chunk["id"] in chunk_paths:
            chunk["display_id"] = chunk_paths[chunk["id"]]

    emit_event(
        event_callback,
        "step",
        step="navigation",
        status="completed",
        message=f"Retrieved {len(final_paragraphs)} paragraphs",
        retrieved_paragraphs=len(final_paragraphs),
    )
    return {"paragraphs": final_paragraphs, "scratchpad": scratchpad, "selected_paths": selected_paths}


