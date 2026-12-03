#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! "$PYTHON_BIN" -c "import PySide6" >/dev/null 2>&1; then
  if [ -x "$HOME/.pyenv/shims/python3" ]; then
    PYTHON_BIN="$HOME/.pyenv/shims/python3"
  fi
fi

exec "$PYTHON_BIN" "$ROOT_DIR/indexer/okru_finder_gui.py" "$@"
