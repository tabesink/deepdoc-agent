import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, Optional
from urllib.parse import urlparse

from dotenv import load_dotenv  # type: ignore[import-not-found]


try:
    from ascii_colors import ASCIIColors  # type: ignore[import-not-found]
except ImportError:
    class ASCIIColors:
        @staticmethod
        def cyan(text, end="\n"): print(text, end=end)
        @staticmethod
        def magenta(text, end="\n"): print(text, end=end)
        @staticmethod
        def white(text, end="\n"): print(text, end=end)
        @staticmethod
        def yellow(text, end="\n"): print(text, end=end)
        @staticmethod
        def green(text, end="\n"): print(text, end=end)
        @staticmethod
        def red(text, end="\n"): print(text, end=end)


def load_project_env() -> None:
    project_root = Path(__file__).resolve().parent.parent
    load_dotenv(project_root / ".env", override=False)


def resolve_api_base_url(mcp_tools: Any = None) -> str:
    load_project_env()
    host = os.getenv("API_HOST") or os.getenv("HOST")
    port = os.getenv("API_PORT") or os.getenv("PORT")
    if host and port:
        return f"http://{host}:{port}"

    api_base_url = getattr(mcp_tools, "_api_base_url", None)
    if api_base_url:
        return api_base_url

    return "http://localhost:8000"


def ensure_api_server_running() -> str:
    load_project_env()
    base_url = resolve_api_base_url()
    status = _get_api_status(base_url)
    if status == "ready":
        _print_server_note(f"API server ready at {base_url}")
        return base_url

    parsed = urlparse(base_url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 8000
    if not _is_local_host(host):
        _print_server_note(f"Using configured API server at {base_url}")
        return base_url

    if status == "missing_stream_route":
        fallback_port = int(os.getenv("DEEPDOC_API_FALLBACK_PORT", "8001"))
        fallback_url = f"http://localhost:{fallback_port}"
        fallback_status = _get_api_status(fallback_url)
        if fallback_status == "ready":
            os.environ["API_HOST"] = "localhost"
            os.environ["API_PORT"] = str(fallback_port)
            _print_server_note(f"Using Deepdoc API at {fallback_url}")
            return fallback_url

        port = fallback_port if fallback_status == "unreachable" else _find_free_port()
        os.environ["API_HOST"] = "localhost"
        os.environ["API_PORT"] = str(port)
        base_url = f"http://localhost:{port}"
        _print_server_note(
            f"Configured API is missing streaming routes; starting current API at {base_url}"
        )
    else:
        _print_server_note(f"Starting API server at {base_url}")

    _start_api_server(host="127.0.0.1", port=port)
    if _wait_for_api(base_url):
        _print_server_note(f"API server running at {base_url}")
    else:
        ASCIIColors.yellow(f"    - API server start was requested, but {base_url} is not ready yet")
    return base_url


def get_api_headers(include_content_type: bool = True) -> Dict[str, str]:
    load_project_env()
    headers: Dict[str, str] = {}
    if include_content_type:
        headers["Content-Type"] = "application/json"

    api_key = os.getenv("LIGHTRAG_API_KEY")
    if api_key:
        headers["X-API-Key"] = api_key
    return headers


def _get_api_status(base_url: str) -> str:
    try:
        import requests  # type: ignore[import-not-found]

        health = requests.get(f"{base_url}/health", timeout=1)
        if health.status_code != 200:
            return "missing_stream_route"

        openapi = requests.get(f"{base_url}/openapi.json", timeout=1)
        if openapi.status_code == 200 and "/invoke/stream" in openapi.json().get("paths", {}):
            return "ready"
        return "missing_stream_route"
    except Exception:
        return "unreachable"


def _start_api_server(host: str, port: int) -> None:
    project_root = Path(__file__).resolve().parent.parent
    src_dir = project_root / "src"
    log_dir = project_root / "data" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "api_server.log"

    env = os.environ.copy()
    env["PYTHONPATH"] = str(src_dir)
    with log_file.open("a", encoding="utf-8") as log:
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api:app",
                "--host",
                host,
                "--port",
                str(port),
            ],
            cwd=src_dir,
            env=env,
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )


