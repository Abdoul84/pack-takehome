#!/usr/bin/env bash
# One-shot setup for macOS / Unix: venv, deps, ingest, validate.
# Usage: chmod +x run_all.sh && ./run_all.sh

set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if ! command -v python3 &>/dev/null; then
  echo "Error: python3 not found. Install Python 3 (e.g. python.org or Homebrew), then retry." >&2
  exit 1
fi

echo "==> Creating venv at .venv"
python3 -m venv .venv

# shellcheck disable=SC1091
source ".venv/bin/activate"

echo "==> Installing dependencies"
python3 -m pip install --upgrade pip >/dev/null
python3 -m pip install -r requirements.txt

echo "==> Ingest"
python3 src/ingest.py

echo "==> Validate"
python3 src/validate.py

echo ""
echo "================================================================"
echo "  SUCCESS — venv ready, dependencies installed, ingest + validate OK"
echo "================================================================"
echo "  Next step: open dashboard/index.html in your browser."
echo "  Outputs:   analytics.db  |  dashboard/metrics.js"
echo "================================================================"
