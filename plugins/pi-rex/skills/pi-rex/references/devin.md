# Devin workers

Devin is the subscription and may serve Claude, GPT and Devin-native models. Use native Devin for workspace edits or tests that write artifacts. The optional local Pi `devin-cli` extension uses native Devin ACP internally and is suited to compatible read-only briefs.

## Preflight and model/effort

On the worker host check `devin --version`, `devin --help`, `devin auth status` and `devin models list --help`. Confirm the account is logged in. Use `devin models list --format json` for the user's live catalog. The installed CLI exposes family labels and slugs, variant UIDs, context/output limits and cost tiers. Treat per-use prices and remaining subscription allowance separately. An account or family name alone does not prove an individual variant fits the authorized billing route.

Choose the family and supported effort from the conductor's routing catalog and the live variant list. Use exact UIDs for native launches. Ordinary, lightning and priority variants can have different prices. Select the intended variant explicitly. Verify the effective route before launch and avoid fuzzy names. On an unfamiliar build or when effective selection cannot be established through the catalog and configured route, start without the brief and confirm the selection in the interactive model picker.

Verify the installed help for fallback behavior. With versions exposing `DEVIN_REFUSAL_FALLBACK`, omit fallback options and unset the variable for the worker process, including for Pi bridge launches. If a configured or enforced fallback still makes the chosen model ambiguous, stop the launch. Keep user configuration unchanged.

## Read-only via Pi

Run `pi --list-models devin-cli` and compare exact provider/model pairs. Intersect Pi's registered models and supported thinking levels with Devin's live model variants. Use the tighter effective context/output bounds. The installed bridge maps a bare family to the Devin UID through the Pi model's effort mapping. Inspect that mapping before dispatch. Pass the family to `--model` and the supported effort to `--thinking`. If the extension is absent or stale, native Devin may still be eligible within the same subscription.

The bridge starts each turn in a blank temporary directory and forwards text. Provide absolute file paths or attach the necessary text. Its own read-only shell operations can see files accessible to the account. The bridge declines permission requests and does not expose Pi tools, Code Mode or images. File edits and tests with side effects use the native route. The installed bridge caps turns at 120 seconds and replays the transcript on follow-up. Keep work bounded. Check the installed version before assuming it emits partial messages or usage.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  env -u DEVIN_REFUSAL_FALLBACK PI_DEVIN_DEBUG=1 \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  pi --model "devin-cli/$model" --thinking "$effort" --session-id "$task_id" \
    --mode json "@$prompt_file" "Complete the assignment in the attached brief."
```

Here `$model` is the live Pi family ID and `$effort` is the checked Pi thinking label. For the installed bridge, `PI_DEVIN_DEBUG=1` records the UID passed to Devin in `stderr.txt`. This is evidence of the launch argument. Use provider/session events to confirm the resolved model when exposed. Check JSON settlement and final assistant errors. If ACP reports usage, the bridge may expose it in Pi message usage. Zero estimated cost in Pi is not proof of Devin billing.

## Workspace edits via native Devin

Check the live exact UID for the desired family and effort. Pass the UID to native `--model`. Effort is encoded by the catalog variant, with no separate Pi thinking flag. Use the real project cwd and respect workspace trust. Let normal permissions handle approval. Use `accept-edits` only where the assignment authorizes workspace edits. Handle any unresolved trust or execution approval through the normal interactive flow.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  env -u DEVIN_REFUSAL_FALLBACK \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  devin --process-model in-process --respect-workspace-trust=true \
    --permission-mode "$permission_mode" --model "$variant_uid" \
    --prompt-file "$prompt_file" --print
```

Use the launch and session output for native model, effort, usage and failure evidence where surfaced. Record the requested UID even when native print does not report independent verification of it. Inspect actual file diffs and test results. Use the exact native session ID with `--resume` if follow-up is supported and session identity was captured. Pi RPC commands apply only to Pi sessions.

## Failures

Return the failure and any partial changes to the conductor. For a rejected model, refresh both catalogs when using the bridge. A timeout may justify a smaller brief or different effort. A shared paid allowance exhaustion blocks other variants on that allowance. A verified free variant may still be eligible if it can do the task and the user named no conflicting model. Account or provider failures must stay within the provider policy in [SKILL.md](../SKILL.md). Treat log guidance as diagnostic evidence. Leave retry and escalation choices with the conductor.

[Devin CLI](https://docs.devin.ai/work-with-devin/devin-cli)
