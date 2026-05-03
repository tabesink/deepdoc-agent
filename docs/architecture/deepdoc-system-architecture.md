# DeepDoc Agent System Architecture

## Purpose

This document is for developers and coding agents who need to understand, maintain, or extend the DeepDoc agent runtime implemented under `src`.

It explains how a question moves from the HTTP API or CLI into the agentic RAG pipeline, how PDF evidence is processed and narrowed, how answers and citations are generated, and where operational state, configuration, events, and risks live.

After reading this document, a maintainer should be able to:

1. Identify the correct entrypoint for API, CLI, streaming, or direct pipeline work.
2. Trace the core data flow from `InvokeRequest` to final answer and metrics.
3. Understand which files own retrieval, navigation, synthesis, evaluation, caching, and configuration.
4. Make focused changes without breaking citation, streaming, token budget, or cache invariants.

> DeepDoc is a lightweight agentic RAG system for PDF question answering: it ingests a PDF, recursively routes through document chunks, synthesizes a cited answer from retrieved paragraphs, and optionally evaluates answer quality.

---

# 1. System Goal

DeepDoc answers user questions against an active PDF document with source citations.

The system is intentionally small:

1. `src/api.py` exposes a FastAPI service for clients.
2. `src/agentic_rag/main.py` orchestrates the RAG pipeline.
3. `src/agentic_rag/agents` contains the router, navigator, synthesizer, and evaluator agents.
4. `src/agentic_rag/retriever` downloads or copies PDFs and turns them into chunk artifacts.
5. `cli` provides an external command-line client that starts or calls the API.

The central runtime promise is:

```text
Question + PDF source
  -> document chunks
  -> routed evidence paragraphs
  -> JSON answer with citation IDs
  -> optional quality checks and cost metrics
```

The current implementation is optimized for a local or single-process deployment. It does not provide durable session storage, distributed queues, multi-tenant isolation, or production-grade PDF fetch controls.

---

# 2. Mental Model

| Project Concept | Architecture Meaning |
| --------------- | -------------------- |
| `InvokeRequest` | API request shape for a single user question and optional PDF source. |
| `classify_turn` | Lightweight intent gate that intercepts obvious small talk or help turns before RAG. |
| `run_sample` | Main synchronous orchestration function for the agentic RAG pipeline. |
| `run_sample_events` | Streaming wrapper around `run_sample` using a daemon thread and queue. |
| `DocumentProcessor` | PDF acquisition, text extraction, sentence-aware chunking, and chunk cache owner. |
| `document_chunks` | Top-level chunk list, shaped as dictionaries with `id` and `text`. |
| `navigate_document` | Recursive evidence narrowing loop over chunks and subchunks. |
| `route_to_chunks` | LLM router that chooses relevant chunk IDs at each navigation depth. |
| `scratchpad` | Accumulated router reasoning passed between navigation depths. |
| `display_id` | Stable citation path such as `3.1.0`, derived from chunk expansion lineage. |
| `paragraphs` | Final evidence units passed into synthesis and evaluation. |
| `generate_answer` | Synthesis agent that returns a JSON answer and citation list. |
| `evaluate_*` | Optional evaluator calls for faithfulness, answer relevance, and retrieval relevance. |
| `metrics_log` | Per-LLM-call token, latency, model, and cost input data. |
| `session_evidence_cache` | In-memory cache for repeated or related questions in the same session/document. |
| `AgentEvent` | Streaming event dictionary emitted by pipeline stages. |

---

# 3. Main Architectural Principle

DeepDoc separates the system into three practical boundaries:

1. **Client boundary**: API and CLI code accept user inputs, upload files, start servers, and render responses.
2. **Pipeline boundary**: `agentic_rag.main.run_sample` owns orchestration and the shape of the final result.
3. **Agent boundary**: router, navigator, synthesizer, and evaluator modules own individual LLM tasks.

The important design constraint is that evidence must remain traceable. Chunk IDs may be reassigned during navigation, but final paragraphs receive `display_id` values that synthesis cites and evaluation checks.

---

# 4. High-Level Architecture

```text
Human / CLI / HTTP Client
      |
      v
FastAPI Boundary: src/api.py
      |
      +-- /health
      +-- /upload
      +-- /invoke
      +-- /invoke/stream
      |
      v
Intent Gate: agentic_rag.query_intent.classify_turn
      |
      +-- local reply for obvious small talk/help
      |
      v
Pipeline Orchestrator: agentic_rag.main.run_sample
      |
      +-- Session cache lookup/store
      +-- PDF processing and chunk cache
      +-- Recursive navigation
      +-- Answer synthesis
      +-- Optional evaluation
      +-- Metrics summary
      |
      v
Storage / External Systems
      |
      +-- data/raw/*.pdf
      +-- data/processed/*_chunks.json
      +-- data/uploads/*.pdf
      +-- OpenAI-compatible chat completions API
```

The CLI is outside the `src` runtime but is an important caller:

```text
cli/main.py
  -> cli/parser.py
  -> cli/ui_commands.py or cli/chat_handler.py
  -> cli/agent_stream.py
  -> HTTP API at src/api.py
```

Direct execution is also supported:

```text
python run_agentic_rag.py
  -> agentic_rag.main.run_sample

python src/agentic_rag/main.py --question ... --url ...
  -> agentic_rag.main.run_sample
```

---

# 5. System Layers and Subsystems

## 5.1 API Layer

Responsibility:

- Expose HTTP endpoints through FastAPI.
- Validate request basics.
- Apply the local intent gate before running full RAG.
- Convert internal pipeline results into client-facing JSON.
- Stream `AgentEvent` dictionaries as newline-delimited JSON.
- Save uploaded PDFs to disk.

Key files:

- `src/api.py`

Inputs:

- `InvokeRequest.question`
- `InvokeRequest.url`
- `InvokeRequest.pdf_path`
- `InvokeRequest.max_pages`
- `InvokeRequest.depth`
- `InvokeRequest.evaluate`
- `InvokeRequest.session_id`
- Uploaded PDF files for `/upload`

Outputs:

- JSON responses from `/invoke`
- NDJSON events from `/invoke/stream`
- Saved PDF path from `/upload`

Must not own:

- LLM prompt construction.
- PDF chunking internals.
- Navigation logic.
- Evaluation policy beyond whether `evaluate` is passed through.

## 5.2 CLI Client Layer

Responsibility:

- Provide `chat`, `query`, `upload`, `server`, and `help` user flows.
- Start the local API server when needed.
- Resolve API host and port from environment.
- Render streaming events for users.
- Maintain a chat `session_id` for cache reuse.

Key files:

