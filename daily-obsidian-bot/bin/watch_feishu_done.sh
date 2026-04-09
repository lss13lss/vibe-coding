#!/bin/zsh
set -euo pipefail

ROOT_DIR="/Users/jiawangliang/vibe coding/daily-obsidian-bot"
PYTHON_BIN="/Users/jiawangliang/vibe coding/.venv/bin/python"
ENV_FILE="$ROOT_DIR/.env"

exec "$PYTHON_BIN" "$ROOT_DIR/main.py" --env-file "$ENV_FILE" watch-feishu-log
