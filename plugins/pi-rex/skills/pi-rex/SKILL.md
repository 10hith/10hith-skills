---
name: pi-rex
description: Delegate work to Pi coding-agent CLI subagents in Rex terminal panes, select configured models per worker, launch parallel tasks with codemode, run Devin subagents (Devin models and effort levels through Pi's devin-cli provider), stream JSON events, control RPC workers, steer, compact, fork or resume sessions, and collect verified reports as a conductor.
---

# Pi workers in Rex

Act as conductor: decompose the task, launch independent Pi workers, monitor them and integrate their results. Use the user's already configured Pi providers; never change authentication, provider configuration or global defaults for delegation.

## Discover

- Load the Rex skill with `rex __internal skill`; if unavailable, use `rex whoami --json` and command help. Outside Rex, the CLI may not be on PATH; locate the installed binary or ask for the intended Rex session. On macOS the app may bundle it at `/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex`.
- Identify the intended session and anchor block, using `$REX_BLOCK` only when verified. For explicit targets inspect the session; never guess from focus.
- On the worker host, run `pi --help` and `pi --list-models` (or append a search term). Choose exact provider/model IDs from the inventory; use the conductor's requested model per task. Do not silently substitute a model. If no specific model is requested, choose from configured options appropriate to the work.
- Confirm the worker cwd and project trust requirements. Do not automatically approve untrusted resources or bypass sandbox/approval rules. Pi has the permissions of its host process; a pane is not a sandbox.

## Dispatch

Choose execution mode:
- Print mode for simple finite assignments.
- JSON event mode for finite work requiring structured monitoring.
- RPC mode for persistent workers that need programmatic model changes, steering, queued follow-ups, compaction or state inspection. Use the bundled transport and [RPC recipes](references/rpc.md); never treat raw terminal capture as the RPC protocol.
- Interactive mode when a human needs the Pi TUI. 
Use Code Mode on every worker where supported, with `--tools +codemode` (adds to configured tools rather than replacing them). If unsupported, report it and use ordinary tools; do not change global settings. Devin workers are the exception (see below).

**Devin subagents.** When the user asks for Devin subagents, workers or models, use the `devin-cli` provider: `--model devin-cli/<family>` with the effort in `--thinking`. Follow [Devin recipes](references/devin.md) for the preflight, the model and effort table, kickoff commands and limits. These workers get text only (no Pi tools or Code Mode, so omit `--tools +codemode`), they cannot write files, and each turn is limited to 120 s. A wrong model ID or an exhausted Devin quota fails with an error that names the next step; follow it rather than retrying blindly.

Example (variables are actual values chosen by the conductor):

```sh
rex split -b "$anchor" --split=right --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  pi --model "$provider/$model" --tools +codemode --print -- "$prompt"
```

`$skill_dir` is this skill's base directory (shown when the skill loads). Always launch finite (print or JSON) workers through `scripts/run_worker.sh`, never with a bare redirect such as `pi ... > log`, which leaves the pane blank. The wrapper keeps the pane readable for the user: a RUNNING banner ("do not close"), an elapsed-time line refreshed every 30 s, then `DONE` or `FAILED (exit N)` with "safe to close this pane" and the worker's output. It writes `stdout.txt`, `stderr.txt` and an atomic `exit` file to `$run_dir`; wait on the `exit` file (missing = still running or interrupted), not on pane text.

Use `rex run` instead of `rex split` for a new tab when many workers would overcrowd a single tab. Save the returned `.block_ids[0]` per worker. Launch all independent jobs without `--wait` before waiting on any; cap concurrency to the user's budget and provider limits. Start dependent tasks only after their prerequisites are validated.

Give each worker an explicit objective, scope, acceptance criteria, files it may touch, relevant project instructions, and report destination. Tell it to use codemode for independent reads/searches, safe parallel tool operations and concise aggregation; sequence dependent operations. No recursive delegation unless requested. Do not expose secrets in prompts, CLI arguments, Rex environment metadata or logs.

For parallel edits, allocate disjoint file ownership or separate approved Git worktrees; prefer read-only parallel research/reviews. Coordinate shared schema, lockfile and migration changes centrally. Do not let workers commit, push, deploy or alter production unless the user authorized that action.

## Session lifecycle

Use distinct session IDs per worker. Resume exact sessions, never the most recent arbitrary session. Fork settled sessions when multiple workers need the same accumulated context; fork worktrees separately if edits overlap. Keep automatic compaction enabled; compact manually only at a safe idle checkpoint when context pressure warrants it, preserving decisions, constraints and unresolved work. See [session and event recipes](references/session-events.md).

## Monitor and collect

Track task ID, model, cwd, block ID, session ID (if used), report path and state. Inspect with `rex capture -b "$block" --trim --unwrap`; use bounded `rex wait --for 10m "$block"` for finite jobs. For RPC workers, wait for the session to settle and confirm state rather than waiting for the pane process to exit. A wait timeout is not proof of exit or failure. Check process/pane state and job evidence before retrying. Do not duplicate active work.

Require a final report with status (done/partial/blocked), conclusions, files and line references, changes, test commands/results, and remaining blockers. Prefer durable per-worker reports and exit-status files for long jobs, rather than relying on terminal scrollback. See [worker recipes](references/workers.md) for logging, resumable sessions and interactive steering.

Read reports, independently inspect changed files and test results, resolve conflicts, run integration checks, and present one consolidated answer. Keep panes available for user inspection unless asked to close them. Interrupt only your own runaway/cancelled jobs using the precise block ID.

