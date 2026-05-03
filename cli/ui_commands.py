"""
Clean UI Commands - Essential User Interface Logic Only
Minimal, bloat-free command implementations
"""

import os
import sys

# Add project root to path for imports (no heavy deps)
project_root = __import__("pathlib").Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))
src_root = project_root / "src"
if str(src_root) not in sys.path:
    sys.path.insert(0, str(src_root))

from cli.agent_stream import get_api_headers, render_stream, resolve_api_base_url, upload_pdf_file
from agentic_rag.query_intent import classify_turn

try:
    from ascii_colors import ASCIIColors  # type: ignore[import-not-found]
except ImportError:
    # Fallback for systems without ascii_colors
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


# Color printing helpers
def _print_success(message: str):
    ASCIIColors.green(f"✓ {message}")

def _print_error(message: str):
    ASCIIColors.red(f"✗ {message}")

def _print_warning(message: str):
    ASCIIColors.yellow(f"! {message}")

def _print_info(message: str):
    ASCIIColors.white(f"    ├─ {message}")


def cmd_query(args):
    """Ask a single question"""
    question = getattr(args, 'question', '')
    if not question:
        _print_error("No question provided")
        return

    intent = classify_turn(question)
    if intent.reply:
        ASCIIColors.cyan("» Answer:")
        print(intent.reply)
        ASCIIColors.white("Tokens: ", end="")
        ASCIIColors.yellow("0 in / 0 out | Est. cost: $0.000000")
        return

    url = getattr(args, 'url', None)
    pdf_path = getattr(args, 'pdf', None)
    max_pages = getattr(args, 'max_pages', 500) if hasattr(args, 'max_pages') else getattr(args, 'max_pages', 500)
    depth = getattr(args, 'depth', 2) if hasattr(args, 'depth') else getattr(args, 'depth', 2)

    base_url = _resolve_api_base_url()
    payload = {
        "question": question,
        "url": url,
        "pdf_path": pdf_path,
        "max_pages": max_pages,
        "depth": depth,
        "evaluate": bool(getattr(args, "evaluate", False)),
    }

    if getattr(args, "stream", False):
        ASCIIColors.magenta("» Streaming Agentic RAG flow …")
        try:
            render_stream(base_url, payload)
        except Exception as e:
            _print_error(f"Stream failed: {e}")
        return

    ASCIIColors.magenta("» Calling Agentic RAG API …")

    try:
        import requests  # type: ignore[import-not-found]
        resp = requests.post(f"{base_url}/invoke", json=payload, headers=get_api_headers(), timeout=120)
        if resp.status_code == 200:
            data = resp.json()
            _print_success("Query completed")
            ASCIIColors.cyan("» Answer:")
            ASCIIColors.white("-" * 50)
            print(data.get("answer", "No answer"))
            ASCIIColors.white("-" * 50)
            citations = data.get("citations", [])
            if citations:
                ASCIIColors.white("Citations: ", end=""); ASCIIColors.yellow(", ".join(map(str, citations)))
            ASCIIColors.white("Faithfulness: ", end=""); ASCIIColors.yellow(f"{data.get('faithfulness', '-')}")
            ASCIIColors.white("Answer Relevance: ", end=""); ASCIIColors.yellow(f"{data.get('answer_relevance', 0):.2f}")
            ASCIIColors.white("Retrieval Relevance: ", end=""); ASCIIColors.yellow(f"{data.get('retrieval_relevance', 0):.2f}")
            metrics = data.get("metrics", {})
            if metrics:
                ASCIIColors.white("Tokens: ", end="")
                ASCIIColors.yellow(
                    f"{int(metrics.get('prompt_tokens', 0)):,} in / "
                    f"{int(metrics.get('completion_tokens', 0)):,} out | "
                    f"Est. cost: ${float(metrics.get('estimated_cost_usd', 0.0)):.6f}"
                )
        else:
            _print_error(f"API error: HTTP {resp.status_code}")
            try:
                err = resp.json().get("detail")
                if err:
                    ASCIIColors.red(f"    └─ {err}")
            except Exception:
                pass
    except Exception as e:
        _print_error(f"Request failed: {e}")


def _resolve_api_base_url() -> str:
    return resolve_api_base_url()


def cmd_upload(args):
    """Upload a PDF to the Agentic RAG API"""
    pdf_path = getattr(args, "pdf_path", None)
    if not pdf_path:
        _print_error("No PDF path provided")
        return

    try:
        result = upload_pdf_file(pdf_path, base_url=_resolve_api_base_url())
        _print_success(f"Uploaded {result.get('filename', pdf_path)}")
        _print_info(f"Server PDF path: {result.get('pdf_path')}")
    except Exception as e:
        _print_error(str(e))


def _restart_lightrag_server(working_dir: str):
    _print_info("Server restart is manual; no action taken.")


def cmd_chat(args):
    """Start interactive chat mode"""
    try:
        from cli.chat_handler import ChatHandler
        chat_handler = ChatHandler(mcp_tools=None)  # No MCP tools needed
        chat_handler.run_chat(args)
    except Exception as e:
        _print_error(f"Chat failed: {e}")


async def cmd_server_status(args):
    """Show server status"""
    ASCIIColors.magenta("» Deepdoc API Server Status:")
    try:
        import requests  # type: ignore[import-not-found]
        base_url = _resolve_api_base_url()
        resp = requests.get(f"{base_url}/health", timeout=5)
        if resp.status_code == 200:
            _print_success("Server is running and healthy")
        else:
            _print_error(f"Server responded with status {resp.status_code}")
    except Exception as e:
        _print_error(f"Server health check failed: {e}")


def cmd_help(args):
    """Show help information"""
    ASCIIColors.cyan("\n* Deepdoc CLI - Help")
    ASCIIColors.white("=" * 40)
    
    ASCIIColors.magenta("\n» Available Commands:")
    ASCIIColors.white("    ├─ query <text>      Ask a single question")
    ASCIIColors.white("    ├─ upload <pdf>      Upload a PDF for server-side querying")
    ASCIIColors.white("    ├─ server            Show server status")
    ASCIIColors.white("    ├─ chat              Interactive chat mode")
    ASCIIColors.white("    └─ help              Show this help")

    ASCIIColors.magenta("\n» Examples:")
    ASCIIColors.white("    ├─ ", end="")
    ASCIIColors.yellow("deepdoc upload document.pdf")
    ASCIIColors.white("    ├─ ", end="")
    ASCIIColors.yellow("deepdoc query 'What is this document about?' --pdf data/uploads/document.pdf")
    ASCIIColors.white("    ├─ ", end="")
    ASCIIColors.yellow("deepdoc chat")
    print()
