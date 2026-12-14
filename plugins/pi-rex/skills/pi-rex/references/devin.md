# Devin workers

Devin may serve Claude, GPT and Devin-native models. Use native Devin for workspace edits and tests that write files. The optional Pi `devin-cli` bridge (native Devin over ACP) suits compatible read-only briefs.

## Preflight

- Check `devin --version`, `devin auth status` and `devin models list --format json` on the worker host. The catalog gives family labels and slugs, variant UIDs, context/output limits and cost tiers. A family name does not prove a variant fits the authorized billing. Ordinary, lightning and priority variants are priced differently, so select the variant explicitly with its exact UID.
- Choose family and effort from the routing catalog and live variants. If the effective selection cannot be established, start without the brief and confirm it in the model picker.
- Fallback: if the build supports `DEVIN_REFUSAL_FALLBACK`, omit fallback options and unset it for the worker, bridge launches included. If a configured fallback still makes the model ambiguous, stop. Leave user config unchanged.

## Read-only via Pi bridge

Run `pi --list-models devin-cli` and compare exact pairs. Intersect Pi's models and thinking levels with Devin's live variants, using the tighter context/output limits. The bridge maps a bare family to a Devin UID through the effort mapping; inspect it first. Pass the family to `--model` and the effort to `--thinking`. If the extension is missing or stale, use native Devin.

The bridge runs each turn in a blank temp directory and forwards text only. Give absolute paths or attach the text. It declines permission requests and exposes no Pi tools, Code Mode or images, so edits and side-effecting tests use the native route. Turns cap at 120 s and follow-ups replay the transcript, so keep work bounded. Check the installed version before assuming partial messages or usage.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  env -u DEVIN_REFUSAL_FALLBACK PI_DEVIN_DEBUG=1 \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  pi --model "devin-cli/$model" --thinking "$effort" --session-id "$task_id" \
    --mode json "@$prompt_file" "Complete the assignment in the attached brief."
```

`PI_DEVIN_DEBUG=1` logs the UID passed to Devin in `stderr.txt`: evidence of the launch argument. Confirm the resolved model from session events where exposed, and check JSON settlement and final assistant errors. Zero estimated cost in Pi does not prove Devin billing.

## Workspace edits via native Devin

Take the exact UID for the family and effort from the live catalog; effort is encoded in the variant, so there is no thinking flag. Use the real project cwd and respect workspace trust. Use `accept-edits` only when the assignment authorizes edits.

```sh
rex split -s "$rex_session" -b "$anchor" --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  env -u DEVIN_REFUSAL_FALLBACK \
  sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  devin --process-model in-process --respect-workspace-trust=true \
    --permission-mode "$permission_mode" --model "$variant_uid" \
    --prompt-file "$prompt_file" --print
```

Record the requested UID even if print mode does not confirm it. Inspect real diffs and test results. Resume with `--resume` and the captured session ID. Pi RPC applies only to Pi sessions.

## Failures

Hand the failure and partial changes to the conductor. After a rejected model, refresh both catalogs when using the bridge. A timeout may call for a smaller brief or different effort. Exhausting a shared paid allowance blocks the other variants on it; a verified free variant may still qualify. Stay within the provider policy in [SKILL.md](../SKILL.md).

[Devin CLI](https://docs.devin.ai/work-with-devin/devin-cli)
