---
name: pi-rex
description: Choose subscription models and reasoning effort as a conductor, then delegate independent tasks to Pi, native Devin or Claude Code workers in Rex panes. Use for parallel workers, structured events, Pi RPC steering and sessions, or collecting verified worker reports.
---

# Conductor-led workers in Rex

The conductor owns task decomposition, provider, model and effort selection, escalation and validation. A worker executes one bounded brief using the conductor's model selection. Recursive delegation requires an explicit user request.

## Choose the worker

| User names | Eligible route |
| --- | --- |
| GPT | Pi with verified ChatGPT subscription authentication |
| Claude | Native Claude Code CLI with verified Claude subscription authentication |
| Devin | Verified Devin subscription. Use Pi's `devin-cli` bridge for compatible read-only tasks and native Devin for workspace edits or tests that write artifacts. Eligible Devin models include GPT, Claude and Devin-native families. |
| No provider | Prefer Devin. If it cannot serve the task or its allowance is exhausted, the conductor may choose and record a verified GPT or Claude subscription alternative. |

Honor an explicitly named provider or model. Verify actual authentication and billing in the launch environment. Reserve premium models for work that benefits from them. If billing is unverified or launch would require separate token billing or overage, hold the launch and report the blocker. Keep global settings and authentication intact.

Read the shipped [model-routing.yaml](references/model-routing.yaml), or a replacement catalog the user supplies. Use its ordered model tags and effort defaults with the [selection and discovery recipe](references/model-selection.md). File exploration defaults to SWE 2.1 at medium. Clear implementation also prefers SWE 2.1. Planning analysis and implementation with unresolved design choices prefer Sonnet, then GPT Sol. Architecture decisions stay with the conductor. Resolve exact IDs and supported effort using the live inventory on the worker host.

## Dispatch

- Read the installed Rex guide with `rex __internal skill`. Use explicit session and anchor block IDs. Verify the target and cwd. Use the installed guide and command help if the Rex version differs. A pane shares the host's process permissions.
- Create a private record per attempt with the brief, objective, deliverables, acceptance criteria, cwd, file ownership, allowed operations, time limits, harness, billing basis, task route, model tag, exact provider/model, effort and rationale. Record the Rex block ID and harness session ID, where available. Keep credentials out of briefs, arguments, Rex metadata and logs.
- Use [worker recipes](references/workers.md) for finite Pi print or JSON jobs and interactive Pi workers. Use [RPC recipes](references/rpc.md) for persistent Pi workers needing steering, queued follow-ups, compaction or programmatic state checks. Use [Devin recipes](references/devin.md) or [Claude recipes](references/claude.md) for their authentication, discovery and launch specifics.
- Launch finite workers through [run_worker.sh](scripts/run_worker.sh) for readable pane status, captured output and an atomic exit record. Use Pi Code Mode with `--tools +codemode` where supported. Omit it for the Devin bridge. Code Mode can batch independent tool calls. Sequence dependent operations.
- Launch independent jobs without `--wait`, within user budget and provider concurrency limits. Use `rex run` for a separate tab when needed. Start dependent jobs after verifying prerequisites. Give concurrent writers disjoint files or separate approved worktrees. Keep shared schemas, lockfiles and migrations with the conductor. Honor host trust and permissions, and keep commits, pushes, deployments and production changes within the user's authorization.

## Monitor, escalate and verify

Track state, elapsed time, report, intended and observed model and effort, and token usage where the harness reports it. Label unknown usage or allowance as unavailable. Provider cost estimates and subscription charges are separate. For Pi, check structured completion and final assistant errors alongside process exit. Use the [session and event recipes](references/session-events.md) for exact resume, forks, context compaction and usage. Keep automatic compaction active and compact manually only at safe idle checkpoints.

Report rate limits, shared quota exhaustion, provider errors, permission failures, timeouts and insufficient results with evidence. Confirm process state and inspect partial writes before retrying. Respect a reported retry window, and avoid cycling through models that share an exhausted allowance. The conductor can retry, narrow the brief, change effort, select another eligible model or take over. Record the decision as a new attempt. Stop using a session if its effective model differs from the intended choice.

Treat a missing exit marker as unknown. Check Rex or RPC state before declaring a timeout or retrying. Require a report with done/partial/blocked status, conclusions, file and line evidence, changes, tests and blockers. Independently inspect the result, resolve conflicts and run integration checks. Preserve the panes for inspection and interrupt only your own cancelled or runaway jobs by explicit block ID.