- `cli/main.py`
- `cli/parser.py`
- `cli/ui_commands.py`
- `cli/chat_handler.py`
- `cli/agent_stream.py`

Inputs:

- Command-line args.
- Chat commands.
- Environment variables such as `API_HOST`, `API_PORT`, and `DEEPDOC_API_FALLBACK_PORT`.

Outputs:

- HTTP requests to `src/api.py`.
- Console-rendered answers, events, and errors.
- `data/logs/api_server.log` when auto-starting Uvicorn.

Must not own:

- Core RAG logic.
- Citation generation.
- Evaluation scoring.

## 5.3 Orchestration Layer

Responsibility:

- Enforce that document-scoped questions have either a URL or local PDF.
- Compute a deterministic `doc_id` from source path or URL.
- Consult the session evidence cache.
- Run document processing, navigation, synthesis, optional evaluation, metrics, and summaries.
- Emit events for streaming clients.

Key files:

- `src/agentic_rag/main.py`
- `src/agentic_rag/events.py`
- `src/agentic_rag/metrics.py`

Inputs:

- Question, URL or local PDF path, `max_depth`, `max_pages`, `evaluate`, `session_id`.

Outputs:

- `navigation_result`
- `final_answer_result`
- evaluator result dictionaries
- `metrics` DataFrame
- `metrics_summary`
- `summary`

Must not own:

- HTTP request validation.
- CLI rendering.
- The internals of individual router/synthesis/evaluation prompts.

## 5.4 Retrieval and Document Processing Layer

Responsibility:

- Download remote PDFs or copy local PDFs into the raw data directory.
- Load PDF pages with LangChain `PyPDFLoader`.
- Enforce `max_pages`.
- Split extracted text into sentence-aware chunks.
- Cache processed chunks as JSON.

Key files:

- `src/agentic_rag/retriever/document_processor.py`
- `src/agentic_rag/retriever/chunker.py`

Inputs:

- `doc_id`
- `url`
- `local_pdf_path`
- `data_dir`
- `num_chunks`
- `max_pages`

Outputs:

- `data/raw/{doc_id}.pdf`
- `data/processed/{doc_id}_chunks.json`
- List of LangChain `Document` objects.

Must not own:

- Query understanding.
- LLM routing.
- Citation format.

## 5.5 Navigation and Routing Layer

Responsibility:

- Recursively narrow document chunks into final evidence paragraphs.
- Ask the router LLM to select relevant chunk IDs at each depth.
- Maintain router scratchpad reasoning.
- Re-split selected chunks into child chunks.
- Preserve citation lineage through `display_id`.

Key files:

- `src/agentic_rag/agents/navigator.py`
- `src/agentic_rag/agents/router.py`
- `src/agentic_rag/token_budget.py`

Inputs:

- User question.
- Current chunks.
- Scratchpad.
- Navigation depth.
- Token budget constants.

Outputs:

- `paragraphs`
- `scratchpad`
- `navigation_depth`, `navigation_reasoning`, and `navigation_selection` events.

Must not own:

- Final answer prose.
- Faithfulness scoring.
- API response format.

## 5.6 Synthesis and Evaluation Layer

Responsibility:

- Generate the final answer only from retrieved paragraphs.
- Return citations as normalized string IDs.
- Optionally evaluate faithfulness, answer relevance, and retrieval relevance.
- Add LLM token and latency metrics.

Key files:

- `src/agentic_rag/agents/synthesizer.py`
- `src/agentic_rag/agents/evaluator.py`

Inputs:

- Question.
- Retrieved paragraphs.
- Citation IDs.
- Answer text.

Outputs:

- `{"answer": ..., "citations": [...]}`
- `faithfulness_result`
- `answer_relevance_result`
- `retrieval_relevance_result`

Must not own:

- PDF ingestion.
- Session cache lookup.
- HTTP streaming mechanics.

## 5.7 Configuration and LLM Layer

Responsibility:

- Load `.env` from the project root.
- Configure model names, API key, base URL, and pricing.
- Wrap OpenAI-compatible chat completions.
- Estimate tokens using a local tokenizer when available, otherwise character heuristic.

Key files:

- `src/agentic_rag/config.py`
- `src/agentic_rag/llm.py`
- `src/agentic_rag/token_budget.py`
- `.env.example`
- `pyproject.toml`

Inputs:

- `OPENAI_API_KEY`
- `LLM_BASE_URL`
- model defaults in `ModelConfig`
- pricing defaults in `PricingConfig`

Outputs:

- `llm.chat(...)` responses with text, token counts, and latency.
- Approximate token counts for budget checks.

Must not own:

- Prompt business logic.
- Client-specific environment resolution.

---

# 6. Recommended Project Structure

The existing structure is already close to the recommended boundary:

```text
deepdoc-agent/
  cli/
    main.py
    parser.py
    ui_commands.py
    chat_handler.py
    agent_stream.py
  data/
    logs/
    processed/
    raw/
    uploads/
  docs/
    architecture/
      deepdoc-system-architecture.md
  src/
    api.py
    agentic_rag/
      agents/
        evaluator.py
        navigator.py
        router.py
        synthesizer.py
      retriever/
        chunker.py
        document_processor.py
        loader.py
      config.py
      events.py
      llm.py
      main.py
      metrics.py
      query_intent.py
      session_evidence_cache.py
      token_budget.py
      utils.py
  tests/
    test_lightweight_hardening.py
  pyproject.toml
  .env.example
  run_agentic_rag.py
```

Recommended ownership:

1. Keep HTTP-only behavior in `src/api.py`.
2. Keep pipeline orchestration in `src/agentic_rag/main.py`.
3. Keep individual LLM task prompts in `src/agentic_rag/agents`.
4. Keep PDF and chunk artifact logic in `src/agentic_rag/retriever`.
5. Keep CLI process management and rendering in `cli`.
6. Keep generated files under project-root `data`, not under `src/data`.

Open question:

- The repository contains `src/data/processed/doc_ca9f0f5311fa_chunks.json`, while the runtime defaults use relative `Path("data")`. The preferred artifact root should be standardized before deployment.

---

# 7. Core File and Module Responsibilities

