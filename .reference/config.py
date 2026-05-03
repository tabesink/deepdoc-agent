from __future__ import annotations

from typing import Final
from pathlib import Path
import os


# Default model selections for the project. Override via env vars if needed.
DEFAULT_PLANNER_MODEL: Final[str] = os.getenv("FINANCE_PLANNER_MODEL", "gpt-4o-mini")
DEFAULT_SOLVER_MODEL: Final[str] = os.getenv("FINANCE_SOLVER_MODEL", "gpt-4o-mini")
DEFAULT_EXECUTOR_MODEL: Final[str] = os.getenv("FINANCE_EXECUTOR_MODEL", DEFAULT_SOLVER_MODEL)
DEFAULT_REPLANNER_MODEL: Final[str] = os.getenv("FINANCE_REPLANNER_MODEL", DEFAULT_PLANNER_MODEL)

# Maximum number of refine iterations for plan-execute-refine agent
def _parse_int(value: str | None, default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except Exception:
        return default

def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    try:
        v = value.strip().lower()
        if v in {"1", "true", "yes", "y", "on"}:
            return True
        if v in {"0", "false", "no", "n", "off"}:
            return False
    except Exception:
        pass
    return default

DEFAULT_MAX_REFINE_STEPS: Final[int] = _parse_int(os.getenv("FINANCE_MAX_REFINE_STEPS"), 5)

# Threshold for detecting repeated identical tool calls during execution
DEFAULT_TOOL_REPEAT_THRESHOLD: Final[int] = _parse_int(os.getenv("FINANCE_TOOL_REPEAT_THRESHOLD"), 3)

# How many recent conversation turns (user, ai) to pass into planning/execution/refine
DEFAULT_HISTORY_TURNS: Final[int] = _parse_int(os.getenv("FINANCE_HISTORY_TURNS"), 2)

# Hard cap on total agent execution steps (plan items executed) before forcing a stop
DEFAULT_MAX_AGENT_STEPS: Final[int] = _parse_int(os.getenv("FINANCE_MAX_AGENT_STEPS"), 30)

# How many times the same exact step text can be executed before intervention
DEFAULT_STEP_REPEAT_THRESHOLD: Final[int] = _parse_int(os.getenv("FINANCE_STEP_REPEAT_THRESHOLD"), 2)

# When loops are detected, proactively ask the user for missing inputs instead of continuing
AUTO_CLARIFY_ON_LOOP: Final[bool] = _parse_bool(os.getenv("FINANCE_AUTO_CLARIFY_ON_LOOP"), True)

# When initial user input appears ambiguous, ask for clarification before any tool use
AUTO_CLARIFY_ON_AMBIGUITY: Final[bool] = _parse_bool(os.getenv("FINANCE_AUTO_CLARIFY_ON_AMBIGUITY"), True)

# If true, the human_assistance tool will actually pause the graph via interrupt
# Requires a checkpointer and a UI that can resume with a Command
AUTO_HITL_INTERRUPT: Final[bool] = _parse_bool(os.getenv("FINANCE_AUTO_HITL_INTERRUPT"), False)


def get_project_root() -> Path:
    """Return the project root path (two parents up from this file)."""
    return Path(__file__).resolve().parents[2]


def ensure_env_loaded() -> None:
    """Load .env from project root if present; noop if already loaded.

    This centralizes environment setup across entrypoints.
    """
    try:
        from dotenv import load_dotenv

        load_dotenv(get_project_root() / ".env")
    except Exception:
        # If dotenv is not available or load fails, continue with process env
        pass


# ---------------------------
# Graphiti / Knowledge Graph config
# ---------------------------
# If you provide these, the app will connect to a persistent Graphiti-backed Neo4j
# and build a vector index for similarity search at startup.

GRAPHITI_NEO4J_URI: Final[str | None] = os.getenv("GRAPHITI_NEO4J_URI")
GRAPHITI_NEO4J_USER: Final[str | None] = os.getenv("GRAPHITI_NEO4J_USER")
GRAPHITI_NEO4J_PASSWORD: Final[str | None] = os.getenv("GRAPHITI_NEO4J_PASSWORD")

# Embedding model for similarity search (LangChain OpenAI embeddings)
# Examples: "text-embedding-3-small" (OpenAI), "text-embedding-3-large"
GRAPHITI_EMBEDDING_MODEL: Final[str] = os.getenv("GRAPHITI_EMBEDDING_MODEL", "text-embedding-3-small")

