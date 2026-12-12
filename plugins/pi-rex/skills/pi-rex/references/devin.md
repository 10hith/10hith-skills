# Devin subagents

Use this when the user asks for Devin subagents, Devin workers or Devin models. Devin models are reached through Pi's `devin-cli` provider. It is a local Pi extension (`~/.pi/agent/extensions/devin-cli.ts`) that runs `devin acp` for each turn. The Devin CLI handles its own login and billing. Launch, monitor and collect these workers like any finite Pi worker (`scripts/run_worker.sh`, `exit` file, reports); only the points below differ.

## Preflight

Run these on the worker host before dispatching:

```sh
devin auth status                 # must say "Logged in"; never log in or out on the user's behalf
pi --list-models devin            # the devin-cli models actually installed
```

If `devin-cli` is missing from the list, the extension is not installed on that host. Report it and do not substitute another provider unless the user agrees.

## Models and effort

Pick the model with `--model devin-cli/<model>` and the effort with `--thinking <level>`. The bridge turns these into Devin's model UID `<model>-<effort>`, for example `--model devin-cli/claude-opus-5-5 --thinking high` runs `claude-opus-5-5-high`.

| Pi model (`devin-cli/...`) | Devin family | `--thinking` levels |
| --- | --- | --- |
| `gpt-6-3-astra` | GPT-6.3 Astra | low, medium, high, xhigh, max |
| `gpt-6-2-sol` | GPT-6.2 Sol | low, medium, high, xhigh, max |
| `gpt-6-luna` | GPT-6 Luna | off (Devin "No Thinking"), low, medium, high, xhigh, max |
| `gemini-4-neon` | Gemini 4 Neon | low, medium, high, xhigh |
| `claude-opus-5-5` | Claude Opus 5.5 | low, medium, high, xhigh, max |
| `claude-sonnet-5-5` | Claude Sonnet 5.5 | low, medium, high, xhigh, max |
| `claude-haiku-5-5` | Claude Haiku 5.5 | low, medium, high, xhigh, max |
| `swe-2-1` | SWE-2.1 | low, medium, high, xhigh, max |

- Use the bare family ID from the table and put the effort in `--thinking`. An ID like `devin-cli/claude-opus-5-5-high` is not a listed model, so the bridge refuses it (exit 1) without calling Devin, and its error gives the corrected flags (see Failures). A short name that matches exactly one model (such as `opus`) is resolved by Pi and works, but write the full ID so the record is unambiguous.
- Pi clamps an unsupported level to the nearest one it supports (`gemini-4-neon` with `max` runs `xhigh`; `minimal` runs `low`). Pass a level the model supports so the effort you record is the one that ran.
- Without `--thinking`, the worker uses Pi's default thinking level. Set it explicitly for every Devin worker.
- Treat the table as a snapshot. `pi --list-models devin` is authoritative. Fast, priority and lightning variants are not exposed.
- Pi shows zero cost for these models. Devin bills the user's account (`devin models` lists the rates), so keep the number of workers and the effort levels to what the user asked for.

## Kickoff

Set `PI_DEVIN_DEBUG=1` so that the bridge writes `[devin-cli] --model <uid>` to stderr on every turn. `run_worker.sh` saves this in `$run_dir/stderr.txt`, where it shows which model and effort actually ran.

```sh
# One Devin worker. Set anchor, workdir, task_id, model, effort, run_dir, prompt_file, skill_dir first.
rex split -b "$anchor" --split=right --focus=false --keep-open --json \
  --cwd "$workdir" --label "$task_id" -- \
  env PI_DEVIN_DEBUG=1 sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
  pi --model "devin-cli/$model" --thinking "$effort" --session-id "$task_id" --print \
    "@$prompt_file" "Complete the assignment in the attached brief."
```

To compare models, start one worker per `model:effort` pair, each with its own `task_id` and `run_dir`. Launch all of them without `--wait`, then wait on each `exit` file:

