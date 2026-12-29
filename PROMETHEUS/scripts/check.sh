#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 --version
node --version
[ -x .venv/bin/python ] || { printf 'Virtual environment missing; run setup.\n'; exit 1; }
[ -d frontend/node_modules ] || { printf 'Frontend dependencies missing; run setup.\n'; exit 1; }
.venv/bin/python -m pytest -q
(cd frontend && npm run build)
printf 'Replay fixtures and restricted runtime verified by tests. Live connection is not tested automatically.\n'
