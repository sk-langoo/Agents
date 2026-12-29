#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
log_dir=${PROMETHEUS_LOG_DIR:-data}
mkdir -p "$log_dir"
[ -x .venv/bin/python ] && [ -d frontend/node_modules ] || { printf 'Run ./scripts/setup.sh first.\n'; exit 1; }
BACKEND_PORT=${BACKEND_PORT:-8000}
FRONTEND_PORT=${FRONTEND_PORT:-5173}
export BACKEND_PORT
for port in "$BACKEND_PORT" "$FRONTEND_PORT"; do
 if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then printf 'Port %s is already in use. Stop the owning process or change the configuration.\n' "$port"; exit 1; fi
done
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port "$BACKEND_PORT" > "$log_dir/backend.log" 2>&1 & backend_pid=$!
(cd frontend && exec ./node_modules/.bin/vite --host 127.0.0.1 --port "$FRONTEND_PORT" --strictPort) > "$log_dir/frontend.log" 2>&1 & frontend_pid=$!
printf '%s\n%s\n' "$backend_pid" "$frontend_pid" > "$log_dir/prometheus.pid"
trap 'kill "$backend_pid" "$frontend_pid" 2>/dev/null || true; rm -f "$log_dir/prometheus.pid"' EXIT INT TERM
printf 'Starting Prometheus at http://localhost:%s (API: http://localhost:%s)...\n' "$FRONTEND_PORT" "$BACKEND_PORT"
ready=0
for attempt in $(seq 1 100); do
 if curl -fsS "http://127.0.0.1:$BACKEND_PORT/api/health" >/dev/null 2>&1 && curl -fsS "http://127.0.0.1:$FRONTEND_PORT/" >/dev/null 2>&1; then ready=1; break; fi
 if ! kill -0 "$backend_pid" 2>/dev/null || ! kill -0 "$frontend_pid" 2>/dev/null; then break; fi
 sleep .2
done
if [ "$ready" -ne 1 ]; then printf 'Startup failed. Check %s/backend.log and %s/frontend.log.\n' "$log_dir" "$log_dir"; exit 1; fi
printf 'Prometheus is ready at http://localhost:%s. Press Ctrl-C to stop. Replay mode uses no API calls.\n' "$FRONTEND_PORT"
wait "$backend_pid"
