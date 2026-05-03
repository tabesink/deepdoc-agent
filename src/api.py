#!/usr/bin/env python3
"""
FastAPI server exposing Agentic RAG endpoints for client CLI/UI.

Run:
  uvicorn api:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agentic_rag.main import run_sample, run_sample_events
from agentic_rag.query_intent import classify_turn


app = FastAPI(title="Agentic RAG API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class InvokeRequest(BaseModel):
    question: str
    url: Optional[str] = None
    pdf_path: Optional[str] = None
    max_pages: int = 500
    depth: int = 2
    evaluate: bool = False
    session_id: Optional[str] = None


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/invoke")
def invoke(req: InvokeRequest) -> Dict[str, Any]:
    if not req.question or not req.question.strip():
        raise HTTPException(status_code=400, detail="question is required")

    intent = classify_turn(req.question)
    if intent.reply:
        return {
            "question": req.question.strip(),
            "answer": intent.reply,
            "citations": [],
            "faithfulness": "SKIPPED",
            "answer_relevance": 0.0,
            "retrieval_relevance": 0.0,
            "metrics": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
            },
        }

    try:
        result = run_sample(
            question=req.question.strip(),
            url=req.url,
            local_pdf=req.pdf_path,
            max_depth=req.depth,
            max_pages=req.max_pages,
            evaluate=req.evaluate,
            session_id=req.session_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    # Return only structured fields that a client UI needs
    return {
        "question": result["summary"]["question"],
        "answer": result["final_answer_result"]["answer"],
        "citations": result["final_answer_result"].get("citations", []),
        "faithfulness": result["summary"]["faithfulness_check"],
        "answer_relevance": result["summary"]["answer_relevance_score"],
        "retrieval_relevance": result["summary"]["retrieval_relevance_score"],
        "metrics": result.get("metrics_summary", {}),
    }


@app.post("/invoke/stream")
def invoke_stream(req: InvokeRequest) -> StreamingResponse:
    if not req.question or not req.question.strip():
        raise HTTPException(status_code=400, detail="question is required")

    def event_stream():
        intent = classify_turn(req.question)
        if intent.reply:
            yield json.dumps({"type": "intent", "intent": intent.intent, "routed_to": "local_reply"}) + "\n"
            yield json.dumps({"type": "answer", "answer": intent.reply, "citations": []}) + "\n"
            yield json.dumps(
                {
                    "type": "metrics",
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                }
            ) + "\n"
            yield json.dumps(
                {
                    "type": "summary",
                    "question": req.question.strip(),
                    "faithfulness_check": "SKIPPED",
                    "answer_relevance_score": 0.0,
                    "retrieval_relevance_score": 0.0,
                }
            ) + "\n"
            yield json.dumps({"type": "done"}) + "\n"
            return

        for event in run_sample_events(
            question=req.question.strip(),
            url=req.url,
            local_pdf=req.pdf_path,
            max_depth=req.depth,
            max_pages=req.max_pages,
            evaluate=req.evaluate,
            session_id=req.session_id,
        ):
            yield json.dumps(event, default=str) + "\n"

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)) -> Dict[str, str]:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail="filename is required")
    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="only PDF files are supported")

    upload_dir = Path("data") / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / f"{uuid.uuid4().hex}_{filename}"

    try:
        with saved_path.open("wb") as out_file:
            shutil.copyfileobj(file.file, out_file)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"failed to save upload: {exc}")
    finally:
        await file.close()

    return {"filename": filename, "pdf_path": str(saved_path.resolve())}


