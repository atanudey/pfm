#!/usr/bin/env bash
# Starts the Portfolio FastAPI app inside the Codespace and keeps it running.
# Invoked by the devcontainer postAttachCommand; safe to run repeatedly.
set -euo pipefail

cd "$(dirname "$0")/.."

# First run: create a .env from the template so data-source keys can be added later.
[ -f .env ] || cp .env.example .env

# Don't launch a second copy if one is already serving.
if curl -fsS -o /dev/null --max-time 2 http://127.0.0.1:8000/ 2>/dev/null; then
  echo "Portfolio app already running on :8000"
  exit 0
fi

# Populate the DB with sample data (holdings, trades, synthetic prices & NAV)
# so every chart renders with no API keys. Idempotent; skips if real prices exist.
echo "Seeding sample data…"
python -m backend.seed_sample || echo "(sample seeding skipped)"

echo "Starting Portfolio app on :8000 (uvicorn --reload)…"
nohup python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload \
  > /tmp/portfolio-app.log 2>&1 &
disown

echo "Started. Logs: /tmp/portfolio-app.log"
echo "Open the forwarded port 8000 (Ports panel) to view the app on your phone."