| Path | Responsibility | Important Callers | Notes |
| ---- | -------------- | ----------------- | ----- |
| `src/api.py` | FastAPI app, request model, `/health`, `/invoke`, `/invoke/stream`, `/upload`. | CLI HTTP calls, external HTTP clients. | Applies `classify_turn` before RAG. Uses wildcard CORS. |
| `src/agentic_rag/main.py` | Main orchestration via `run_sample`; streaming via `run_sample_events`; direct CLI args. | `src/api.py`, `run_agentic_rag.py`, direct module execution. | Builds result dictionary and metrics summary. |
| `src/agentic_rag/query_intent.py` | Conservative local routing for small talk/help vs document turns. | `src/api.py`, `cli/main.py`, `cli/ui_commands.py`, tests. | Document-like hints force RAG path. |
| `src/agentic_rag/session_evidence_cache.py` | In-memory exact and related question cache keyed by session and doc. | `run_sample`, tests. | No persistence; max 64 entries by default. |
| `src/agentic_rag/retriever/document_processor.py` | PDF download/copy, `PyPDFLoader`, page limit, chunk JSON cache. | `run_sample`. | Paths are relative to process CWD unless `data_dir` changes. |
| `src/agentic_rag/retriever/chunker.py` | Shared sentence chunking helper used by navigation expansion. | `navigator.py`. | Ensures NLTK tokenizers when needed. |
| `src/agentic_rag/agents/navigator.py` | Multi-depth evidence narrowing and `display_id` path assignment. | `run_sample`. | Stops with no paragraphs if router selects nothing. |
| `src/agentic_rag/agents/router.py` | LLM prompt for selecting relevant chunk IDs. | `navigate_document`. | Parses JSON with `parse_json_from_response`; bad JSON can select nothing. |
| `src/agentic_rag/agents/synthesizer.py` | LLM prompt for final answer and citations. | `run_sample`, cache warm starts. | Requires JSON answer shape; no paragraphs returns fallback answer. |
| `src/agentic_rag/agents/evaluator.py` | Optional faithfulness, answer relevance, retrieval relevance evaluators. | `_maybe_evaluate`. | Faithfulness requires citation IDs to match paragraph `display_id`. |
| `src/agentic_rag/token_budget.py` | Token budget constants, approximate counting, trimming, budget events. | Router, navigator, synthesizer, evaluator, tests. | Uses `llm.count_tokens`, often approximate for OpenAI models. |
| `src/agentic_rag/metrics.py` | Cost and token summary aggregation. | `run_sample`. | Uses pricing defaults from `PricingConfig`. |
| `src/agentic_rag/config.py` | Model, API, and pricing configuration. | `llm.py`, agents, metrics. | Loads project-root `.env`; `OPENAI_API_KEY` may be `None`. |
| `src/agentic_rag/llm.py` | OpenAI-compatible chat client and token counting. | Router, synthesizer, evaluator, token budget. | Instantiates singleton `llm` at import time. |
| `src/agentic_rag/events.py` | `AgentEvent`, `EventCallback`, `emit_event`. | Pipeline and agent modules. | Streaming contract is dictionary based. |
| `src/agentic_rag/utils.py` | JSON extraction from LLM text. | Router, synthesizer, evaluator. | Parse failure returns an empty object. |
| `cli/agent_stream.py` | API base URL resolution, server startup, upload, stream iteration, rendering. | `cli/main.py`, `cli/ui_commands.py`, `cli/chat_handler.py`. | Starts Uvicorn with `cwd=src` and `PYTHONPATH=src`. |
| `tests/test_lightweight_hardening.py` | Lightweight behavior tests for intent, budgets, cache, API bypass. | Test runner. | No full LLM integration tests are present. |

---

# 8. Domain Types and Artifacts

## 8.1 Request Types

`src/api.py` defines `InvokeRequest`:

| Field | Meaning | Default |
| ----- | ------- | ------- |
| `question` | User question to answer or classify. | Required |
| `url` | Remote PDF URL. | `None` |
| `pdf_path` | Local PDF path, often returned by `/upload`. | `None` |
| `max_pages` | Maximum pages loaded from the PDF. | `500` |
| `depth` | Navigation depth passed as `max_depth`. | `2` |
| `evaluate` | Whether to run optional evaluators. | `False` |
| `session_id` | Session cache key. | `None` |

## 8.2 Pipeline Result Shape

`run_sample` returns a dictionary with:

| Key | Meaning |
| --- | ------- |
| `navigation_result` | `{"paragraphs": [...], "scratchpad": ...}` from `navigate_document`. |
| `final_answer_result` | `{"answer": ..., "citations": [...]}` from `generate_answer`. |
| `faithfulness_result` | Evaluator result or skipped placeholder. |
| `answer_relevance_result` | Evaluator result or skipped placeholder. |
| `retrieval_relevance_result` | Evaluator result or skipped placeholder. |
| `metrics` | `pandas.DataFrame` of per-step LLM metrics. |
| `metrics_summary` | Token and estimated cost totals from `summarize_metrics`. |
| `summary` | Stable top-level question, faithfulness, and relevance scores. |

## 8.3 Durable Artifacts

| Artifact | Owner | Meaning |
| -------- | ----- | ------- |
| `data/raw/{doc_id}.pdf` | `DocumentProcessor` | Downloaded or copied PDF source. |
| `data/processed/{doc_id}_chunks.json` | `DocumentProcessor` | Cached LangChain `Document` chunk list. |
| `data/uploads/{uuid}_{filename}.pdf` | `src/api.py` | Uploaded PDF saved by `/upload`. |
| `data/logs/api_server.log` | `cli/agent_stream.py` | Uvicorn stdout/stderr when CLI starts the API. |

## 8.4 Transient State

| State | Owner | Lifetime |
| ----- | ----- | -------- |
| `metrics_log` | `run_sample` | One pipeline invocation. |
| `scratchpad` | `navigate_document` | One navigation invocation. |
| `event_queue` | `run_sample_events` | One streaming request. |
| `session_evidence_cache` | module singleton | Current Python process only. |

---

# 9. Naming Conventions

1. Document IDs use `_doc_id_for_source(url, local_pdf)`, which hashes the source string with SHA1 and returns `doc_<12 hex chars>`.
2. Top-level chunks use integer `id` values assigned after `DocumentProcessor.process`.
3. Navigation child chunk IDs are reassigned locally at each expansion level.
4. Citation-stable IDs use `display_id`, derived from `chunk_paths`, for example `2.0.4`.
5. Metrics step names use strings such as `route_depth_0`, `synthesis`, `eval_faithfulness`, `eval_answer_relevance`, and `eval_retrieval_relevance`.
6. Streaming events use dictionary field `type`, with values such as `step`, `cache`, `budget`, `document`, `navigation_depth`, `navigation_reasoning`, `navigation_selection`, `answer`, `evaluation`, `metrics`, `summary`, `error`, and `done`.

---

# 10. Metadata, Configuration, and Environment Standard

## 10.1 Project Configuration

`pyproject.toml` declares:

