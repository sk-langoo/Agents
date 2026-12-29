#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
(cd frontend && npm ci && npm run build)
[ -f .env ] || cp .env.example .env
printf 'Setup complete. Run ./scripts/start.sh --demo\n'