def _wait_for_api(base_url: str, timeout_s: float = 8.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if _get_api_status(base_url) == "ready":
            return True
        time.sleep(0.25)
    return False


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _is_local_host(host: str) -> bool:
    return host.lower() in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def _print_server_note(message: str) -> None:
    ASCIIColors.yellow(f"    - {message}")


def upload_pdf_file(file_path: str, base_url: Optional[str] = None) -> Dict[str, str]:
    path = Path(file_path).expanduser()
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files can be uploaded")

    import requests  # type: ignore[import-not-found]

    target_url = f"{base_url or resolve_api_base_url()}/upload"
    headers = get_api_headers(include_content_type=False)
    with path.open("rb") as pdf_file:
        files = {"file": (path.name, pdf_file, "application/pdf")}
        response = requests.post(target_url, files=files, headers=headers, timeout=120)

    if response.status_code != 200:
        detail = _response_detail(response)
        raise RuntimeError(f"Upload failed: HTTP {response.status_code}{detail}")

    return response.json()


def iter_stream_events(base_url: str, payload: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    import requests  # type: ignore[import-not-found]

    response = requests.post(
        f"{base_url}/invoke/stream",
        json=payload,
        headers=get_api_headers(),
        stream=True,
        timeout=300,
    )
    if response.status_code != 200:
        if response.status_code == 404:
            raise RuntimeError(
                "streaming endpoint not found. Restart the Agentic RAG API server "
                "so it loads /invoke/stream, and confirm API_HOST/API_PORT point to that server."
            )
        detail = _response_detail(response)
        raise RuntimeError(f"API error: HTTP {response.status_code}{detail}")

    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            ASCIIColors.yellow(f"    - Skipping non-JSON stream line: {line[:120]}")


def render_stream_event(event: Dict[str, Any]) -> None:
    event_type = event.get("type")

    if event_type == "step":
        step = str(event.get("step", "agent")).replace("_", " ").title()
        status = event.get("status", "running")
        message = event.get("message", "")
        ASCIIColors.magenta(f"\n» {step} [{status}]")
        if message:
            ASCIIColors.white(f"    └─ {message}")
        return

    if event_type == "intent":
        ASCIIColors.yellow(f"    └─ Routed to {event.get('routed_to', 'local reply')} ({event.get('intent', '-')})")
        return

    if event_type == "cache":
        status = event.get("status", "miss")
        if status == "miss":
            ASCIIColors.white("    ├─ Evidence cache: miss")
        elif status == "stale":
            reason = event.get("reason") or "metadata changed"
            ASCIIColors.yellow(f"    ├─ Evidence cache: stale ({reason}); running full navigation")
        elif status == "fallback":
            ASCIIColors.yellow(
                f"    ├─ Evidence cache: weak related match "
                f"(score {float(event.get('score', 0.0)):.2f}); running full navigation"
            )
        else:
            ASCIIColors.green(
                f"    ├─ Evidence cache: {status} ({event.get('paragraphs', 0)} paragraphs, score {float(event.get('score', 0.0)):.2f})"
            )
        return

    if event_type == "budget":
        ASCIIColors.yellow(
            "    ├─ Context budget: "
            f"{event.get('stage', '-')}, kept {event.get('included', 0)}, "
            f"trimmed {event.get('trimmed', 0)}, skipped {event.get('skipped', 0)}"
        )
        return

    if event_type == "document":
        ASCIIColors.green(f"✓ Document ready: {event.get('chunks', 0)} chunks")
        return

    if event_type == "navigation_depth":
        depth = event.get("depth")
        status = event.get("status")
        if status == "started":
            ASCIIColors.white(f"    ├─ Depth {depth}: evaluating {event.get('chunks_evaluated', 0)} chunks")
        elif status == "selected":
            ASCIIColors.yellow(f"    ├─ Depth {depth}: selected chunks {event.get('selected_ids', [])}")
        elif status == "expanded":
            ASCIIColors.white(f"    ├─ Depth {depth}: expanded to {event.get('next_chunks', 0)} child chunks")
        elif status == "stopped":
            ASCIIColors.yellow(f"    ├─ Depth {depth}: {event.get('message', 'stopped')}")
        return

    if event_type == "navigation_reasoning":
        ASCIIColors.cyan(f"\n» Agent reasoning at depth {event.get('depth')}:")
        ASCIIColors.white(_indent(str(event.get("reasoning", "")).strip()))
        return

    if event_type == "navigation_selection":
        ASCIIColors.yellow(f"    └─ Selected chunk IDs: {event.get('selected_ids', [])}")
        return

    if event_type == "answer":
        ASCIIColors.cyan("\n» Final Answer:")
        ASCIIColors.white("-" * 50)
        print(event.get("answer", "No answer"))
        ASCIIColors.white("-" * 50)
        citations = event.get("citations", [])
        if citations:
            ASCIIColors.white("Citations: ", end="")
            ASCIIColors.yellow(", ".join(map(str, citations)))
        return

    if event_type == "evaluation":
        if event.get("skipped"):
            ASCIIColors.white("Evaluation: ", end="")
            ASCIIColors.yellow("SKIPPED")
            return
        step = str(event.get("step", "evaluation")).replace("_", " ").title()
        if "score" in event:
            ASCIIColors.white(f"{step}: ", end="")
            ASCIIColors.yellow(f"{float(event.get('score', 0.0)):.2f}")
            if event.get("justification"):
                ASCIIColors.white(f"    └─ {event['justification']}")
        elif "is_faithful" in event:
            ASCIIColors.white("Faithfulness: ", end="")
            ASCIIColors.yellow("PASSED" if event.get("is_faithful") else "FAILED")
            if event.get("explanation"):
                ASCIIColors.white(f"    └─ {event['explanation']}")
        return

    if event_type == "metrics":
        ASCIIColors.cyan("\n» Cost Estimate:")
        ASCIIColors.white(
            "    └─ Tokens: "
            f"{int(event.get('prompt_tokens', 0)):,} in / "
            f"{int(event.get('completion_tokens', 0)):,} out "
            f"({int(event.get('total_tokens', 0)):,} total) | "
            f"Est. cost: ${float(event.get('estimated_cost_usd', 0.0)):.6f}"
        )
        return

    if event_type == "summary":
        ASCIIColors.cyan("\n» Summary:")
        ASCIIColors.white(f"    ├─ Faithfulness: {event.get('faithfulness_check', '-')}")
        ASCIIColors.white(f"    ├─ Answer relevance: {float(event.get('answer_relevance_score', 0.0)):.2f}")
        ASCIIColors.white(f"    └─ Retrieval relevance: {float(event.get('retrieval_relevance_score', 0.0)):.2f}")
        return

    if event_type == "error":
        ASCIIColors.red(f"✗ Agent error: {event.get('message', 'unknown error')}")
        return

    if event_type == "done":
        ASCIIColors.green("\n✓ Agent flow completed")


def render_stream(base_url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    latest_metrics: Dict[str, Any] = {}
    for event in iter_stream_events(base_url, payload):
        render_stream_event(event)
        if event.get("type") == "metrics":
            latest_metrics = event
    return latest_metrics


def _response_detail(response: Any) -> str:
    try:
        detail = response.json().get("detail")
    except Exception:
        detail = None
    return f" - {detail}" if detail else ""


def _indent(text: str) -> str:
    if not text:
        return "    └─ <no reasoning returned>"
    return "\n".join(f"    │ {line}" if line else "    │" for line in text.splitlines())