| Setting | Value |
| ------- | ----- |
| Project name | `localtest-agentic-rag` |
| Python | `>=3.10` |
| Core runtime dependencies | `openai`, `fastapi`, `uvicorn`, `python-dotenv`, `python-multipart`, `requests`, `pypdf`, `langchain-community`, `langchain-core`, `transformers`, `nltk`, `pandas`, `tqdm` |

No console script is defined in the observed `pyproject.toml`. CLI usage is therefore likely direct module execution, a local alias, or external packaging not represented in this file.

## 10.2 Environment Variables

| Variable | Used By | Purpose |
| -------- | ------- | ------- |
| `OPENAI_API_KEY` | `src/agentic_rag/config.py` | API key for the OpenAI-compatible LLM client. |
| `LLM_BASE_URL` | `src/agentic_rag/config.py` | Optional OpenAI-compatible base URL; defaults to `https://api.openai.com/v1`. |
| `API_HOST` | `cli/agent_stream.py`, `.env.example` | API host for CLI clients. |
| `HOST` | `cli/agent_stream.py` | Fallback API host name. |
| `API_PORT` | `cli/agent_stream.py`, `.env.example` | API port for CLI clients. |
| `PORT` | `cli/agent_stream.py` | Fallback API port. |
| `DEEPDOC_API_FALLBACK_PORT` | `cli/agent_stream.py` | Fallback port when a configured local server lacks `/invoke/stream`; default `8001`. |
| `LIGHTRAG_API_KEY` | `cli/agent_stream.py` | Optional `X-API-Key` header for requests. |
| `PYTHONPATH` | `cli/agent_stream.py` | Set to `src` when CLI starts Uvicorn. |

`.env.example` currently includes:

```text
OPENAI_API_KEY=xxx
API_HOST=localhost
API_PORT=8000
```

## 10.3 Model Defaults

`ModelConfig` in `src/agentic_rag/config.py` uses:

| Purpose | Default |
| ------- | ------- |
| Router model | `gpt-4o-mini` |
| Synthesis model | `gpt-4o-mini` |
| Evaluation model | `gpt-4o-mini` |

## 10.4 Pricing Defaults

`PricingConfig` stores per-million-token pricing for `gpt-4o-mini`, `gpt-4o`, `gpt-3.5-turbo`, `claude-3-5-sonnet`, and `claude-3-haiku`. `metrics.py` and `main.py` use those values to estimate cost.

---

# 11. System Invariants

1. Full document RAG requires either `url` or `local_pdf`; `run_sample` raises `ValueError` if both are missing.
2. The API can answer obvious small talk/help turns without a PDF because `src/api.py` runs `classify_turn` before `run_sample`.
3. Synthesis must answer only from retrieved paragraphs, according to the system prompt in `generate_answer`.
4. Synthesis citations should use paragraph IDs that match final paragraph `display_id` values.
5. Faithfulness evaluation only checks cited paragraphs whose `display_id` appears in the answer citation list.
6. The session cache must be keyed by both `session_id` and `doc_id`; switching documents must miss the cache.
7. `session_evidence_cache.store` should not store empty paragraph results.
8. Streaming events must remain JSON-serializable because `/invoke/stream` emits newline-delimited JSON.
9. Token budgets may trim or skip context; budget events are emitted only when trimming or skipping happens.
10. Generated artifacts depend on process working directory unless callers pass explicit paths.

---

# 12. Core Operations

The core operations are:

```text
Upload PDF
  -> Invoke Question
  -> Process Document
  -> Navigate Evidence
  -> Synthesize Answer
  -> Optionally Evaluate
  -> Return or Stream Result
```

The most important pipeline is:

```text
InvokeRequest
  -> classify_turn
  -> run_sample
  -> session_evidence_cache.lookup
  -> DocumentProcessor.process
  -> navigate_document
  -> route_to_chunks
  -> split_text_into_chunks
  -> generate_answer
  -> session_evidence_cache.store
  -> _maybe_evaluate
  -> summarize_metrics
```

---

# 13. Operation: Upload PDF

## Input

- Multipart PDF file sent to `POST /upload`.

## Output

- JSON object with original `filename` and absolute `pdf_path`.

## Pipeline

```text
HTTP multipart upload
  -> src/api.py upload_pdf
  -> validate filename and .pdf extension
  -> save to data/uploads/{uuid}_{filename}
  -> return absolute path
```

## Algorithm

1. `upload_pdf` reads `UploadFile.filename`.
2. It rejects an empty filename.
3. It rejects non-`.pdf` suffixes.
4. It creates `Path("data") / "uploads"`.
5. It writes the upload with a UUID prefix.
6. It returns `{"filename": filename, "pdf_path": str(saved_path.resolve())}`.

## Acceptance Criteria

- Non-PDF uploads return HTTP 400.
- Successful uploads return a path that can be passed as `InvokeRequest.pdf_path`.
- Upload path handling is documented as CWD-sensitive.

---

# 14. Operation: Invoke Question

## Input

- `POST /invoke` request matching `InvokeRequest`.

## Output

- Client-facing JSON with `question`, `answer`, `citations`, quality fields, and `metrics`.

## Pipeline

```text
InvokeRequest
  -> validate question
  -> classify_turn
  -> local reply or run_sample
  -> flatten run_sample result
```

## Algorithm

1. `invoke` rejects empty or whitespace-only questions.
2. `classify_turn` normalizes the question.
3. If intent has `reply`, `invoke` returns a zero-token local response.
4. Otherwise it calls `run_sample` with `url`, `pdf_path`, `depth`, `max_pages`, `evaluate`, and `session_id`.
5. It maps internal result fields into a compact API response.

## Acceptance Criteria

- `question="hi"` returns a local answer with empty citations and zero tokens.
- Document-like questions without a PDF source fail through the `run_sample` source requirement.
- API response shape remains stable for clients.

---

# 15. Operation: Stream Question

## Input

- `POST /invoke/stream` request matching `InvokeRequest`.

## Output

- `application/x-ndjson` stream of event dictionaries.

## Pipeline

```text
InvokeRequest
  -> classify_turn
  -> local NDJSON sequence or run_sample_events
  -> yield one JSON object per line
```

## Algorithm

1. `invoke_stream` validates the question.
2. Its nested `event_stream` runs `classify_turn`.
3. For local replies, it yields `intent`, `answer`, `metrics`, `summary`, and `done`.
4. For document questions, it iterates `run_sample_events`.
5. Each event is serialized with `json.dumps(event, default=str)` and suffixed with `\n`.

## Streaming Event Contract

