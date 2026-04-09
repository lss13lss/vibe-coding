#!/bin/zsh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$PROJECT_DIR/.env"
PYTHON_BIN="/Users/jiawangliang/vibe coding/.venv/bin/python"

"$PYTHON_BIN" "$PROJECT_DIR/main.py" \
  --env-file "$ENV_FILE" \
  export-yesterday
