"""
Clean, minimal argument parser for Deepdoc CLI
Only essential UI commands - no bloat
"""

import argparse
import sys
from pathlib import Path
from typing import Any

# Add project root to path for imports
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from cli.ui_commands import (
    cmd_chat,
    cmd_query,
    cmd_upload,
    cmd_server_status,
    cmd_help
)


def add_query_params(parser: argparse.ArgumentParser) -> None:
    """Add essential query parameters"""
    parser.add_argument(
        "--mode", 
        choices=["local", "global", "hybrid", "naive", "mix"], 
        default="hybrid",
        help="Query mode (default: hybrid)"
    )
    parser.add_argument(
        "--stream", 
        action="store_true", 
        default=True,
        help="Use streaming output (default)"
    )
    parser.add_argument(
        "--no-stream",
        dest="stream",
        action="store_false",
        help="Use compact non-streaming output"
    )
    # API-backed Agentic RAG parameters
    parser.add_argument("--url", type=str, default=None, help="URL to a PDF document")
    parser.add_argument("--pdf", type=str, default=None, help="Path to a local PDF file")
    parser.add_argument("--max-pages", type=int, default=500, help="Maximum pages to process")
    parser.add_argument("--depth", type=int, default=2, help="Navigation depth")
    parser.add_argument("--evaluate", action="store_true", help="Run optional faithfulness and relevance evaluators")


def build_parser() -> argparse.ArgumentParser:
    """Build the minimal CLI argument parser"""
    parser = argparse.ArgumentParser(
        description="Deepdoc CLI: Clean, minimal RAG interface",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                           # Interactive chat mode
  %(prog)s query "What is this?"     # Single question
  %(prog)s upload file.pdf           # Upload document
        """
    )
    
    # Global options
    parser.add_argument(
        "--verbose", 
        action="store_true", 
        help="Verbose output for debugging"
    )
    parser.add_argument(
        "--no-banner", 
        action="store_true", 
        help="Suppress startup banner"
    )

    # Subcommands
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Chat command (default)
    chat_parser = subparsers.add_parser("chat", help="Interactive chat mode")
    add_query_params(chat_parser)
    chat_parser.set_defaults(func=cmd_chat)

    # Query command
    query_parser = subparsers.add_parser("query", help="Ask a single question")
    query_parser.add_argument("question", help="Question to ask")
    add_query_params(query_parser)
    query_parser.set_defaults(func=cmd_query)

    # Upload command
    upload_parser = subparsers.add_parser("upload", help="Upload a PDF document")
    upload_parser.add_argument("pdf_path", help="Path to a local PDF file")
    upload_parser.set_defaults(func=cmd_upload)

    # Server status command
    server_status_parser = subparsers.add_parser("server", help="Show server status")
    server_status_parser.set_defaults(func=cmd_server_status)

    # Help command
    help_parser = subparsers.add_parser("help", help="Show help information")
    help_parser.set_defaults(func=cmd_help)

    # Set default function for when no command is provided [[memory:6228845]]
    parser.set_defaults(func=cmd_chat)

    return parser


def validate_args(args) -> bool:
    """Validate parsed arguments"""
    if not hasattr(args, 'func'):
        return False
    
    return True


def get_command_function(args):
    """Get the command function from parsed arguments"""
    if hasattr(args, 'func'):
        return args.func
    return None