| Event Type | Meaning |
| ---------- | ------- |
| `intent` | Local intent routing result. |
| `cache` | Session evidence cache hit, warm start, or miss. |
| `step` | Stage started, running, or completed. |
| `budget` | Context was trimmed or skipped. |
| `document` | Document chunks are ready. |
| `navigation_depth` | Navigation depth status. |
| `navigation_reasoning` | Router reasoning for a depth. |
| `navigation_selection` | Selected chunk IDs for a depth. |
| `answer` | Final answer and citations. |
| `evaluation` | Evaluator output or skipped status. |
| `metrics` | Token and estimated cost summary. |
| `summary` | Final quality summary. |
| `error` | Exception message from the worker thread. |
| `done` | Successful stream completion. |

## Acceptance Criteria

- Each line is valid JSON.
- Local replies end with `done`.
- Pipeline failures are represented as `error` events.
- CLI rendering in `cli/agent_stream.py` can continue to interpret event types.

---

# 16. Operation: Process Document

## Input

- `doc_id`
- Remote `url` or local PDF path.
- `max_pages`.

## Output

- List of LangChain `Document` chunks.
- Cached JSON under `data/processed`.

## Pipeline

```text
DocumentProcessor
  -> ensure PDF exists in data/raw
  -> PyPDFLoader.load
  -> page limit
  -> sentence-aware chunking
  -> data/processed/{doc_id}_chunks.json
```

## Algorithm

1. `run_sample` creates `DocumentProcessor` with `num_chunks=20` and the requested `max_pages`.
2. `DocumentProcessor.process` calls `extract_chunks`.
3. If cached chunks exist, `extract_chunks` loads them from JSON.
4. Otherwise `_ensure_pdf_available` copies a local PDF or calls `_download_pdf`.
5. `PyPDFLoader` loads all pages.
6. The page list is sliced to `max_pages`.
7. All page text is concatenated.
8. `_split_text_into_chunks` uses NLTK sentence tokenization.
9. Chunks are converted to LangChain `Document` objects and cached.
10. `run_sample` converts those documents to dictionaries with `id` and `text`.

## Acceptance Criteria

- Existing chunk JSON avoids reprocessing.
- `max_pages` limits pages before chunking.
- The pipeline receives a list of dictionaries with integer `id` values and text.

---

# 17. Operation: Navigate Evidence

## Input

- User question.
- Top-level `document_chunks`.
- `max_depth`.
- `metrics_log`.

## Output

- `{"paragraphs": final_paragraphs, "scratchpad": scratchpad}`.

## Pipeline

```text
initial chunks
  -> depth 0 route_to_chunks
  -> selected chunks
  -> split selected chunks into children
  -> depth 1 route_to_chunks
  -> final paragraphs with display_id
```

## Algorithm

1. `navigate_document` initializes `scratchpad`, `current_chunks`, `final_paragraphs`, and `chunk_paths`.
2. For each `depth` in `range(max_depth)`, it emits a `navigation_depth` start event.
3. It calls `route_to_chunks`.
4. `route_to_chunks` builds chunk previews using `ROUTER_CONTEXT_TOKENS` and `ROUTER_CHUNK_PREVIEW_TOKENS`.
5. It trims scratchpad to `ROUTER_SCRATCHPAD_TOKENS`.
6. It prompts the router model for JSON with `reasoning` and `selected_chunk_ids`.
7. It parses and normalizes selected IDs.
8. If no IDs are selected, navigation stops and returns no paragraphs.
9. Selected chunks are split into child chunks with `split_text_into_chunks`.
10. Child text is trimmed to `SYNTHESIS_PARAGRAPH_TOKENS`.
11. `chunk_paths` records citation lineage.
12. After the loop, each final paragraph gets `display_id`.

## Acceptance Criteria

- Router selection is limited by `max_selected_per_depth`.
- Child expansion is limited by `max_children_per_chunk`.
- Final paragraphs have `display_id` when their IDs exist in `chunk_paths`.
- Navigation emits enough events for streaming clients to show progress.

---

# 18. Operation: Synthesize Answer

## Input

- User question.
- Retrieved paragraphs.
- `metrics_log`.

## Output

- `{"answer": "...", "citations": ["..."]}`.

## Pipeline

```text
paragraphs
  -> build_paragraph_context
  -> synthesis prompt
  -> llm.chat
  -> parse JSON
  -> emit answer event
```

## Algorithm

1. `generate_answer` emits a synthesis start event.
2. If no paragraphs exist, it returns "I could not find relevant information to answer the question." with empty citations.
3. It builds paragraph context using `SYNTHESIS_CONTEXT_TOKENS` and `SYNTHESIS_PARAGRAPH_TOKENS`.
4. If no paragraphs fit the budget, it returns a budget-specific fallback answer.
5. It prompts the synthesis model to answer only from provided paragraphs and cite every claim.
6. It parses JSON with `parse_json_from_response`.
7. It normalizes citations to sorted unique strings.
8. It appends synthesis metrics and emits `answer` and synthesis completion events.

## Acceptance Criteria

- Answers never require external knowledge.
- Citations are returned as a list of strings.
- Empty evidence produces a clear fallback answer.
- Metrics include model, latency, prompt tokens, completion tokens, and total tokens.

---

# 19. Operation: Evaluate Answer

## Input

- `evaluate` flag.
- Question.
- Final answer and citations.
- Navigation paragraphs.
- `metrics_log`.

## Output

- Faithfulness, answer relevance, and retrieval relevance result dictionaries.

## Pipeline

```text
evaluate false
  -> skipped placeholders

evaluate true
  -> evaluate_faithfulness
  -> evaluate_answer_relevance
  -> evaluate_retrieval_relevance
```

## Algorithm

1. `_maybe_evaluate` returns skipped placeholders when `evaluate` is false.
2. `evaluate_faithfulness` checks that citations and answer text exist.
3. It matches citation IDs against paragraph `display_id` values.
4. It prompts the evaluation model only with cited paragraphs.
5. `evaluate_answer_relevance` scores the answer against the original question.
6. `evaluate_retrieval_relevance` scores retrieved paragraphs against the original question.
7. Each evaluator records metrics and emits an `evaluation` event.

## Acceptance Criteria

- Disabled evaluation emits a skipped `evaluation` event.
- Faithfulness fails when cited IDs cannot be found.
- Evaluator metrics are included in total token and cost summaries when evaluation runs.

---

# 20. Operation: Use Session Evidence Cache

## Input

- `session_id`
- `doc_id`
- Question.
- Paragraphs, answer, and citations after a successful run.

## Output

- Cache miss, exact hit, or related warm start.

## Pipeline

