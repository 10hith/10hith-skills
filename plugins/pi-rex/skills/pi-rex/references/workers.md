# Pi worker recipes

## Model and tools

- Pass the exact `--model "$provider/$model"` from the live inventory and a supported `--thinking "$effort"`; omit the flag for models without reasoning control. See [model-selection.md](model-selection.md).
- Confirm the pair in the same cwd and resources just before sending the brief. If extensions could substitute a model and you cannot rule that out, start without the brief and check [RPC state](rpc.md) or the picker. Use exact IDs, never fuzzy aliases or auto-routing models, and keep fallback or model-switching extensions out of the worker.
- `--tools +codemode` keeps configured tools and adds Code Mode (a plain allowlist replaces the defaults). Code Mode runs JavaScript to orchestrate tools; it is not another model. Batch independent inspections with `Promise.allSettled`, filter large results before returning them, discover tools instead of assuming them, and never write one file concurrently.
- Read-only tasks: restrict tools (for example `read,grep,find,ls,codemode`) and account for MCP and custom tools separately. This is not an OS security boundary.

## Finite jobs

Use a unique run directory visible to both conductor and worker host, private permissions, and a prompt file written before dispatch. Use a fresh session ID per worker and record it. The task ID must start and end with an alphanumeric character.

```sh
# Set rex_session, anchor, workdir, task_id, provider, model, effort,
# run_dir (unique per attempt; the wrapper creates it), prompt_file, skill_dir.
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  pi --model "$provider/$model" --thinking "$effort" --tools +codemode --session-id "$task_id" --print \
    "@$prompt_file" "Complete the assignment in the attached brief."
```

`run_worker.sh` writes `stdout.txt`, `stderr.txt` and an atomic `exit` file, and shows RUNNING/DONE/FAILED in the pane. Poll `exit` within the time limit; if absent at the deadline, check whether the worker is still active before relaunching.

`--print` writes its reply only at completion. For live events use `--mode json` instead, keep the JSONL untouched, stderr separate, and parse the event schema ([session-events.md](session-events.md)). A missing exit file is unknown, not success, and a zero exit does not prove the task succeeded. On a remote host, use authorized Rex file copying or a shared path.

Follow up with the same `--session-id` and original cwd, re-verifying model and effort. Avoid `--continue` where workers run concurrently (it picks the latest session). Never open one live session twice. For disposable tasks use `--no-session`.

## Interactive workers

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --json --cwd "$workdir" \
  --label "$task_id" -- pi --model "$provider/$model" --thinking "$effort" --tools +codemode
rex capture -s "$rex_session" -b "$block" --trim
rex send -s "$rex_session" --submit -b "$block" "$prompt"
```

Confirm model, effort and trust state before sending the brief, and resolve trust prompts only with authorization. Check the pane is still in Pi before each prompt. To change model, wait for idle, use `/model` or `/thinking`, confirm the exact pair, and do not save defaults. For deterministic changes, start a new finite run with explicit model and session ID, or use [RPC](rpc.md).

The process stays alive after completion, so `rex wait` is not a completion signal. Require a per-assignment report file or explicit completion message, and check it before sending dependent work. To cancel your own task, use Rex's interrupt for the active program, verify it stopped, and keep partial results.

## References

[Pi CLI](https://docs.pi.dev/latest/cli) · [Code Mode](https://docs.pi.dev/latest/cli#enable-codemode) · [Pi usage](https://github.com/K-Dense-AI/scientific-agent-skills/blob/main/skills/pi-agent/references/usage.md) · [Rex scripting](https://www.superlogical.com/rex/docs/automate/shell-scripting) · `rex __internal skill`
