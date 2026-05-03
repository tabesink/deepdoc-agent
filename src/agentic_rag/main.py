#!/usr/bin/env python3
"""
Main entry point for the Agentic RAG system.
Can be imported as a module or run directly.
"""

import sys
import argparse
import hashlib
import queue
import threading
from pathlib import Path

# Add the src directory to the path so we can import our package
src_path = Path(__file__).parent.parent.parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from typing import Any, Dict, Iterator, List, Optional

import pandas as pd  # type: ignore[import-not-found]

from agentic_rag.config import pricing_config
from agentic_rag.evidence_cache import (
    build_document_fingerprint,
    build_settings_fingerprint,
    evidence_cache,
)
from agentic_rag.events import AgentEvent, EventCallback, emit_event
from agentic_rag.metrics import summarize_metrics
from agentic_rag.retriever.document_processor import DocumentProcessor
from agentic_rag.agents.navigator import navigate_document
from agentic_rag.agents.synthesizer import generate_answer
from agentic_rag.agents.evaluator import (
    evaluate_answer_relevance,
    evaluate_faithfulness,
    evaluate_retrieval_relevance,
)

NUM_CHUNKS = 20
MAX_SELECTED_PER_DEPTH = 4
MAX_CHILDREN_PER_CHUNK = 6


def _doc_id_for_source(url: Optional[str], local_pdf: Optional[str]) -> str:
    source = local_pdf or url or "default"
    digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]
    return f"doc_{digest}"


