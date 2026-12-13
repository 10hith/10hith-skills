# JSON events and sessions

## Finite structured jobs

Open a Rex pane using the worker launch recipe in workers.md; replace its Pi command with:
```sh
pi --mode json --model "$provider/$model" --thinking "$effort" --tools +codemode \
  --session-id "$task_id" "@$prompt_file" "Complete the assignment in the attached brief."
```
Retain the [finite worker wrapper](workers.md), which writes the JSONL stream to `stdout.txt` and keeps stderr separate. Omit effort for a model without effort control and omit Code Mode for the Devin bridge. Use RPC when live control is needed.

Monitor a snapshot (last line may be incomplete while the process is writing):
```sh
jq -Rrc 'fromjson? | select(.type == "agent_settled" or .type == "tool_execution_end" or .type == "agent_end") | {type,toolName,isError,aborted,willRetry}' "$run_dir/stdout.txt"
```
Retrieve authoritative assistant messages using `message_end`. Read each assistant message's provider, model, usage and `stopReason` or `errorMessage` where present. Distinguish usage reported by the model from unavailable values and provider estimates. Correlate tool execution with `toolCallId`. A failed tool call may be recovered later. Use `agent_settled` as the session-level settlement event on supported versions, or the installed version's documented completion signal. Verify the final assistant state, process exit (for finite jobs), report and acceptance criteria. Do not log sensitive tool output to shared locations. Reference: [JSON event stream](https://docs.pi.dev/latest/json).

## Fork and resume

Use a settled parent session file or exact ID (prefer an absolute file when working across directories). Give each fork a fresh child ID, explicit model and effort, correct cwd and isolated file ownership. Run each with Rex without waiting for the others.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$child_workdir" --label "$child_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$child_id" "$child_run_dir" -- \
  pi --fork "$parent_session_file" --session-id "$child_id" \
    --model "$provider/$model" --thinking "$effort" --tools +codemode --print \
    "@$prompt_file" "Complete the assignment in the attached brief."
```

For RPC, pass the same fork/model/session flags to rpc_pane.py run and send the assignment via prompt. Do not combine --fork with --session, --continue, --resume or --no-session. A fork branches conversation history, not files, subprocesses or external state; explicitly tell the worker what changed in its filesystem and do not replay side effects from inherited context. Avoid inheriting sensitive context into workers with different authorization.

Resume a completed worker with `--session-id` and its original cwd/session directory. Explicitly pass the selected model and effort again and confirm both, using a prompt-free RPC handshake if there is any ambiguity. Never attach two processes to the same live session ID. Save task status and artifacts separately from Pi conversation state.

## Compaction

Leave automatic compaction active unless a task explicitly requires otherwise. Inspect contextUsage from get_session_stats in RPC. When approaching available context or after a completed stage, checkpoint findings to a report, wait until idle and send compact with preservation instructions. Read the returned summary and confirm it retains acceptance criteria, file paths, test results, decisions, blockers and outstanding steps; reintroduce missing constraints. Compaction consumes model tokens and does not free disk or undo changes. In interactive mode submit /compact with instructions at idle; a finite JSON worker can be resumed interactively or via RPC for manual compaction.
