#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
.venv/bin/python - <<'PY'
from backend.main import archive_replays
count=archive_replays()
print(f'{count} completed replay runs archived; source versions and live runs are preserved. Active runs were not changed.')
PY