def run_sample(
    question: str,
    url: Optional[str] = None,
    local_pdf: Optional[str] = None,
    max_depth: int = 2,
    max_pages: int = 920,
    evaluate: bool = False,
    session_id: Optional[str] = None,
    event_callback: EventCallback = None,
) -> Dict[str, Any]:
    if not url and not local_pdf:
        raise ValueError("Provide a PDF URL, a local PDF path, or upload a PDF before asking questions.")

    metrics_log: List[Dict[str, Any]] = []
    doc_id = _doc_id_for_source(url, local_pdf)
    cached_pdf_path = Path("data") / "raw" / f"{doc_id}.pdf"
    document_fingerprint = build_document_fingerprint(
        url=url,
        local_pdf=local_pdf,
        cached_pdf_path=cached_pdf_path,
    )
    settings_fingerprint = build_settings_fingerprint(
        max_pages=max_pages,
        max_depth=max_depth,
        num_chunks=NUM_CHUNKS,
        max_selected_per_depth=MAX_SELECTED_PER_DEPTH,
        max_children_per_chunk=MAX_CHILDREN_PER_CHUNK,
    )
    cache_lookup = evidence_cache.lookup(
        doc_id=doc_id,
        question=question,
        document_fingerprint=document_fingerprint,
        settings_fingerprint=settings_fingerprint,
    )

    if cache_lookup["status"] in {"hit", "warm_start"}:
        cache_entry = cache_lookup["entry"]
        emit_event(
            event_callback,
            "cache",
            status=cache_lookup["status"],
            mode=cache_lookup["mode"],
            score=cache_lookup["score"],
            paragraphs=len(cache_entry.get("paragraphs", [])),
        )
        if cache_lookup["mode"] == "exact":
            final_answer_result = {"answer": cache_entry["answer"], "citations": cache_entry["citations"]}
            navigation_result = {
                "paragraphs": cache_entry["paragraphs"],
                "scratchpad": cache_entry.get("scratchpad_summary", ""),
                "selected_paths": cache_entry.get("selected_paths", []),
            }
            emit_event(event_callback, "answer", **final_answer_result)
        else:
            navigation_result = {
                "paragraphs": cache_entry["paragraphs"],
                "scratchpad": cache_entry.get("scratchpad_summary", "evidence cache warm start"),
                "selected_paths": cache_entry.get("selected_paths", []),
            }
            final_answer_result = generate_answer(
                question,
                navigation_result["paragraphs"],
                metrics_log=metrics_log,
                event_callback=event_callback,
            )
            evidence_cache.store(
                doc_id=doc_id,
                question=question,
                document_fingerprint=document_fingerprint,
                settings_fingerprint=settings_fingerprint,
                paragraphs=navigation_result["paragraphs"],
                answer=final_answer_result["answer"],
                citations=final_answer_result["citations"],
                selected_paths=_selected_paths(navigation_result),
                scratchpad_summary=_scratchpad_summary(navigation_result),
                session_id=session_id,
            )

        faithfulness_result, answer_relevance_result, retrieval_relevance_result = _maybe_evaluate(
            evaluate,
            question,
            final_answer_result,
            navigation_result,
            metrics_log,
            event_callback,
        )
        summary = _build_summary(question, faithfulness_result, answer_relevance_result, retrieval_relevance_result)
        metrics_summary = summarize_metrics(metrics_log)
        emit_event(event_callback, "metrics", **metrics_summary)
        emit_event(event_callback, "summary", **summary)
        return {
            "navigation_result": navigation_result,
            "final_answer_result": final_answer_result,
            "faithfulness_result": faithfulness_result,
            "answer_relevance_result": answer_relevance_result,
            "retrieval_relevance_result": retrieval_relevance_result,
            "metrics": _metrics_dataframe(metrics_log),
            "metrics_summary": metrics_summary,
            "summary": summary,
        }

    emit_event(
        event_callback,
        "cache",
        status=cache_lookup["status"],
        mode=cache_lookup["mode"],
        score=cache_lookup["score"],
        paragraphs=cache_lookup["paragraphs"],
        reason=cache_lookup.get("reason"),
    )
    emit_event(
        event_callback,
        "step",
        step="document",
        status="started",
        message="Preparing document for retrieval",
        source=local_pdf or url,
        max_pages=max_pages,
    )
    
    # If caching/chunking via DocumentProcessor is desired
    if url or local_pdf:
        processor = DocumentProcessor(
            doc_id=doc_id, 
            url=url, 
            local_pdf_path=Path(local_pdf) if local_pdf else None,
            num_chunks=NUM_CHUNKS,  # Use notebook's chunking strategy (20 large chunks)
            max_pages=max_pages  # Pass max_pages to enforce limit
        )
        # This returns LangChain Document objects; convert to simple dict chunks for our pipeline
        lc_chunks = processor.process()
        document_chunks = [
            {"id": idx, "text": doc.page_content}
            for idx, doc in enumerate(lc_chunks)
        ]
    else:
        document_chunks = []
    emit_event(
        event_callback,
        "document",
        status="ready",
        chunks=len(document_chunks),
        source=local_pdf or url,
    )
    document_fingerprint = build_document_fingerprint(
        url=url,
        local_pdf=local_pdf,
        cached_pdf_path=cached_pdf_path,
    )

    navigation_result = navigate_document(
        question,
        document_chunks,
        max_depth=max_depth,
        metrics_log=metrics_log,
        max_selected_per_depth=MAX_SELECTED_PER_DEPTH,
        max_children_per_chunk=MAX_CHILDREN_PER_CHUNK,
        event_callback=event_callback,
    )

    final_answer_result = generate_answer(
        question,
        navigation_result["paragraphs"],
        metrics_log=metrics_log,
        event_callback=event_callback,
    )

    evidence_cache.store(
        doc_id=doc_id,
        question=question,
        document_fingerprint=document_fingerprint,
        settings_fingerprint=settings_fingerprint,
        paragraphs=navigation_result["paragraphs"],
        answer=final_answer_result["answer"],
        citations=final_answer_result["citations"],
        selected_paths=_selected_paths(navigation_result),
        scratchpad_summary=_scratchpad_summary(navigation_result),
        session_id=session_id,
    )

    faithfulness_result, answer_relevance_result, retrieval_relevance_result = _maybe_evaluate(
        evaluate,
        question,
        final_answer_result,
        navigation_result,
        metrics_log,
        event_callback,
    )

    df_metrics = _metrics_dataframe(metrics_log)

    summary = _build_summary(question, faithfulness_result, answer_relevance_result, retrieval_relevance_result)
    metrics_summary = summarize_metrics(metrics_log)
    emit_event(event_callback, "metrics", **metrics_summary)
    emit_event(event_callback, "summary", **summary)

    return {
        "navigation_result": navigation_result,
        "final_answer_result": final_answer_result,
        "faithfulness_result": faithfulness_result,
        "answer_relevance_result": answer_relevance_result,
        "retrieval_relevance_result": retrieval_relevance_result,
        "metrics": df_metrics,
        "metrics_summary": metrics_summary,
        "summary": summary,
    }


