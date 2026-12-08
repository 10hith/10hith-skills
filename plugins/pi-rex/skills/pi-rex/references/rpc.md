# RPC workers

Read the [Pi RPC protocol](https://docs.pi.dev/latest/rpc) and [command reference](https://docs.pi.dev/latest/rpc-commands) for version-specific details. RPC is a persistent JSONL stdin/stdout process, not a TUI. Use a separate client/transport per worker. The bundled Python standard-library transport is a minimal local adapter, not a scheduler or an HTTP server.

## Start and address a worker

Use a private parent directory visible to both conductor and Rex worker (same host/shared filesystem). Set run_dir to a unique **nonexistent** child path. Set helper to the absolute path of this skill's scripts/rpc_pane.py on that host.

```sh
rex split -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  python3 "$helper" run "$run_dir" -- \
  --model "$provider/$model" --tools +codemode --session-id "$task_id"
```

Save returned block ID. Wait for run_dir/ready, or inspect exit and stderr.log if startup fails. The ready marker means the adapter started Pi, not that Pi accepted commands; perform a get_state handshake and confirm the returned model and session before submitting work. If the host is remote, place the helper and exchange files on that host using authorized access; do not assume paths are shared.

Send JSON commands as single objects, using stdin or a quoted argument. Each command gets a unique ID if absent; save the printed ID and locate the matching response in events.jsonl. Submit sequentially when commands depend on previous results. The adapter queues files in timestamp order and forwards their bytes to Pi stdin; stdout is preserved unchanged. It does not render Pi's full TUI.

```sh
python3 "$helper" send "$run_dir" '{"type":"get_state"}'
python3 "$helper" send "$run_dir" '{"type":"get_available_models"}'
jq -n --arg task "$prompt" '{type:"prompt",message:$task}' |
  python3 "$helper" send "$run_dir"
```

Inspect the event stream with tail or jq; avoid printing raw tool arguments/results unnecessarily. The last line may be incomplete during a write. Use a bounded wait for responses and inspect exit/stderr on failure. A missing response is unknown, not permission to replay a mutating command. On clean shutdown the adapter records exit; if it is killed the marker can be absent.

## Control commands

Send the appropriate objects through the adapter:

| Intent | RPC object (illustrative values) |
| --- | --- |
| Inspect state | `{"type":"get_state"}` |
| Switch model while idle | `{"type":"set_model","provider":"configured-provider","modelId":"configured-model"}` |
| Change direction mid-run | `{"type":"steer","message":"Prioritize the failing test; keep scope unchanged."}` |
| Queue next assignment | `{"type":"follow_up","message":"After completion, summarize the tests."}` |
| Compact while idle | `{"type":"compact","customInstructions":"Retain decisions, constraints, files and unresolved work."}` |
| Usage/context | `{"type":"get_session_stats"}` |
| Cancel queued work | `{"type":"clear_queue"}` |
| Interrupt active work | `{"type":"abort"}` |

Steering arrives at a safe turn boundary; follow-up waits until active work and steering are exhausted. A response acknowledging either queue command does not mean the task ran. Use prompt for an idle worker. For cancellation, clear the queue before abort and verify both responses. Abort alone can leave queued work running.

Check success/error of matching response IDs; prompt acceptance is not task completion. Watch agent_settled, inspect get_state for streaming/compaction/pending messages, and check final assistant output and acceptance tests. Handle extension UI requests explicitly using the documented response schema; do not auto-approve unknown requests. No RPC commands should be supplied as positional prompt arguments.

## Shutdown

After the final assignment has settled and no commands remain outstanding, create run_dir/shutdown (e.g. touch "$run_dir/shutdown"). This closes Pi stdin and waits for orderly exit. Check exit and stderr. Do not reuse a run directory; start a new one and resume the same Pi session ID if needed. Preserve logs until collected, and keep permissions private. The transport has no network listener and no automatic retries.
