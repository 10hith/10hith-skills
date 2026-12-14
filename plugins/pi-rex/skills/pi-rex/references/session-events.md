# JSON events and sessions

## Finite structured jobs

Use the finite launch recipe in [workers.md](workers.md), replacing its Pi command with the following. Omit effort for models without it and Code Mode for the Devin bridge. The wrapper writes the JSONL to `stdout.txt` and stderr separately. Use [RPC](rpc.md) for live control.

```sh
pi --mode json --model "$provider/$model" --thinking "$effort" --tools +codemode \
  --session-id "$task_id" "@$prompt_file" "Complete the assignment in the attached brief."
```

Snapshot monitor (the last line may be incomplete mid-write):

```sh
jq -Rrc 'fromjson? | select(.type == "agent_settled" or .type == "tool_execution_end" or .type == "agent_end") | {type,toolName,isError,aborted,willRetry}' "$run_dir/stdout.txt"
```

`message_end` carries the authoritative assistant messages: provider, model, usage, and `stopReason` or `errorMessage`. Separate model-reported usage from provider estimates and unavailable values. Match tool results by `toolCallId`; a failed tool call may be recovered later. Treat `agent_settled` (or the installed version's documented signal) as session settlement, then check the final assistant state, process exit, report and acceptance criteria. Keep sensitive tool output out of shared locations. [JSON event stream](https://docs.pi.dev/latest/json)

## Fork and resume

Fork from a settled parent session, preferably by absolute file path. Give each fork a fresh ID, explicit model and effort, the right cwd and disjoint file ownership, and launch each without waiting.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$child_workdir" --label "$child_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$child_id" "$child_run_dir" -- \
  pi --fork "$parent_session_file" --session-id "$child_id" \
    --model "$provider/$model" --thinking "$effort" --tools +codemode --print \
    "@$prompt_file" "Complete the assignment in the attached brief."
```

For RPC, pass the same flags to `rpc_pane.py run` and send the assignment as a prompt. Never combine `--fork` with `--session`, `--continue`, `--resume` or `--no-session`. A fork copies conversation history only, not files or external state, so tell it what changed on disk and do not replay inherited side effects. Do not pass sensitive context to workers with different authorization.

Resume a finished worker with its `--session-id` and original cwd, re-passing and confirming model and effort (use a prompt-free RPC handshake if unsure). Never attach two processes to one live session. Keep task status and artifacts apart from conversation state.

## Compaction

Leave automatic compaction on. In RPC, watch `contextUsage` from `get_session_stats`. Near the limit, or after a finished stage, save findings to a report, wait for idle and send `compact` with preservation instructions. Check the summary keeps acceptance criteria, paths, test results, decisions, blockers and next steps, and restore anything missing. Compaction uses model tokens and does not undo changes. Interactively, submit `/compact` at idle. A finished JSON worker can be resumed interactively or over RPC to compact.
