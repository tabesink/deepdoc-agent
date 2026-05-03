"""
Minimal Chat Handler for Deepdoc CLI (API-backed)
Clean, simple interactive chat interface
"""

import os
import sys
import uuid
from pathlib import Path
from typing import Dict

# Add project root to path for imports (lightweight)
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


class ChatHandler:
    """Minimal interactive chat handler"""
    
    def __init__(self, mcp_tools=None):
        self.mcp_tools = mcp_tools
        self.active_pdf_path = None
        self.active_pdf_name = None
        self.session_id = uuid.uuid4().hex
        self.session_cost_usd = 0.0
    
    def run_chat(self, args) -> None:
        """Run interactive chat session"""
        no_banner = getattr(args, "no_banner", False)
        self.active_pdf_path = getattr(args, "pdf", None)
        self.active_pdf_name = os.path.basename(self.active_pdf_path) if self.active_pdf_path else None
        
        # Clear screen and show banner
        self._clear_screen()
        if not no_banner:
            self._print_banner()
            self._print_quick_help()
        
        try:
            while True:
                try:
                    user_input = input("\n> You: ").strip()
                except EOFError:
                    print()
                    break
                
                if not user_input:
                    continue
                
                if user_input.lower() in {":q", ":quit", ":exit", "quit", "exit"}:
                    break
                
                # Handle commands
                if user_input.startswith("/"):
                    if self._handle_chat_command(user_input, args):
                        continue
                    else:
                        break
                
                # Process query
                self._process_query(user_input, args)
                
        except KeyboardInterrupt:
            print()
        finally:
            ASCIIColors.cyan("Goodbye!")
    
    def _handle_chat_command(self, command: str, args) -> bool:
        """Handle chat commands. Returns True to continue, False to exit"""
        raw_cmd = command[1:].strip()
        cmd = raw_cmd.lower()
        cmd_name = cmd.split(maxsplit=1)[0] if cmd else ""
        
        if cmd_name == "help" or cmd == "?":
            self._show_help()
            return True
        
        if cmd == "clear":
            self._clear_screen()
            if not getattr(args, "no_banner", False):
                self._print_banner()
                self._print_quick_help()
            return True
        
        if cmd == "test":
            if not self.mcp_tools:
                ASCIIColors.yellow("» MCP tools are not configured for this CLI session.")
                return True
            result = self.mcp_tools.dummy_test_tool("Test from chat")
            if result.get("success"):
                ASCIIColors.green(f"✓ Test passed: {result.get('message')}")
            else:
                ASCIIColors.red(f"✗ Test failed: {result.get('error')}")
            return True

        # === Document Queries ===
        # Remove storage/document management commands for API-only CLI
        if cmd == "server":
            # Show server status splash from lightrag_server
            self._show_server_status_splash()
            return True

        if cmd_name == "upload":
            pdf_path = raw_cmd[len("upload"):].strip().strip('"').strip("'")
            self._handle_upload_command(pdf_path, args)
            return True
        
        if cmd in ["exit", "quit"]:
            return False
        
        print("Unknown command. Type /help for available commands.")
        return True

    def _handle_upload_command(self, pdf_path: str, args) -> None:
        """Upload a PDF and make it the active chat document."""
        if not pdf_path:
            ASCIIColors.red("✗ Usage: /upload <path-to-pdf>")
            return

        try:
            ASCIIColors.magenta(f"» Uploading PDF: {pdf_path}")
            result = upload_pdf_file(pdf_path, base_url=self._get_api_base_url())
            self.active_pdf_path = result["pdf_path"]
            self.active_pdf_name = result.get("filename") or os.path.basename(pdf_path)
            setattr(args, "pdf", self.active_pdf_path)
            ASCIIColors.green(f"✓ Uploaded and activated: {self.active_pdf_name}")
            ASCIIColors.white(f"    └─ Server path: {self.active_pdf_path}")
        except Exception as e:
            ASCIIColors.red(f"✗ Upload failed: {e}")
    
    def _process_query(self, user_input: str, args) -> None:
        """Process user query and generate response"""
        intent = classify_turn(user_input)
        if intent.reply:
            ASCIIColors.cyan("\n» Assistant:")
            ASCIIColors.white(intent.reply)
            return

        mode = getattr(args, 'mode', 'hybrid')
        url = getattr(args, 'url', None)
        pdf_path = self.active_pdf_path or getattr(args, 'pdf', None)
        max_pages = getattr(args, 'max_pages', 500) if hasattr(args, 'max_pages') else getattr(args, 'max_pages', 500)
        depth = getattr(args, 'depth', 2) if hasattr(args, 'depth') else getattr(args, 'depth', 2)
        ASCIIColors.magenta(f"\n» Agentic RAG ({mode}):")
        if self.active_pdf_name:
            ASCIIColors.white(f"    └─ Active document: {self.active_pdf_name}")
        try:
            base_url = self._get_api_base_url()
            payload = {
                "question": user_input,
                "url": url,
                "pdf_path": pdf_path,
                "max_pages": max_pages,
                "depth": depth,
                "evaluate": bool(getattr(args, "evaluate", False)),
                "session_id": self.session_id,
            }
            metrics = render_stream(base_url, payload)
            if metrics:
                self.session_cost_usd += float(metrics.get("estimated_cost_usd", 0.0))
                ASCIIColors.white(f"    └─ Session est. cost: ${self.session_cost_usd:.6f}")
        except Exception as e:
            ASCIIColors.red(f"✗ Error querying server: {e}")
    
        # Remove upload/list/storage/working-dir handlers in API-only mode
    
    async def _handle_server_command(self) -> None:
        """Handle server status command in chat (async version)"""
        ASCIIColors.magenta("» Checking LightRAG server status...")
        
        try:
            # Check server health
            import requests  # type: ignore[import-not-found]
            base_url = self._get_api_base_url()
            response = requests.get(f"{base_url}/health", timeout=5)
            
            if response.status_code == 200:
                ASCIIColors.green("✓ Server is running and healthy")
            else:
                ASCIIColors.red("✗ Server is not responding or unhealthy")
                ASCIIColors.white(f"    └─ Status: ", end=""); ASCIIColors.yellow(str(response.status_code))
        except Exception as e:
            ASCIIColors.red(f"✗ Error checking server status: {str(e)}")
    
    def _show_server_status_splash(self) -> None:
        """Display server status using lightrag_server splash screen"""
        try:
            # Isolate argv to avoid argument conflicts during import
            import sys as _sys
            saved_argv = list(_sys.argv)
            _sys.argv = [_sys.argv[0]]
            try:
                # Import here to avoid heavy imports at module load
                from lightrag.api.utils_api import display_splash_screen  # type: ignore[import-not-found]
                from lightrag.api.config import global_args  # type: ignore[import-not-found]
                # Invoke the same splash screen used by the server
                display_splash_screen(global_args)
            finally:
                _sys.argv = saved_argv
        except Exception as e:
            # If FastAPI (utils_api deps) is not available, show a minimal splash fallback
            if isinstance(e, ImportError) and "fastapi" in str(e).lower():
                try:
                    from lightrag.api.config import global_args as _ga  # type: ignore[import-not-found]
                    self._print_server_status_fallback(_ga)
                    return
                except Exception as inner:
                    ASCIIColors.red(f"✗ Failed to display server status (fallback): {inner}")
            else:
                ASCIIColors.red(f"✗ Failed to display server status: {e}")

    def _print_server_status_fallback(self, args) -> None:
        """Lightweight server status when utils_api dependencies are unavailable"""
        top_border = "╔══════════════════════════════════════════════════════════════╗"
        bottom_border = "╚══════════════════════════════════════════════════════════════╝"
        width = len(top_border) - 4
        line1_text = "LightRAG Server Configuration Overview"
        line1 = f"║ {line1_text.center(width)} ║"
        banner = f"\n{top_border}\n{line1}\n{bottom_border}\n"
        ASCIIColors.cyan(banner)
        ASCIIColors.magenta("\n» Server Configuration:")
        ASCIIColors.white("    ├─ Host: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'host', '-')}")
        ASCIIColors.white("    ├─ Port: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'port', '-')}")
        ASCIIColors.white("    ├─ Workers: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'workers', '-')}")
        ASCIIColors.white("    ├─ CORS Origins: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'cors_origins', '-')}")
        ASCIIColors.white("    └─ SSL Enabled: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'ssl', '-')}")
        ASCIIColors.magenta("\n» Directory Configuration:")
        ASCIIColors.white("    ├─ Working Directory: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'working_dir', '-')}")
        ASCIIColors.white("    └─ Input Directory: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'input_dir', '-')}")
        ASCIIColors.magenta("\n» LLM Configuration:")
        ASCIIColors.white("    ├─ Binding: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'llm_binding', '-')}")
        ASCIIColors.white("    ├─ Host: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'llm_binding_host', '-')}")
        ASCIIColors.white("    ├─ Model: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'llm_model', '-')}")
        ASCIIColors.white("    └─ Temperature: ", end=""); ASCIIColors.yellow(f"{getattr(args, 'temperature', '-')}")

    def _handle_server_command_sync(self) -> None:
        """Handle server status command in chat (synchronous version)"""
        ASCIIColors.magenta("» Checking LightRAG server status...")
        
        try:
            # Use a simple HTTP request to check server status
            import requests  # type: ignore[import-not-found]
            
            try:
                base_url = self._get_api_base_url()
                response = requests.get(f"{base_url}/health", timeout=5)
                if response.status_code == 200:
                    data = response.json()
                    ASCIIColors.green("✓ Server is running and healthy")
                    
                    if "working_directory" in data:
                        ASCIIColors.white(f"    ├─ Working directory: ", end="")
                        ASCIIColors.yellow(f"{data['working_directory']}")
                    
                    if "configuration" in data:
                        config = data["configuration"]
                        ASCIIColors.white(f"    ├─ LLM binding: ", end="")
                        ASCIIColors.yellow(f"{config.get('llm_binding', 'unknown')}")
                        ASCIIColors.white(f"    ├─ Embedding binding: ", end="")
                        ASCIIColors.yellow(f"{config.get('embedding_binding', 'unknown')}")
                    
                    ASCIIColors.white(f"    └─ Status: ", end="")
                    ASCIIColors.green(f"{data.get('status', 'healthy')}")
                else:
                    ASCIIColors.red(f"✗ Server responded with status {response.status_code}")
                    
            except requests.exceptions.ConnectionError:
                ASCIIColors.red("✗ Server is not responding (connection refused)")
            except requests.exceptions.Timeout:
                ASCIIColors.red("✗ Server request timed out")
            except Exception as e:
                ASCIIColors.red(f"✗ Error checking server status: {str(e)}")
                
        except ImportError:
            ASCIIColors.red("✗ 'requests' library not available for server check")
            ASCIIColors.yellow("» Install with: pip install requests")
        except Exception as e:
            ASCIIColors.red(f"✗ Error checking server status: {str(e)}")

    def _get_api_base_url(self) -> str:
        """Resolve API base URL consistent with server settings.
        Priority: env(API_HOST/API_PORT) -> MCP tools config -> default.
        """
        # Load .env from lightrag/ if available to align with server config
        self._load_lightrag_env()
        # Prefer API_HOST/API_PORT if set by server manager launcher
        return resolve_api_base_url(self.mcp_tools)

    def _load_lightrag_env(self) -> None:
        """Attempt to load environment variables from src/lightrag/.env."""
        try:
            from dotenv import load_dotenv  # type: ignore[import-not-found]
            # Project root is parent of cli directory
            root = Path(__file__).parent.parent
            env_path = root / "src" / "lightrag" / ".env"
            if env_path.exists():
                load_dotenv(env_path, override=False)
        except Exception:
            # Silently ignore if dotenv is not available
            pass

    def _get_api_headers(self) -> Dict[str, str]:
        return get_api_headers()

    # Removed document/ingestion helpers; API is question/answer only
    
    def _show_help(self) -> None:
        """Show help in chat"""
        ASCIIColors.magenta("\n» Chat Commands:")
        ASCIIColors.white("    ├─ /help             Show this help")
        ASCIIColors.white("    ├─ /upload <pdf>     Upload and activate a PDF")
        ASCIIColors.white("    ├─ /server           Check Deepdoc API server status")
        ASCIIColors.white("    ├─ /clear            Clear screen")
        ASCIIColors.white("    └─ /exit             Exit chat")
        ASCIIColors.cyan("\n» Just type your questions to stream the Agentic RAG flow.")
    
    def _clear_screen(self) -> None:
        """Clear the screen"""
        try:
            if os.name == "nt":
                os.system("cls")
            else:
                os.system("clear")
        except Exception:
            print("\n" * 20)
    
    def _print_banner(self) -> None:
        """Print the chat banner"""
        ASCIIColors.cyan("╔════════════════════════════════════╗")
        ASCIIColors.cyan("║           Deepdoc CLI              ║")
        ASCIIColors.cyan("║       Interactive Chat Mode        ║")
        ASCIIColors.cyan("╚════════════════════════════════════╝")
    
    def _print_quick_help(self) -> None:
        """Print quick help"""
        # Show current working directory and storage info
        ASCIIColors.white("» Type your questions or use /help for commands")
        ASCIIColors.white("» Use /upload <pdf> to activate a PDF for this chat")
        ASCIIColors.white("» Type /exit or :q to quit")