```text
run_sample
  -> session_evidence_cache.lookup
  -> exact hit: reuse answer and citations
  -> related hit: reuse paragraphs and rerun synthesis
  -> miss: process document and navigate
  -> store paragraphs and answer
```

## Algorithm

1. Cache lookup returns `None` when `session_id` is missing.
2. Entries are filtered by matching `session_id` and `doc_id`.
3. Exact question match returns mode `exact`.
4. Related question match uses term overlap threshold `0.45`.
5. Exact hits skip document processing, navigation, and synthesis.
6. Related hits reuse previous paragraphs but call `generate_answer` for the new question.
7. Stores are ignored when `session_id` is missing or paragraphs are empty.
8. The cache trims to the latest `max_entries`.

## Acceptance Criteria

- Exact repeated question in same session and document reuses the previous answer.
- Changing documents misses the cache.
- Related hits must still synthesize a new answer for the new question.

---

# 21. Index, Navigation, and Discovery Design

DeepDoc does not maintain a vector index or external search database. Discovery is LLM-routed over a fixed number of large chunks.

The current navigation strategy is:

```text
PDF text
  -> roughly 20 top-level chunks
  -> router selects up to 4 chunks per depth
  -> each selected chunk splits into up to 6 children
  -> repeat until max_depth
  -> final children become evidence paragraphs
```

Strengths:

1. Simple artifact model with no vector database dependency.
2. Recursive narrowing keeps prompts smaller than full-document context.
3. `display_id` lineage makes citations understandable.

Tradeoffs:

1. Router misses can eliminate relevant evidence.
2. No semantic index means the router must inspect chunk previews.
3. Reassigned child IDs make `display_id` the only stable citation identifier.
4. The fixed chunk count and depth may not fit every document type.

---

# 22. Logs, Observability, and Audit Trail

## Runtime Events

`emit_event` sends dictionaries to an optional callback. When no callback is passed, the pipeline still runs but does not stream events.

The streaming path is:

```text
run_sample event_callback
  -> run_sample_events.enqueue
  -> queue.Queue
  -> StreamingResponse event_stream
  -> NDJSON client
```

## Metrics

Each LLM call records:

| Field | Meaning |
| ----- | ------- |
| `step` | Pipeline step name. |
| `model` | Model used for the call. |
| `latency_s` | Wall-clock call latency. |
| `prompt_tokens` | Prompt token count from the API response. |
| `completion_tokens` | Completion token count from the API response. |
| `total_tokens` | Prompt plus completion tokens. |

`metrics.py` aggregates token counts and estimated cost.

## Logs

The CLI auto-start path writes Uvicorn process output to:

```text
data/logs/api_server.log
```

Open question:

- There is no structured persistent audit log for prompts, answers, retrieved paragraphs, or uploaded documents. Add one only after deciding retention and privacy requirements.

---

# 23. Agent Instructions

