# Native Claude Code workers

Use the native CLI when the user names Claude, or when it is an eligible subscription alternative for an unspecified provider. Run `claude --version`, `claude --help` and `claude auth status --json` in the intended launch environment. Inspect only non-secret status fields such as `loggedIn`, `authMethod`, `apiProvider` and `subscriptionType` when supported. Confirm a first-party Claude subscription. Check for an effective API-key, token, gateway, third-party provider, or settings override before sending work. A stored Claude login alone is insufficient for headless billing verification. Omit credential overrides from the worker process if needed and recheck in that environment.

Use the account's `/model` picker or verified configured catalog and current model documentation. Select the exact available model and an effort it supports. Choose and record the effort separately from the ID. Check for an inherited `CLAUDE_CODE_EFFORT_LEVEL` or a managed effort cap that takes precedence over the launch flag. Verify model and effort in the interactive UI before sending a brief when the launch environment cannot establish them reliably. Use the native permission and trust flow. For headless work, verify that the workspace and its settings are appropriate before launch because print mode can skip the interactive workspace trust dialog.

Check effective `fallbackModel` configuration, including managed settings. Omit `--fallback-model`, which enables an availability fallback chain. Set `switchModelsOnFlag` to false for the worker process where supported so an unattended model refusal is surfaced as a failure. Confirm that no fallback chain is effective. If launch flags or settings cannot establish a pinned route, surface the blocker. Avoid plan-mode model-switching aliases when pinning one model.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  sh -c 'brief=$1; shift; exec "$@" < "$brief"' sh "$prompt_file" \
  claude --print --output-format stream-json --verbose \
    --model "$model" --effort "$effort" --settings '{"switchModelsOnFlag":false}'
```

Use `--effort` only for a supported model and version. Print mode uses stdin for the brief in this example. Keep permissions scoped to the task. Check the stream's initialization and assistant messages for the model and reported effort where available. Collect the final result event, errors, usage and session ID alongside the wrapper exit record. The result's cost estimate alone does not prove subscription billing. For follow-up, use `--resume "$session_id"` with the same cwd and explicit model/effort. Use native session features for Claude and [Pi RPC](rpc.md) for Pi.

[Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference) · [Authentication](https://code.claude.com/docs/en/authentication) · [Model and effort configuration](https://code.claude.com/docs/en/model-config)
