#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ -x .venv/bin/python ] && [ -d frontend/node_modules/playwright-core ] && .venv/bin/python -c 'import fastapi, uvicorn, pytest, jsonschema' >/dev/null 2>&1; then
  printf 'Existing Python and frontend dependencies found.\n'
  (cd frontend && npm run build)
else
  printf 'Installing missing project dependencies; internet access may be required.\n'
  ./scripts/setup.sh
fi
printf 'Browser check: make browser-check\n'