```markdown
# Agent Operating Rules for DeepDoc

## Mission

Maintain DeepDoc as a small, evidence-grounded PDF question-answering system with cited answers, clear streaming progress, and predictable local runtime behavior.

## Permissions

You may:
- Edit `src/api.py` when changing HTTP request/response behavior.
- Edit `src/agentic_rag/main.py` when changing pipeline orchestration.
- Edit `src/agentic_rag/agents/*` when changing prompts, routing, synthesis, or evaluation behavior.
- Edit `src/agentic_rag/retriever/*` when changing PDF ingestion or chunking.
- Edit `cli/*` when changing user-facing command behavior or API client behavior.
- Add focused tests under `tests/` for changed behavior.

You must not:
- Move core RAG logic into the CLI.
- Make citations depend on transient local chunk IDs instead of `display_id`.
- Add durable storage or external services without documenting configuration, failure modes, and tests.
- Hide parser, routing, or budget failures behind silent success responses.
- Commit `.env`, uploaded PDFs, API keys, or private document artifacts.

## Workflow Rules

1. Trace user-facing behavior from the caller to `run_sample` before editing.
2. Preserve `/invoke` and `/invoke/stream` response contracts unless intentionally changing clients too.
3. Update token budgets, budget events, and tests together when changing context construction.
4. Check cache behavior when changing `doc_id`, `session_id`, question normalization, or paragraph shape.
5. Add or update tests for intent routing, no-document behavior, cache semantics, and budget-sensitive changes.

## Writing Style

- Prefer durable explanations over chat-style answers.
- Cite real paths and symbols.
- Separate facts, interpretations, assumptions, and open questions.
```

---

# 24. MVP and Implementation Plan

The current MVP exists and has these operational capabilities:

1. Upload a PDF.
2. Ask a question through HTTP or CLI.
3. Process and cache PDF chunks.
4. Navigate evidence with recursive routing.
5. Generate a cited answer.
6. Stream progress events.
7. Optionally run evaluators.
8. Summarize token usage and estimated cost.

Recommended next implementation priorities:

| Priority | Work | Reason |
| -------- | ---- | ------ |
| 1 | Standardize artifact root paths. | Runtime currently depends on process CWD. |
| 2 | Add full mocked LLM pipeline tests. | Existing tests cover hardening helpers but not end-to-end `run_sample`. |
| 3 | Add upload and URL fetch safety controls. | Exposed API currently accepts arbitrary PDF URLs/uploads. |
| 4 | Add stream cancellation or timeout handling. | Client disconnect does not cancel the worker thread. |
| 5 | Document or implement packaging for the CLI. | `pyproject.toml` has no observed console script. |

---

# 25. Optional Data and Storage Model

Current storage is filesystem plus process memory:

```text
Filesystem
  data/raw/*.pdf
  data/processed/*_chunks.json
  data/uploads/*.pdf
  data/logs/api_server.log

Process memory
  session_evidence_cache._entries
  metrics_log
  run_sample_events queue
```

There is no database, vector store, object store, queue service, or cache server in the current implementation.

If durable state is added later, introduce explicit models for:

| Model | Required Fields |
| ----- | --------------- |
| Document | `doc_id`, source type, source URI/path, upload filename, created time, artifact paths. |
| Chunk | `doc_id`, chunk ID, text, metadata, chunk version. |
| Run | question, `session_id`, `doc_id`, parameters, status, metrics summary. |
| Evidence | run ID, `display_id`, text, parent path. |
| Answer | run ID, answer text, citations, evaluator results. |

---

# 26. Example Scripts, Commands, and Requests

## Run API Manually

```text
cd src
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

## Run Direct Sample

```text
python run_agentic_rag.py
```

## Run `agentic_rag.main` Directly

```text
python src/agentic_rag/main.py --question "What are the filing requirements?" --url "https://example.com/document.pdf" --max-pages 500 --depth 2
```

## Minimal `/invoke` Payload

```json
{
  "question": "What is the deadline?",
  "pdf_path": "data/uploads/example.pdf",
  "max_pages": 500,
  "depth": 2,
  "evaluate": false,
  "session_id": "session-1"
}
```

## Minimal Stream Payload

```json
{
  "question": "What does the policy say about appeals?",
  "url": "https://example.com/policy.pdf",
  "depth": 2,
  "evaluate": true
}
```

---

# 27. Quality Gates

| Gate | Question | Pass Criteria |
| ---- | -------- | ------------- |
| Entrypoints mapped | Are API, CLI, and direct pipeline entrypoints identified? | Yes, cite `src/api.py`, `cli/main.py`, and `src/agentic_rag/main.py`. |
| Source requirement preserved | Does document RAG require a PDF source? | `run_sample` still raises when `url` and `local_pdf` are missing. |
| Local intent bypass preserved | Can small talk/help bypass RAG? | `classify_turn` local replies still return zero-token API responses. |
| Citation lineage preserved | Are final citations based on `display_id`? | Synthesis cites paragraph IDs and faithfulness can match them. |
| Streaming contract stable | Can CLI render stream events? | Existing event `type` values remain valid or CLI is updated. |
| Budget behavior visible | Are trims/skips observable? | `budget` events fire when context is trimmed or skipped. |
| Cache scoped correctly | Does document switching miss cache? | Tests cover same-session different-doc miss. |
| Metrics accurate enough | Are token/cost summaries returned? | LLM metric rows feed `summarize_metrics`. |
| Artifact paths understood | Are raw, processed, upload, and log paths documented? | Yes, and CWD sensitivity is called out. |
| Tests updated | Do changed behaviors have focused tests? | Update or add tests under `tests/`. |

---

# 28. Human vs Agent Responsibilities

| Responsibility | Human | Coding Agent |
| -------------- | ----- | ------------ |
| Product intent | Decide supported PDF sources, deployment target, and data retention. | Mark unknowns as assumptions or open questions. |
| API contract | Approve breaking response or streaming changes. | Preserve contracts or update all callers and tests. |
| Prompt behavior | Define acceptable answer style and citation strictness. | Edit prompts carefully and add mocked tests where possible. |
| Security posture | Decide URL allowlists, file limits, auth, and retention rules. | Identify risks and implement agreed safeguards. |
| Runtime operations | Choose server process model and artifact directories. | Keep paths configurable and document defaults. |
| Tests | Prioritize confidence requirements. | Add focused tests for changed code paths. |

---

# 29. Common Failure Modes

## Failure Mode 1: Missing Document Source

Symptom:

```text
ValueError: Provide a PDF URL, a local PDF path, or upload a PDF before asking questions.
```

Fix:

```text
Pass `url` or `pdf_path` for document questions, or allow `classify_turn` to handle only obvious local replies.
```

## Failure Mode 2: Missing or Invalid LLM API Key

Symptom:

```text
The first llm.chat call fails at runtime.
```

Fix:

```text
Set `OPENAI_API_KEY` in the project-root `.env` or environment before importing/running the pipeline.
```

## Failure Mode 3: Router Returns Invalid JSON

Symptom:

```text
No chunks selected; synthesis says it could not find relevant information.
```

Fix:

```text
Inspect router prompt/output parsing in `route_to_chunks` and `parse_json_from_response`; add retries or stricter schema handling if needed.
```

## Failure Mode 4: Citation IDs Do Not Match Paragraphs

Symptom:

```text
Faithfulness result says cited IDs were not found.
```

Fix:

```text
Ensure synthesis cites `display_id` values, not transient child `id` values.
```

## Failure Mode 5: Context Budget Drops Evidence

Symptom:

```text
Relevant chunks or paragraphs are skipped when budgets are exceeded.
```

Fix:

```text
Review `budget` events and adjust budget constants or chunking strategy in `token_budget.py`.
```

## Failure Mode 6: API Server Starts in Unexpected Directory

Symptom:

```text
Uploads, raw PDFs, or processed chunks appear under a different `data` directory than expected.
```

Fix:

```text
Standardize CWD or pass explicit data paths; remember CLI starts Uvicorn with `cwd=src`.
```

## Failure Mode 7: Streaming Client Disconnect Does Not Stop Work

Symptom:

```text
The server continues LLM/PDF work after the client stops reading.
```

Fix:

```text
Add cancellation support or request timeouts around `run_sample_events` worker execution.
```

## Failure Mode 8: Session Cache Reuses Stale Evidence

Symptom:

```text
A related question receives an answer synthesized from previous paragraphs that do not fit the new intent.
```

Fix:

```text
Tune the term-overlap threshold, include stronger intent checks, or disable warm starts for risky question types.
```

## Failure Mode 9: Remote PDF Fetch Abuse

Symptom:

```text
An exposed API can be asked to fetch arbitrary URLs.
```

Fix:

```text
Add URL validation, size/time limits, host allowlists or denylists, and request authentication before public exposure.
```

---

# 30. Development Roadmap

## Near Term

1. Add mocked end-to-end tests for `run_sample` that avoid real LLM calls.
2. Make artifact directories explicit and project-root based.
3. Add request size, PDF size, and URL fetch limits.
4. Clarify CLI installation or add `[project.scripts]`.
5. Add tests for `/invoke/stream` local and document paths.

## Medium Term

1. Add structured run records for debugging and audit.
2. Add retry or schema validation around JSON LLM outputs.
3. Add configurable model names through environment variables or settings.
4. Improve tokenizer accuracy for OpenAI-compatible models.
5. Add cancellation or timeout propagation in streaming mode.

## Later

1. Add a vector index only if recursive LLM routing becomes too slow or brittle.
2. Move session cache to durable storage only if cross-process or multi-server sessions are required.
3. Add authentication and authorization before exposing the API beyond local use.

---

# 31. Implementation Stack Options

Current stack:

| Layer | Current Choice |
| ----- | -------------- |
| HTTP API | FastAPI |
| Server | Uvicorn |
| LLM client | OpenAI Python SDK with configurable base URL |
| PDF loading | LangChain `PyPDFLoader` |
| Text chunking | NLTK sentence tokenization |
| Metrics frame | pandas |
| CLI HTTP | requests |
| Env loading | python-dotenv |
| Test style | unittest |

Potential alternatives should be introduced only when they solve a concrete limit:

| Need | Option | Tradeoff |
| ---- | ------ | -------- |
| Better retrieval recall | Vector index | Adds persistence and embedding operations. |
| Better LLM output reliability | JSON schema or tool calling | Ties prompts more closely to provider capabilities. |
| Cross-process cache | Redis or database table | Requires deployment config and expiration policy. |
| Production PDF storage | Object storage | Requires auth, lifecycle rules, and path migration. |

---

# 32. Git and Review Workflow

Recommended review checklist for DeepDoc changes:

1. Identify whether the change touches API contract, pipeline behavior, prompt behavior, storage artifacts, or CLI rendering.
2. Add tests for behavior changes under `tests/`.
3. Avoid committing generated PDFs, `.env`, or private chunk artifacts.
4. Review streaming event compatibility when changing event names or payloads.
5. Review citation compatibility when changing navigation or synthesis.
6. Document new environment variables in `.env.example` and this architecture document.

---

# 33. Scaling Guidance

The current runtime is suitable for local development and small single-server usage.

Scaling limits:

1. PDF processing is synchronous and local filesystem based.
2. Streaming uses a thread per pipeline invocation.
3. Session cache is in-process only.
4. No cancellation is propagated to LLM calls or PDF processing.
5. Recursive routing uses multiple serial LLM calls.
6. Large PDFs can create long processing times and large artifacts.

Before scaling, decide:

| Question | Why It Matters |
| -------- | -------------- |
| Should uploads be retained? | Determines storage, cleanup, and privacy model. |
| Should sessions survive restarts? | Determines whether cache stays in memory or moves to durable storage. |
| Should remote URLs be allowed? | Determines SSRF and abuse controls. |
| Should work be asynchronous? | Determines whether to add a job queue or background worker. |
| Should multiple API instances run? | Determines shared storage/cache requirements. |

---

# 34. Security and Privacy

Current security posture is local-development oriented.

Observed risks:

1. `src/api.py` uses `allow_origins=["*"]`.
2. `/upload` writes files to disk with original filename suffix preserved.
3. `DocumentProcessor._download_pdf` fetches arbitrary URLs with `requests.get`.
4. There is no observed authentication on `src/api.py` endpoints.
5. CLI can add `X-API-Key` from `LIGHTRAG_API_KEY`, but `src/api.py` does not enforce it in the reviewed code.
6. Uploaded PDFs, raw PDFs, and processed chunks may contain private document text.
7. LLM prompts send document text to the configured OpenAI-compatible API.

Recommended safeguards before public deployment:

1. Add authentication and authorization.
2. Restrict CORS origins.
3. Validate URL schemes, hosts, content types, and content lengths.
4. Add upload size limits and cleanup policies.
5. Store artifacts outside `src` and outside version control.
6. Document that document content is sent to the configured LLM provider.
7. Add request timeouts to remote PDF fetching.

---

# 35. Definition of Done

A DeepDoc change is done when:

1. The edited code path is mapped to its caller and downstream consumers.
2. API response and streaming event contracts are preserved or intentionally updated.
3. Citation IDs still line up with `display_id` values.
4. Relevant tests are added or updated.
5. New configuration is documented in `.env.example`.
6. Generated artifacts and secrets are not committed.
7. Failure modes are handled explicitly rather than hidden.
8. Documentation is updated when behavior changes architecture, operations, or setup.

---

# 36. Minimal First Task for a Coding Agent

If a new coding agent needs to make its first safe improvement, start here:

```text
Add focused tests around `/invoke/stream` local intent bypass and document-source error behavior.
```

Why this is a good first task:

1. It touches the public API contract without requiring real LLM calls.
2. It extends existing `tests/test_lightweight_hardening.py` patterns.
3. It improves confidence in the streaming boundary.
4. It avoids risky prompt, PDF, or cache changes.

Acceptance criteria:

1. Local small talk stream emits `intent`, `answer`, `metrics`, `summary`, and `done`.
2. Empty questions return HTTP 400.
3. Document questions without source report the expected error path.
4. Existing tests still pass.

---

# 37. Best Practical Starting Point

For maintainers learning the system:

1. Read `src/api.py` to understand the HTTP boundary.
2. Read `src/agentic_rag/main.py` to understand orchestration.
3. Read `src/agentic_rag/agents/navigator.py` and `router.py` to understand evidence narrowing.
4. Read `src/agentic_rag/agents/synthesizer.py` to understand answer and citation requirements.
5. Read `tests/test_lightweight_hardening.py` to understand the current tested invariants.

For runtime debugging:

1. Check the request payload.
2. Confirm `OPENAI_API_KEY` and `LLM_BASE_URL`.
3. Confirm the API base URL resolved by `cli/agent_stream.py`.
4. Inspect `data/logs/api_server.log` if the CLI started the server.
5. Watch stream events for cache, budget, navigation, answer, metrics, and error events.

---

# 38. Assumptions and Open Questions

## Assumptions

1. DeepDoc is currently intended as a local or lightweight API service, not a hardened public SaaS service.
2. The `src` folder is the authoritative runtime scope for the agent.
3. The CLI is a supported client even though it lives outside `src`.
4. The Kolla reference document style is preferred for long-lived architecture documentation.

## Open Questions

1. Should runtime artifacts always live under project-root `data`, even when Uvicorn runs with `cwd=src`?
2. Should `retriever/loader.py` remain as a public helper even though it is not on the current hot path?
3. Should model names be configurable without code changes?
4. Should `LIGHTRAG_API_KEY` be enforced by `src/api.py`, or is it only for compatibility with other servers?
5. What are the intended retention rules for uploaded PDFs and processed chunks?

---

# 39. Final Architecture Summary

DeepDoc is a lightweight, local-first agentic RAG system with five main layers:

```text
Client/API Layer
  -> Orchestration Layer
  -> Retrieval and Chunking Layer
  -> Navigation and Agent Layer
  -> Metrics, Events, and Artifact Layer
```

It has six core actions:

```text
Upload
  -> Invoke
  -> Process
  -> Navigate
  -> Synthesize
  -> Evaluate
```

It becomes useful because:

1. It turns PDFs into reusable chunk artifacts.
2. It narrows evidence recursively instead of sending the whole document to synthesis.
3. It produces cited answers with paragraph lineage through `display_id`.
4. It can stream progress events for interactive clients.
5. It tracks token usage and estimated cost for each LLM-backed run.

The most important files to understand are:

```text
src/api.py
src/agentic_rag/main.py
src/agentic_rag/retriever/document_processor.py
src/agentic_rag/agents/navigator.py
src/agentic_rag/agents/router.py
src/agentic_rag/agents/synthesizer.py
src/agentic_rag/agents/evaluator.py
src/agentic_rag/session_evidence_cache.py
src/agentic_rag/token_budget.py
cli/agent_stream.py
tests/test_lightweight_hardening.py
```
