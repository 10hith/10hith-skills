# Worker recipes

## Model selection and Code Mode

- Use the exact `--model "$provider/$model"` selected from the live inventory and the conductor's supported `--thinking "$effort"`. Omit the effort flag for a model with no supported reasoning control. Read [model selection](model-selection.md) for subscription and capability checks.
- Confirm the exact pair in the same cwd and resource configuration immediately before passing the brief. If the version or installed extensions can substitute a model and you cannot establish the selection, start without the brief and check [RPC state](rpc.md) or the interactive picker first. Treat model warnings as actionable. Avoid fuzzy aliases and virtual or automatic routing models. Check version-specific settings for fallback or model-switching extensions and keep such switching out of the worker.
- Use `--tools +codemode` to retain configured tools; a plain allowlist replaces the defaults. Code Mode runs JavaScript to orchestrate tools, not another model by itself. Encourage batching independent inspections with Promise.allSettled and filtering large tool responses before returning them to the model. Never assume a tool exists: use the tool discovery interface. Avoid concurrent writes to the same file.
- For a read-only task, restrict tools where appropriate (e.g. read,grep,find,ls,codemode), and account for MCP/custom tools separately. Tool selection is not an OS security boundary.

## Finite jobs with reliable completion

Choose a unique run directory visible on the worker host and conductor, outside the project tree if appropriate, with restrictive permissions. Create each task's prompt file before dispatch. Use a fresh session ID per worker; record it, and keep the same cwd for resumption. The report file can be requested in the prompt, but the captured stdout is independently available.

```sh
# Set rex_session, anchor, workdir, task_id, provider, model, effort,
# run_dir, prompt_file and skill_dir first.
# run_dir is unique per attempt on the worker host (the wrapper creates it).
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  pi --model "$provider/$model" --thinking "$effort" --tools +codemode --session-id "$task_id" --print \
    "@$prompt_file" "Complete the assignment in the attached brief."
```

`scripts/run_worker.sh` redirects the worker's stdout and stderr to `$run_dir/stdout.txt` and `stderr.txt`. The pane displays a RUNNING banner, elapsed time and output size, then `DONE` or `FAILED (exit N)`, followed by the output and stderr tail. Poll the atomic `exit` file within the assignment's time limit. If it is absent at the deadline, check whether the worker is still active before relaunching.

Use a unique task_id starting and ending with an alphanumeric character. Pi `--print` writes its reply only at completion, so stdout stays empty while it works; choose JSON mode for live events. Use `--mode json` instead of `--print` for machine-readable events; preserve the JSONL untouched and stderr separately. Parse the documented event schema, not terminal text, and check final assistant/API error information as well as the exit status. Missing exit file means completion is unknown (e.g. interruption), not success. A zero exit is not proof the requested task succeeded. On a remote host use authorized Rex file copying or a shared path; don't assume the local filesystem is visible.

For follow-up use the same exact session ID with `--session-id "$task_id"` and the original working directory, selecting and verifying the intended model and effort again. Do not use `--continue` in a directory containing concurrent workers, as it chooses the most recent session rather than the intended one. Never open the same live session twice. For disposable tasks use `--no-session` instead and do not promise resumption.

## Interactive workers

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --json --cwd "$workdir" \
  --label "$task_id" -- pi --model "$provider/$model" --thinking "$effort" --tools +codemode
rex capture -s "$rex_session" -b "$block" --trim
```

After confirming the effective model, effort and trust state, send the brief.

```sh
rex send -s "$rex_session" --submit -b "$block" "$prompt"
```

Wait for the initial UI and resolve trust prompts only with applicable authorization. For subsequent prompts verify the pane is still in Pi. To change model within a live session, wait for idle, submit `/model` and interact with the picker using Rex capture and send-key, confirming the exact provider/model shown. Do not save a new default. Use `/thinking` similarly if needed. For deterministic model changes prefer a new finite invocation with explicit model and session ID after the previous invocation exits. For structured live control, Pi RPC offers model selection and prompt commands; use a dedicated protocol client and current RPC docs, not terminal keystrokes into JSONL stdin.

In interactive mode require a per-assignment report file or explicit completion response; the process remains running after completion, so rex wait is not the completion signal. Check readiness and report content before sending dependent tasks. To cancel an owned task use Rex's documented interrupt/escape mechanism for the active program and verify cessation; preserve partial results.

## References

- [Pi CLI](https://docs.pi.dev/latest/cli)
- [Pi Code Mode](https://docs.pi.dev/latest/cli#enable-codemode)
- [Pi usage reference](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/pi-agent/references/usage.md)
- [Rex shell scripting](https://www.superlogical.com/rex/docs/automate/shell-scripting)
- Installed Rex guide: `rex __internal skill`.
