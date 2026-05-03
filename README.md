# DeepDoc

Agentic **RAG** (retrieval-augmented generation) for **PDF** documents. The system recursively splits the document, uses an LLM **router** to pick relevant chunks at each depth, then a **synthesizer** answers with citations. It does **not** rely on a vector database for retrieval.

## Requirements

- Python **3.10+**
- An OpenAI-compatible API key (OpenAI by default, or a compatible gateway via `LLM_BASE_URL`)

Dependency lockfile: `uv.lock`. You can use [uv](https://docs.astral.sh/uv/) or any PEP 621–compatible installer.

## Setup

```bash
uv sync
```

Or, with pip:

```bash
pip install -e .
```

Create a `.env` file in the **project root** (see [.gitignore](.gitignore); never commit secrets):

| Variable | Required | Description |
| -------- | -------- | ----------- |
| `OPENAI_API_KEY` | Yes | API key for the LLM client |
| `LLM_BASE_URL` | No | Defaults to `https://api.openai.com/v1` |
| `API_HOST`, `API_PORT` | No | Override the URL the CLI uses (default `localhost:8000`) |
| `DEEPDOC_API_FALLBACK_PORT` | No | Fallback port if the configured API lacks `/invoke/stream` (default `8001`) |
| `LIGHTRAG_API_KEY` | No | If set, sent as `X-API-Key` on CLI HTTP calls |

Default chat models are configured in `src/agentic_rag/config.py` (`gpt-4o-mini` for router, synthesis, and evaluation).

## Run the HTTP API

The app module lives under `src/` with `PYTHONPATH` pointing at that directory.

```bash
cd src
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

Endpoints:

- `GET /health` — liveness
- `POST /invoke` — full RAG run, JSON body (question, optional `url` / `pdf_path`, `max_pages`, `depth`, `evaluate`, `session_id`)
- `POST /invoke/stream` — same inputs, newline-delimited JSON events
- `POST /upload` — multipart PDF upload; response includes `pdf_path` to pass into `/invoke`

## CLI

From the **repository root**:

```bash
python -m cli.main --help
python -m cli.main chat
python -m cli.main query "Your question?" --pdf path/to/file.pdf
python -m cli.main upload path/to/file.pdf
```

The CLI can start a local API process (same `uvicorn` invocation as above) if nothing is listening on the configured host/port.

## Project layout

| Path | Role |
| ---- | ---- |
| `src/agentic_rag/` | Pipeline: document processing, navigation, routing, synthesis, caching |
| `src/api.py` | FastAPI application |
| `cli/` | Command-line client and streaming helpers |
| `docs/architecture/` | System architecture notes |
| `deepdoc-agent-workflow.md` | End-to-end flow for developers |

## Documentation

- Architecture: `docs/architecture/deepdoc-system-architecture.md`
- Pipeline walkthrough: [deepdoc-agent-workflow.md](deepdoc-agent-workflow.md)

## License

[MIT](LICENSE)
