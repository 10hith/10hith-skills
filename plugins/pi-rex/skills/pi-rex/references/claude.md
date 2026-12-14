# Native Claude Code workers

Use when the user names Claude, or as an eligible subscription alternative.

## Preflight

- Run `claude --version`, `claude --help` and `claude auth status --json` in the launch environment. Read only non-secret fields (`loggedIn`, `authMethod`, `apiProvider`, `subscriptionType`). Require a first-party Claude subscription.
- A stored login is not proof of headless billing. Check for API-key, token, gateway, third-party provider or settings overrides, strip them from the worker process if needed, and recheck there.
- Pick the exact model from the `/model` picker or verified catalog, and a supported effort, recorded separately. An inherited `CLAUDE_CODE_EFFORT_LEVEL` or managed cap can override `--effort`. If model and effort cannot be established from the launch environment, confirm them in the interactive UI before sending the brief.
- Print mode can skip the workspace trust dialog, so check the workspace and its settings first. Keep permissions scoped to the task.
- Pin the route. Omit `--fallback-model`, check effective and managed `fallbackModel`, and set `switchModelsOnFlag` to false so a refusal surfaces as a failure. Avoid plan-mode switching aliases. If no pinned route can be established, report the blocker.

## Launch

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  sh -c 'brief=$1; shift; exec "$@" < "$brief"' sh "$prompt_file" \
  claude --print --output-format stream-json --verbose \
    --model "$model" --effort "$effort" --settings '{"switchModelsOnFlag":false}'
```

Use `--effort` only where the model and version support it. The brief goes in on stdin.

## Verify and follow up

Read model and effort from the stream's init and assistant messages where shown. Collect the result event, errors, usage and session ID with the wrapper exit record. A cost estimate does not prove subscription billing. Follow up with `--resume "$session_id"`, same cwd, explicit model and effort.

[CLI reference](https://code.claude.com/docs/en/cli-reference) · [Authentication](https://code.claude.com/docs/en/authentication) · [Model config](https://code.claude.com/docs/en/model-config)
