"""
Deepdoc CLI - Clean Entry Point
Minimal, bloat-free CLI interface for Agentic RAG API
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))
src_root = project_root / "src"
if str(src_root) not in sys.path:
    sys.path.insert(0, str(src_root))

from cli.agent_stream import ensure_api_server_running
from cli.parser import build_parser, validate_args, get_command_function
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


def configure_output_encoding():
    """Use UTF-8 so CLI glyphs render on Windows terminals."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def print_welcome():
    """Print welcome message"""
    ASCIIColors.cyan("* Deepdoc CLI - Document Search Engine")
    ASCIIColors.white("  Drill down into your documents to get answers.")
    print()


def print_help_hint():
    """Print help hint for new users"""
    ASCIIColors.magenta("» Quick Start Tips:")
    ASCIIColors.white("    ├─ Use 'query <text>' to ask questions against the running API")
    ASCIIColors.white("    ├─ Use 'chat' for interactive mode")
    ASCIIColors.white("    └─ Use '--help' for full command reference")
    print()


async def async_main():
    """Async main CLI entry point"""
    parser = build_parser()
    
    # Parse arguments
    args = parser.parse_args()
    
    # Validate arguments
    if not validate_args(args):
        sys.exit(1)
    
    # Print welcome for interactive commands
    if not hasattr(args, 'command') or args.command in [None, 'chat']:
        print_welcome()

    if getattr(args, "command", None) not in {"help"} and not _is_local_query(args):
        ensure_api_server_running()
    
    # Get and execute command function
    command_func = get_command_function(args)
    
    if command_func:
        try:
            # Check if command function is async
            import inspect
            if inspect.iscoroutinefunction(command_func):
                await command_func(args)
            else:
                command_func(args)
        except KeyboardInterrupt:
            ASCIIColors.cyan("\nGoodbye!")
            sys.exit(0)
        except Exception as e:
            ASCIIColors.red(f"✗ Error: {e}")
            if getattr(args, 'verbose', False):
                import traceback
                traceback.print_exc()
            sys.exit(1)
    else:
        ASCIIColors.red("✗ Unknown command. Use --help for available commands.")
        sys.exit(1)


def main():
    """Main CLI entry point"""
    import asyncio
    configure_output_encoding()
    asyncio.run(async_main())


def _is_local_query(args) -> bool:
    if getattr(args, "command", None) != "query":
        return False
    question = getattr(args, "question", "")
    return bool(classify_turn(question).reply)


if __name__ == "__main__":
    main()