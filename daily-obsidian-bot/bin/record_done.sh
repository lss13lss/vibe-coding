#!/bin/zsh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$PROJECT_DIR/.env"
PYTHON_BIN="/Users/jiawangliang/vibe coding/.venv/bin/python"
TEXT="${*:-}"

if [[ -z "$TEXT" ]]; then
  echo "usage: record_done.sh '完成：事项'"
  exit 1
fi

"$PYTHON_BIN" "$PROJECT_DIR/main.py" \
  --env-file "$ENV_FILE" \
  record \
  --text "$TEXT" \
  --user-id "feishu-default-user" \
  --chat-id "feishu-default-chat" \
  --source "feishu"
