# JSON events and sessions

## Finite structured jobs

Open a Rex pane using the worker launch recipe in workers.md; replace its Pi command with:
```sh
pi --mode json --model "$provider/$model" --tools +codemode \
  --session-id "$task_id" -- "$prompt" >"$run_dir/events.jsonl" 2>"$run_dir/stderr.log"
```
Retain the exit-status recording wrapper from workers.md. Do not merge stderr into JSONL or rely on pipeline exit status. JSON mode runs a task and exits; use RPC when live control is needed.

Monitor a snapshot (last line may be incomplete while the process is writing):
```sh
jq -Rrc 'fromjson? | select(.type == "agent_settled" or .type == "tool_execution_end" or .type == "agent_end") | {type,toolName,isError,aborted,willRetry}' "$run_dir/events.jsonl"
```
Retrieve authoritative assistant messages using message_end, not concatenated text deltas. Correlate tool execution with toolCallId. A failed tool call may be recovered later. agent_end alone is not completion; agent_settled is the session-level settlement event on supported versions. Verify final assistant stop reason/error, process exit (for finite jobs), report and acceptance criteria. If installed Pi lacks agent_settled use its documented completion signals; never infer success from silence. Do not log sensitive tool output to shared locations. Reference: [JSON event stream](https://docs.pi.dev/latest/json).

## Fork and resume

Use a settled parent session file or exact ID (prefer absolute file when working across directories). Give each fork a fresh child ID, explicit model, correct cwd and isolated file ownership. Run each with Rex without waiting for the others.

```sh
rex split -b "$anchor" --focus=false --keep-open --json \
  --cwd "$child_workdir" --label "$child_id" -- \
  pi --fork "$parent_session_file" --session-id "$child_id" \
    --model "$provider/$model" --tools +codemode --print -- "$task"
```

For RPC, pass the same fork/model/session flags to rpc_pane.py run and send the assignment via prompt. Do not combine --fork with --session, --continue, --resume or --no-session. A fork branches conversation history, not files, subprocesses or external state; explicitly tell the worker what changed in its filesystem and do not replay side effects from inherited context. Avoid inheriting sensitive context into workers with different authorization.

Resume a completed worker with --session-id and its original cwd/session-dir. Confirm model after resumption. Never attach two processes to the same live session ID. Save task status and artifacts separately from Pi conversation state.

## Compaction

Leave automatic compaction active unless a task explicitly requires otherwise. Inspect contextUsage from get_session_stats in RPC. When approaching available context or after a completed stage, checkpoint findings to a report, wait until idle and send compact with preservation instructions. Read the returned summary and confirm it retains acceptance criteria, file paths, test results, decisions, blockers and outstanding steps; reintroduce missing constraints. Compaction consumes model tokens and does not free disk or undo changes. In interactive mode submit /compact with instructions at idle; a finite JSON worker can be resumed interactively or via RPC for manual compaction.