def _maybe_evaluate(
    evaluate: bool,
    question: str,
    final_answer_result: Dict[str, Any],
    navigation_result: Dict[str, Any],
    metrics_log: List[Dict[str, Any]],
    event_callback: EventCallback,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    if not evaluate:
        skipped = {"skipped": True, "reason": "Evaluation disabled for lightweight mode."}
        emit_event(event_callback, "evaluation", step="all", **skipped)
        return skipped, {"score": 0.0, **skipped}, {"score": 0.0, **skipped}

    faithfulness_result = evaluate_faithfulness(
        question,
        final_answer_result["answer"],
        final_answer_result["citations"],
        navigation_result["paragraphs"],
        metrics_log=metrics_log,
        event_callback=event_callback,
    )
    answer_relevance_result = evaluate_answer_relevance(
        question,
        final_answer_result["answer"],
        metrics_log=metrics_log,
        event_callback=event_callback,
    )
    retrieval_relevance_result = evaluate_retrieval_relevance(
        question,
        navigation_result["paragraphs"],
        metrics_log=metrics_log,
        event_callback=event_callback,
    )
    return faithfulness_result, answer_relevance_result, retrieval_relevance_result


def _selected_paths(navigation_result: Dict[str, Any]) -> List[str]:
    explicit_paths = navigation_result.get("selected_paths")
    if explicit_paths:
        return [str(path) for path in explicit_paths]

    paths = []
    for paragraph in navigation_result.get("paragraphs", []):
        display_id = paragraph.get("display_id")
        if display_id is not None:
            paths.append(str(display_id))
    return sorted(set(paths))


def _scratchpad_summary(navigation_result: Dict[str, Any]) -> str:
    scratchpad = str(navigation_result.get("scratchpad", "")).strip()
    return scratchpad[-2000:]


def _metrics_dataframe(metrics_log: List[Dict[str, Any]]) -> pd.DataFrame:
    if not metrics_log:
        return pd.DataFrame()

    df_metrics = pd.DataFrame(metrics_log)

    def calculate_cost(row):
        prices = pricing_config.prices_per_million_tokens.get(row["model"], {"input": 0.0, "output": 0.0})
        input_cost = (row["prompt_tokens"] / 1_000_000) * prices["input"]
        output_cost = (row["completion_tokens"] / 1_000_000) * prices["output"]
        return input_cost + output_cost

    df_metrics["cost_usd"] = df_metrics.apply(calculate_cost, axis=1)
    return df_metrics


def _build_summary(
    question: str,
    faithfulness_result: Dict[str, Any],
    answer_relevance_result: Dict[str, Any],
    retrieval_relevance_result: Dict[str, Any],
) -> Dict[str, Any]:
    if faithfulness_result.get("skipped"):
        faithfulness_check = "SKIPPED"
    else:
        faithfulness_check = "PASSED" if faithfulness_result.get("is_faithful") else "FAILED"
    return {
        "question": question,
        "faithfulness_check": faithfulness_check,
        "answer_relevance_score": answer_relevance_result.get("score", 0.0),
        "retrieval_relevance_score": retrieval_relevance_result.get("score", 0.0),
    }


def run_sample_events(
    question: str,
    url: Optional[str] = None,
    local_pdf: Optional[str] = None,
    max_depth: int = 2,
    max_pages: int = 920,
    evaluate: bool = False,
    session_id: Optional[str] = None,
) -> Iterator[AgentEvent]:
    event_queue: "queue.Queue[AgentEvent | None]" = queue.Queue()

    def enqueue(event: AgentEvent) -> None:
        event_queue.put(event)

    def worker() -> None:
        try:
            run_sample(
                question=question,
                url=url,
                local_pdf=local_pdf,
                max_depth=max_depth,
                max_pages=max_pages,
                evaluate=evaluate,
                session_id=session_id,
                event_callback=enqueue,
            )
            enqueue({"type": "done"})
        except Exception as exc:
            enqueue({"type": "error", "message": str(exc)})
        finally:
            event_queue.put(None)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    while True:
        event = event_queue.get()
        if event is None:
            break
        yield event


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Agentic RAG over a URL or local PDF path.")
    parser.add_argument("--question", type=str, default="What are the requirements for filing a motion to compel discovery, including formatting and signatures?", help="Question to answer")
    parser.add_argument("--url", type=str, default="https://www.uspto.gov/sites/default/files/documents/tbmp-Master-June2024.pdf", help="URL to a PDF document")
    parser.add_argument("--pdf", type=str, default=None, help="Path to a local PDF file (e.g., data/raw/tbmp.pdf)")
    parser.add_argument("--max-pages", type=int, default=920, help="Maximum number of pages to process")
    parser.add_argument("--depth", type=int, default=2, help="Navigation depth for chunk routing")
    parser.add_argument("--evaluate", action="store_true", help="Run optional evaluators")
    args = parser.parse_args()

    question = args.question
    url = args.url
    local_pdf = args.pdf

    result = run_sample(question, url=url, local_pdf=local_pdf, max_depth=args.depth, max_pages=args.max_pages, evaluate=args.evaluate)
    print("\n--- Final Answer ---")
    print(result["final_answer_result"].get("answer", "<no answer>"))
    citations = result["final_answer_result"].get("citations", [])
    if citations:
        print("\nCitations (paragraph IDs):", ", ".join(map(str, citations)))
    else:
        print("\nCitations (paragraph IDs): <none>")
    print(result["summary"]) 