```sh
for pair in claude-opus-5-5:high gpt-6-3-astra:high gemini-4-neon:xhigh; do
  model=${pair%%:*}; effort=${pair##*:}; task_id="devin-$model-$effort"
  run_dir="$run_root/$task_id"
  rex split -b "$anchor" --split=right --focus=false --keep-open --json \
    --cwd "$workdir" --label "$task_id" -- \
    env PI_DEVIN_DEBUG=1 sh "$skill_dir/scripts/run_worker.sh" "$task_id" "$run_dir" -- \
    pi --model "devin-cli/$model" --thinking "$effort" --session-id "$task_id" --print \
      "@$prompt_file" "Complete the assignment in the attached brief."
done
```

Afterwards, check each `$run_dir/stderr.txt`. The `[devin-cli] --model` line must show the UID you intended, and the `exit` file must contain 0. Bridge failures appear there as an `Error:` line that names the corrective action (see Failures).

```sh
for d in "$run_root"/devin-*; do
  printf '%s exit=%s %s\n' "${d##*/}" "$(cat "$d/exit" 2>/dev/null || echo pending)" \
    "$(grep -h -e '\[devin-cli\] --model' -e '^Error:' "$d/stderr.txt" | sort -u | tr '\n' ' ')"
done
```

## What a Devin worker can and cannot do

The bridge passes text only. Pi's tools and Code Mode are never offered to the Devin model, so leave out `--tools +codemode`: it has no effect here. Images are dropped.

Devin runs its own agent in an empty temporary directory, and its own tools behave as follows:

- **Allowed without asking:** reading files by absolute path and read-only shell commands (seen with `echo`). Assume it can read anything the user's account can read.
- **Refused:** anything that needs a permission request, including file writes and commands that change state (seen with `touch`). The bridge declines every permission request.

So Devin workers suit analysis, review, planning, drafting and comparing models:

- Put the brief and the relevant code or diffs into the prompt with `@file` attachments, or give absolute paths for it to read. It does not start in the project directory.
- Ask for proposed changes as patches or text in the final reply. The conductor or a regular Pi worker applies them.
- Do not give it secrets, and do not point it at credential files.

## Limits

- **120-second limit per turn.** The bridge fails a turn after 120 s (`Devin CLI timed out.`), so split large assignments into smaller briefs. Higher effort levels take longer.
- **No live progress.** Text arrives only when Devin replies, and with `--print`, `stdout.txt` stays empty until the end.
- **Each turn starts afresh.** Every turn starts a new Devin process and resends the transcript as text, so there is no prompt caching and long sessions get slow. `--session-id` follow-ups work, but keep them short.

## Failures

Every bridge error exits non-zero, and its `Error:` line in `stderr.txt` says what to do next. Follow that instruction. Summary:

| `Error:` line starts with | Meaning | Action |
| --- | --- | --- |
| `devin-cli: unknown model "<id>"; nothing was sent to Devin.` | The ID is not one of the bridge's models. Pi's `Warning: Model ... not found` line comes before it. Nothing ran and nothing was billed | Relaunch with the `Retry with:` flags the error gives (for example `--model devin-cli/claude-opus-5-5 --thinking high`). If it says there is no close match, the requested model is not available, so tell the user |
| `Devin ACP: Your weekly usage quota has been exhausted ... [devin-cli: account quota error ...]` | The user's Devin quota is used up. All paid models share it | Do not retry, and do not try other paid models. Switch to the free `devin-cli/swe-2-1` only if the user agrees; otherwise stop and report |
| `Devin ACP: ... [devin-cli: Devin rejected model ...]` | Devin no longer offers that model UID | Check `devin models`; report that the bridge's model list needs updating |
| `Devin CLI timed out after 120 s` | The turn hit the 120 s limit | Split the brief into smaller tasks, or lower `--thinking` |
| `Devin CLI exited before replying.` | Devin is not logged in, or crashed | Run `devin auth status`. If it is not logged in, ask the user to run `devin auth login`; otherwise retry once |
| `Devin stopped: <reason>` | Devin ended the turn abnormally | `refusal`: rephrase the brief or use another model. `cancelled`: retry once. Anything else: report it |
| No `[devin-cli] --model` line | `PI_DEVIN_DEBUG` was not set, or another provider ran | Check the command line |

A zero exit status does not prove the brief was completed. Read the report.
