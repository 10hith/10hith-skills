# RPC workers

See the [Pi RPC protocol](https://docs.pi.dev/latest/rpc) and [commands](https://docs.pi.dev/latest/rpc-commands). RPC is a persistent JSONL stdin/stdout process, not a TUI. Use one client per worker. `scripts/rpc_pane.py` is a minimal local stdlib adapter, with no scheduler, listener or retries.

## Start

Use a private parent directory visible to conductor and worker (same host or shared filesystem). Set `run_dir` to a unique **nonexistent** child path and `helper` to the absolute path of `scripts/rpc_pane.py` on that host.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  python3 "$helper" run "$run_dir" -- \
  --model "$provider/$model" --thinking "$effort" --tools +codemode --session-id "$task_id"
```

Apply [model-selection.md](model-selection.md). Omit `--thinking` for models without effort control and `+codemode` for the Devin bridge. Save the block ID. Wait for `run_dir/ready` (it means Pi started); if startup fails, read `exit` and `stderr.log`. Before submitting work, check that the `get_state` response shows the intended provider, model, thinking level and session. Do the same after resume or fork.

## Send commands

Send one JSON object per call. Each gets a unique ID if absent; find the matching response in `events.jsonl`. Commands queue in timestamp order and go to Pi's stdin; stdout is kept unchanged. Send sequentially when commands depend on earlier results.

```sh
python3 "$helper" send "$run_dir" '{"type":"get_state"}'
jq -n --arg task "$prompt" '{type:"prompt",message:$task}' | python3 "$helper" send "$run_dir"
```

Wait for matching responses with a bounded wait, and inspect `exit` and stderr on failure. A missing response is unknown; never replay a mutating command. The last line of the stream may be incomplete while it is written. Avoid printing raw tool arguments and results. An inventory-only session (`get_available_models`) can shut down without a prompt.

| Intent | Object |
| --- | --- |
| State | `{"type":"get_state"}` |
| Switch model (idle) | `{"type":"set_model","provider":"...","modelId":"..."}` |
| Set effort (idle) | `{"type":"set_thinking_level","level":"medium"}` |
| Steer mid-run | `{"type":"steer","message":"..."}` |
| Queue next | `{"type":"follow_up","message":"..."}` |
| Compact (idle) | `{"type":"compact","customInstructions":"Retain decisions, constraints, files and unresolved work."}` |
| Usage and context | `{"type":"get_session_stats"}` |
| Clear queue | `{"type":"clear_queue"}` |
| Interrupt | `{"type":"abort"}` |

Steering lands at a safe turn boundary; follow-ups wait until work and steering are done. An acknowledgement does not mean the task ran. To cancel, send `clear_queue` then `abort` and verify both, since abort alone can leave queued work running.

A successful prompt response is acceptance, not completion. Watch `agent_settled`, check `get_state` for streaming, compaction or pending messages, then check final assistant output and acceptance tests. Answer extension UI requests explicitly with the documented schema, and never auto-approve unknown ones. Never pass RPC commands as positional prompt arguments.

Only the conductor changes model or effort: wait for idle and an empty queue, send `set_model`, then `set_thinking_level`, verify each response, and re-read `get_state` to catch clamping or substitution. `get_session_stats` counts can be cumulative, so diff snapshots for per-attempt usage.

## Shutdown

Once the last assignment has settled and nothing is outstanding, `touch "$run_dir/shutdown"`. This closes stdin and waits for an orderly exit; check `exit` and stderr. A killed adapter may leave no exit marker. Never reuse a run directory; start a new one and resume the same session ID. Keep logs private until collected.
