#!/bin/sh
# Run one finite worker and keep the pane's status readable by a human.
#
# Usage: run_worker.sh TASK_ID RUN_DIR -- COMMAND [ARGS...]
#
# The pane shows:
#   - a RUNNING banner (task, start time, where the output goes),
#   - a status line refreshed every 30 s (elapsed time, log size),
#   - a final banner: DONE (exit 0) or FAILED (exit N), "safe to close", and the worker's output.
# Files in RUN_DIR: stdout.txt, stderr.txt, exit (written last, atomically).
# A missing RUN_DIR/exit means the worker is still running or was interrupted.
set -u
task_id=$1; run_dir=$2; shift 2
[ "${1:-}" = "--" ] && shift
umask 077
mkdir -p "$run_dir" || exit 1
start=$(date +%s)
printf '\n=== %s: RUNNING since %s (do not close this pane) ===\n' "$task_id" "$(date '+%H:%M:%S')"
printf 'Output: %s/stdout.txt  (some modes write their reply only at the end)\n\n' "$run_dir"

"$@" >"$run_dir/stdout.txt" 2>"$run_dir/stderr.txt" &
pid=$!
trap 'kill "$pid" 2>/dev/null' INT TERM HUP

while kill -0 "$pid" 2>/dev/null; do
  el=$(( $(date +%s) - start ))
  sz=$(wc -c <"$run_dir/stdout.txt" 2>/dev/null | tr -d ' ')
  printf '\r[%s] running %dm%02ds, stdout %s bytes   ' "$task_id" $((el / 60)) $((el % 60)) "${sz:-0}"
  i=0
  while [ $i -lt 30 ] && kill -0 "$pid" 2>/dev/null; do sleep 1; i=$((i + 1)); done
done
wait "$pid"; rc=$?
printf '%s\n' "$rc" >"$run_dir/exit.tmp" && mv "$run_dir/exit.tmp" "$run_dir/exit"

el=$(( $(date +%s) - start ))
if [ "$rc" -eq 0 ]; then state=DONE; else state="FAILED (exit $rc)"; fi
printf '\n\n=== %s: %s after %dm%02ds at %s - safe to close this pane ===\n\n' \
  "$task_id" "$state" $((el / 60)) $((el % 60)) "$(date '+%H:%M:%S')"
cat "$run_dir/stdout.txt"
[ -s "$run_dir/stderr.txt" ] && { printf '\n--- stderr (tail) ---\n'; tail -n 20 "$run_dir/stderr.txt"; }
exit "$rc"
