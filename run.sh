#!/usr/bin/env bash
# Run Strike locally (Mac or Dell/WSL/Linux). First run sets everything up.
# Usage:  ./run.sh     then open http://localhost:8700
set -euo pipefail
cd "$(dirname "$0")"

PY=""
for c in python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3,11))'; then PY=$c; break; fi
done
if [ -z "$PY" ]; then
  echo "Strike needs Python 3.11 or newer."
  echo "On Mac:  brew install python@3.12   (then run ./run.sh again)"
  exit 1
fi

if [ ! -d .venv ]; then
  echo "First run: setting up (about 30 seconds)..."
  "$PY" -m venv .venv
fi
.venv/bin/pip install -q --upgrade pip >/dev/null
.venv/bin/pip install -q -e . >/dev/null

# Open as its own app window (no tabs, no address bar) when Chrome is installed.
(
  sleep 3
  if [ -d "/Applications/Google Chrome.app" ]; then
    open -na "Google Chrome" --args --app=http://localhost:8700 --window-size=1500,900
  elif command -v open >/dev/null; then
    open http://localhost:8700
  fi
) &
echo "Strike running at http://localhost:8700  (Ctrl+C to stop)"
exec .venv/bin/uvicorn strike.app:app --host 127.0.0.1 --port 8700
