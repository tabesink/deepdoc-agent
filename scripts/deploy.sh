#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

command -v python3 >/dev/null 2>&1 && PYTHON_BIN="python3" || PYTHON_BIN="python"
command -v "${PYTHON_BIN}" >/dev/null 2>&1 || (echo "Python 3.10+ is required but was not found."; exit 1)

VENV_DIR="${PROJECT_ROOT}/.venv"
VENV_PYTHON="${VENV_DIR}/bin/python"
BOOTSTRAP_MARKER="${VENV_DIR}/.deepdoc_bootstrapped"

test -x "${VENV_PYTHON}" || (echo "Creating virtual environment..." && "${PYTHON_BIN}" -m venv "${VENV_DIR}")

echo "Bootstrapping environment..."
"${VENV_PYTHON}" -m pip install --upgrade pip >/dev/null
test -f "${BOOTSTRAP_MARKER}" || ("${VENV_PYTHON}" -m pip install -e . && touch "${BOOTSTRAP_MARKER}")

test "$#" -gt 0 || set -- chat

echo "Launching Deepdoc CLI..."
exec "${VENV_PYTHON}" -m cli.main "$@"
