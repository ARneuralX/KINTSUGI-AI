#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
PORT="${PORT:-8001}"
URL="http://127.0.0.1:${PORT}/?autoplay=1"

cd "$BACKEND_DIR"

if [[ -f "$BACKEND_DIR/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$BACKEND_DIR/.env"
  set +a
fi

VENV_ACTIVATED=0
if [[ -f "$BACKEND_DIR/.venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$BACKEND_DIR/.venv/bin/activate"
  VENV_ACTIVATED=1
elif [[ -f "$ROOT_DIR/.venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT_DIR/.venv/bin/activate"
  VENV_ACTIVATED=1
fi

if [[ "$VENV_ACTIVATED" -eq 1 ]]; then
  uvicorn kintsugi.main:app --host 127.0.0.1 --port "$PORT" &
else
  python3 -m uvicorn kintsugi.main:app --host 127.0.0.1 --port "$PORT" &
fi
SERVER_PID=$!

stop_server() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
}
trap stop_server EXIT INT TERM

ready=0
for _ in {1..60}; do
  if curl --silent --fail "$URL" -o /dev/null; then
    ready=1
    break
  fi
  sleep 0.5
done

if [[ "$ready" -ne 1 ]]; then
  echo "Server did not become ready at http://127.0.0.1:${PORT}/" >&2
  exit 1
fi

if command -v open >/dev/null 2>&1; then
  open -a "Google Chrome" "$URL" 2>/dev/null || open "$URL"
elif command -v google-chrome >/dev/null 2>&1; then
  google-chrome "$URL" >/dev/null 2>&1 &
elif command -v chromium >/dev/null 2>&1; then
  chromium "$URL" >/dev/null 2>&1 &
else
  echo "Chrome was not found; open $URL in a browser."
fi

wait "$SERVER_PID"
