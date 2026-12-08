# Worker recipes

## Model selection and Code Mode

- `pi --model "$provider/$model" --thinking high` selects a model for this invocation. Set thinking only when requested or appropriate, checking supported levels in current help. `--provider "$provider" --model "$model"` is an alternative.
- Use `--tools +codemode` to retain configured tools; a plain allowlist replaces the defaults. Code Mode runs JavaScript to orchestrate tools, not another model by itself. Encourage batching independent inspections with Promise.allSettled and filtering large tool responses before returning them to the model. Never assume a tool exists: use the tool discovery interface. Avoid concurrent writes to the same file.
- For a read-only task, restrict tools where appropriate (e.g. read,grep,find,ls,codemode), and account for MCP/custom tools separately. Tool selection is not an OS security boundary.

## Finite jobs with reliable completion

Choose a unique run directory visible on the worker host and conductor, outside the project tree if appropriate, with restrictive permissions. Create each task's prompt file before dispatch. Use a fresh session ID per worker; record it, and keep the same cwd for resumption. The report file can be requested in the prompt, but the captured stdout is independently available.

```sh
# Set anchor, workdir, task_id, provider, model, run_dir, prompt_file, skill_dir first.
# run_dir is unique per attempt on the worker host (the wrapper creates it).
rex split -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  pi --model "$provider/$model" --tools +codemode --session-id "$task_id" --print \
    "@$prompt_file" "Complete the assignment in the attached brief."
```

`scripts/run_worker.sh` redirects Pi's stdout/stderr to `$run_dir/stdout.txt` and `stderr.txt`, writes `$run_dir/exit` atomically, and keeps the pane human-readable: a RUNNING banner ("do not close this pane"), an elapsed-time/stdout-size line refreshed every 30 s, then `DONE` or `FAILED (exit N)` with "safe to close this pane", followed by the worker's output and the stderr tail. Never launch a worker with a bare `> log` redirect: the pane stays blank and the user cannot tell whether it may be closed. Wait on the `exit` file with a background loop, for example `until [ -f "$run_dir/exit" ]; do sleep 30; done`.

Use a unique task_id starting and ending with an alphanumeric character. Pi `--print` writes its reply only at completion, so stdout stays empty while it works; choose JSON mode for live events. Use `--mode json` instead of `--print` for machine-readable events; preserve the JSONL untouched and stderr separately. Parse the documented event schema, not terminal text, and check final assistant/API error information as well as the exit status. Missing exit file means completion is unknown (e.g. interruption), not success. A zero exit is not proof the requested task succeeded. On a remote host use authorized Rex file copying or a shared path; don't assume the local filesystem is visible.

For follow-up use the same exact session ID with `--session-id "$task_id"` and the original working directory, selecting the desired model again. Do not use `--continue` in a directory containing concurrent workers, as it chooses the most recent session rather than the intended one. Never open the same live session twice. For disposable tasks use `--no-session` instead and do not promise resumption.

## Interactive workers

```sh
rex split -b "$anchor" --focus=false --json --cwd "$workdir" \
  --label "$task_id" -- pi --model "$provider/$model" --tools +codemode
rex capture -b "$block" --trim
rex send --submit -b "$block" "$prompt"
```

Wait for the initial UI and resolve trust prompts only with applicable authorization. For subsequent prompts verify the pane is still in Pi. To change model within a live session, wait for idle, submit `/model` and interact with the picker using Rex capture and send-key, confirming the exact provider/model shown. Do not save a new default. Use `/thinking` similarly if needed. For deterministic model changes prefer a new finite invocation with explicit model and session ID after the previous invocation exits. For structured live control, Pi RPC offers model selection and prompt commands; use a dedicated protocol client and current RPC docs, not terminal keystrokes into JSONL stdin.

In interactive mode require a per-assignment report file or explicit completion response; the process remains running after completion, so rex wait is not the completion signal. Check readiness and report content before sending dependent tasks. To cancel an owned task use Rex's documented interrupt/escape mechanism for the active program and verify cessation; preserve partial results.

## References

- [Pi CLI](https://docs.pi.dev/latest/cli)
- [Pi Code Mode](https://docs.pi.dev/latest/cli#enable-codemode)
- [Pi usage reference](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/pi-agent/references/usage.md)
- [Rex shell scripting](https://www.superlogical.com/rex/docs/automate/shell-scripting)
- Installed Rex guide: `rex __internal skill`.
