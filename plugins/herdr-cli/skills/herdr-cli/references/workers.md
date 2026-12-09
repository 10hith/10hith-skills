# Coordinating workers in Herdr

## Assign the work

- Give each worker a result you can verify. Parallelize independent research, implementation, or review within the user's budget and provider limits. For example, give one worker the implementation and another a read-only review of requirements and existing tests. Hold review of the resulting diff until the implementation is ready.
- Include the exact assignment, working directory, relevant project instructions, permitted files and actions, acceptance checks, and expected report. Tell read-only workers to leave files unchanged. Give concurrent writers disjoint files or separate requested worktrees. Coordinate shared lockfiles, migrations, and integration centrally. A pane shares its host's filesystem and permissions.
- Use the requested agent kind and model. Inspect `herdr agent start --help` for supported kinds and the agent's own CLI for model, tool, and session flags. Place native flags after `--`. Use configured providers and credentials and keep settings per invocation. If a required kind, model, or capability is unavailable, report the blocker for that worker and continue independent assignments. Keep secrets out of prompts and logs. Worker briefs inherit the task's authorization. Further delegation, commits, pushes, and deployment require user authorization.

## Create and start workers

From inside Herdr, resolve the intended workspace, anchor, and cwd before creating one pane per worker. Inspect geometry with `herdr pane layout --current` for the calling pane. Alternate split directions or select another explicit anchor when repeated splits would make panes hard to read. Use a different cwd or new tab when the user requests that layout. For a new tab use `herdr tab create --workspace "$workspace_id" --cwd "$workdir" --label "$task_label" --no-focus` and take the worker pane ID from `.result.root_pane.pane_id`.

Example for two local Codex workers in the caller's tab. Choose the actual agent kind, paths, names, and directions for the assignment. Keep each returned ID before continuing. These examples use `jq` to extract IDs, which can also be read from the JSON directly.

```sh
impl_pane=$(herdr pane split --current --direction right --cwd "$PWD" --no-focus |
  jq -er '.result.pane.pane_id')
# Check the command succeeded and the new pane shows its shell prompt.
herdr pane read "$impl_pane" --source visible
herdr agent start implementer --kind codex --pane "$impl_pane"

review_pane=$(herdr pane split --current --direction down --cwd "$PWD" --no-focus |
  jq -er '.result.pane.pane_id')
# Check this pane is ready before starting its worker.
herdr pane read "$review_pane" --source visible
herdr agent start requirements-review --kind codex --pane "$review_pane"
```

Check `herdr agent list` for existing names before launch. Use unique live names matching `[a-z][a-z0-9_-]{0,31}`. Agent targets accept these names or the pane IDs returned by Herdr. When targeting a named session or saved machine, use the same CLI prefix throughout and resolve the anchor on that server. Use `--pane "$anchor_id"` when splitting there instead of using the caller's local `--current`.

`agent start` waits for interactive readiness. If startup times out or reports `agent_not_ready`, inspect the assigned pane and agent state before retrying. A blocked startup can leave the name and agent live. Leave approvals and repository trust decisions with the user unless they have specifically authorized the action.

## Dispatch and follow progress

Record the task, pane ID, live name, cwd, kind, requested model, and any exact session ID or report path. Dispatch independent workers before waiting for any worker's result. Prefer separate concurrent tool calls using bounded `agent prompt --wait` commands so each worker's submission is tracked from the moment it is sent. For example, run these two commands independently with the respective full briefs:

```sh
herdr agent prompt implementer "$implementation_brief" --wait --timeout 60000
herdr agent prompt requirements-review "$review_brief" --wait --timeout 60000
```

If your tool can submit only sequentially, omit `--wait` for dispatch and then check each agent for activity or a fresh response. A successful submission means Herdr delivered input. A standalone `agent wait` can match a state already present, so check for work beginning or for new task-specific output before counting a settled state as progress.

```sh
herdr agent get implementer
herdr agent read implementer --source recent-unwrapped --lines 120
herdr agent wait implementer --timeout 60000
```

For longer jobs, repeat bounded checks and inspect output when state is `blocked`, `unknown`, or a call times out or stalls. `agent prompt --wait` waits for lifecycle state, so confirm a fresh response to your assignment. Check for partial work and active processes before retrying. For a follow-up, verify the intended agent is in the foreground and ready for input. To resume an exited agent, use its own CLI's exact session selector in the original cwd if available. A Herdr pane ID identifies a terminal, and live agent names disappear when the agent exits.

For a finite non-interactive worker, use `herdr pane run "$pane_id" "$command"` once the shell is ready. Build the command using the worker CLI's documented flags and shell-quote every dynamic argument. For longer commands, prefer a short invocation of a task-specific script or prompt file on the worker host when the CLI supports it. Keep the command visible to the user through output or progress, and capture a run-specific exit status when the shell returns. If using `pane wait-output`, match a unique completion marker and verify the exit result and artifacts. The pane shell can stay open after the worker process exits.

## Collect and integrate

Ask for a concise final report with completion status, findings or changes, source links or file references, validation performed, and blockers. Start with the terminal response. If scrollback cannot recover it, ask for a short Markdown report in a temporary directory accessible on the worker's host and verify that you can read the cited file.

Inspect the actual diff or evidence, check the worker's validation, resolve conflicts, and run the relevant integration checks before reporting a combined result. Include pane IDs and any pending work so the user can inspect them. Leave the worker panes open for inspection unless the user requests cleanup. If authorized to cancel, confirm the target still runs the assigned work before interrupting it.
