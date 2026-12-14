---
name: pi-rex
description: Choose subscription models and reasoning effort as a conductor, then delegate independent tasks to Pi, native Devin or Claude Code workers in Rex panes. Use for parallel workers, structured events, Pi RPC steering and sessions, or collecting verified worker reports.
---

# Conductor-led workers in Rex

The conductor owns decomposition, provider/model/effort choice, escalation and validation. A worker executes one bounded brief. Recursive delegation needs an explicit user request.

## 1. Pick the provider

| User names | Route |
| --- | --- |
| GPT | Pi, verified ChatGPT subscription auth |
| Claude | Native Claude Code, verified Claude subscription auth |
| Devin | Verified Devin subscription. Pi `devin-cli` bridge for read-only work; native Devin for edits or tests that write files |
| Nothing | Prefer Devin; if it cannot serve the task or its allowance is gone, record a verified GPT or Claude alternative |

Honor named providers and models. Verify real auth and billing in the launch environment; if launch would need token billing or overage, hold and report. Keep global settings and auth untouched.

## 2. Pick the model and effort

Read [model-routing.yaml](references/model-routing.yaml) (or the user's replacement), then follow [model-selection.md](references/model-selection.md). Resolve exact IDs and supported effort from the live inventory. Defaults: exploration, docs, routine edits and unit tests use SWE 2.1; planning and open-ended implementation use Sonnet, then GPT Sol; architecture stays with the conductor. Use the lowest effort that fits.

## 3. Write the brief

Use [brief-template.md](references/brief-template.md). It sets the objective, ownership, limits and a hard report-size cap. Put shared context in the brief once. Prefer one worker over several that would re-read the same files.

## 4. Launch

Read the installed Rex guide (`rex __internal skill`); use explicit session and anchor block IDs and verify cwd. Then read only the recipe for your route:

| Route | Read |
| --- | --- |
| Pi finite job (print/JSON) or interactive | [workers.md](references/workers.md) |
| Pi persistent, steering, follow-ups, compaction | [rpc.md](references/rpc.md) |
| Native Devin or Devin bridge | [devin.md](references/devin.md) |
| Native Claude Code | [claude.md](references/claude.md) |
| Resume, fork, JSON events, usage, compaction | [session-events.md](references/session-events.md) |

Finite workers run through [run_worker.sh](scripts/run_worker.sh). Launch independent jobs without `--wait`, within budget and rate limits. Concurrent writers get disjoint files or separate approved worktrees; shared schemas, lockfiles and migrations stay with the conductor. Commits, pushes and deployments need user authorization. Keep credentials out of briefs, arguments, Rex metadata and logs.

## 5. Monitor

Do not poll with `rex capture`. Wait for the atomic `exit` file (or RPC `agent_settled`), then read only the report file. A missing exit file means unknown: check Rex or RPC state before declaring a timeout or retrying. Pi: check structured completion and final assistant errors as well as exit code. Track elapsed time and usage where reported; label unknown values unavailable. Stop a session whose effective model differs from the intended one.

## 6. Verify and escalate

Require a report with status (done/partial/blocked), conclusions, `path:line` evidence, changes, tests and blockers. Spot-check from that evidence and the test output; do a full re-read only for risky changes. Run integration checks and resolve conflicts.

On rate limits, quota exhaustion, provider or permission errors, timeouts or weak results: report evidence, confirm process state, inspect partial writes, respect retry windows, and avoid cycling models that share an allowance. Then retry, narrow the brief, change effort or model, or take over, recording each as a new attempt. Use a different model family for independent review only where the route asks for it and the change is risky (auth, migrations, public APIs, security). Keep panes for inspection; interrupt only your own jobs by explicit block ID.

Keep a private record per attempt: brief, route, tag, exact provider/model, effort, cwd, block and session IDs, status. More detail is in model-selection.md.
