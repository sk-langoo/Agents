#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root=$(pwd -P)
log_dir=${PROMETHEUS_LOG_DIR:-data}
pid_file="$log_dir/prometheus.pid"
if [ ! -f "$pid_file" ]; then printf 'No recorded Prometheus processes.\n'; exit 0; fi
unverified=0
while read -r pid; do
  case "$pid" in *[!0-9]*|'') continue;; esac
  if ! probe=$(kill -0 "$pid" 2>&1); then
    case "$probe" in
      *[Nn]o\ such\ process*) continue;;
      *) printf 'Cannot check recorded process %s: %s\n' "$pid" "$probe"; unverified=1; continue;;
    esac
  fi
  command_line=$(ps -p "$pid" -o command= 2>/dev/null || true)
  process_dir=$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1 || true)
  case "$command_line:$process_dir" in
    *uvicorn*backend.main:app*:"$root"|*vite*:"$root"/frontend)
      if ! kill "$pid" 2>/dev/null; then unverified=1; fi;;
    *) printf 'Could not safely identify recorded process %s; leaving it untouched.\n' "$pid"; unverified=1;;
  esac
done < "$pid_file"
if [ "$unverified" -ne 0 ]; then
  printf 'Stop incomplete. The PID file was retained; Ctrl-C in the demo terminal is another safe option.\n'
  exit 1
fi
rm -f "$pid_file"
printf 'Stop requested for matching recorded Prometheus processes.\n'
