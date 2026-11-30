# Maintainer notes for mac-contacts

`PLAN.md` is the specification. `README.md` is the user-facing contract, so keep it in sync with behavior changes.

## Layout

| Path | Owns |
| --- | --- |
| `bin/mac-contacts` | Argument parsing and validation, per-command option rules, host prerequisites, and mapping osascript errors to exit codes. Bash 3.2 compatible, because macOS `/bin/bash` is 3.2. |
| `src/contacts.applescript` | The one query engine and output layer: acquisition (live or fixture), record normalization, phone normalization, matching, sort, projection, dedupe, pagination, and JSON/CSV/text output. |
| `skills/mac-contacts/SKILL.md` | The agent skill every host loads. It runs `../../bin/mac-contacts` relative to its own path. |
| `plugin.json` | The plugin's only manifest (Agent Plugins 1.0.0). Every supported host reads it. Skills load from `skills/` by default, so it has no `skills` field. |
| `install.sh` | Standalone install into `PREFIX/share/mac-contacts` with a symlink at `PREFIX/bin`. |
| `tests/run.sh` | Fixture tests through the public CLI, plus `tests/live-shape.applescript`, which feeds the live-only handlers Apple-event-shaped synthetic lists. |
| `tests/check-package.sh` | Syntax, compile and version checks for this plugin only. The marketplace listing is checked by the repo's `scripts/check.sh`. |

The repo-level conventions (marketplace, install routes, release checklist) are in the root `AGENTS.md`.

When you bump the version, change it in `bin/mac-contacts` (`VERSION=`) and `plugin.json`. `tests/check-package.sh` checks that they match.

## Invariants

- **Read-only.** The AppleScript only reads `id`, `name`, `first name`, `last name`, `organization`, `phones` and `emails` of people, plus `id` and `name` of groups. Never add commands that write to Contacts.
- **Validate before access.** `bin/mac-contacts` rejects bad arguments before it runs osascript. `--help` wins anywhere before `--`. Tests use a stub osascript to check that these paths never run it.
- **Streams.** The engine writes results once at the end through `NSFileHandle`, and `run` returns nothing. On any error stdout stays empty.
- **Error numbers.** The engine raises 9002 (argument), 9003 (permission) and 9004 (unavailable). The wrapper also maps raw -1743 to 3, and -600/-609/-10810/-10814 to 4. Everything else, including -1712 timeouts, maps to 1.
- **One record shape.** Live and fixture acquisition both produce `{id, name, first_name, last_name, organization, phones:[{label,value}], emails:[{label,value}]}`. `enrichRecords` then adds the internal keys `phones_44` and `phone_digits`, which projection drops.
- **Privacy.** Never commit, log or paste real contact data. Fixtures are synthetic: Ofcom drama numbers `07700 900xxx`, `020 7946 0xxx`, `555 01xx`, and `example.*` domains.

## Test seams

These are for tests only. They are documented here and deliberately left out of the README.

- `MAC_CONTACTS_FIXTURE=/path/file.json` replaces live acquisition with a JSON file of the form `{"contacts":[…],"groups":[{"id","name","members":[ids]}]}`. Contacts is not contacted. The AppleScript is still compiled against the Contacts dictionary, but the app is not launched.
- `MAC_CONTACTS_OSASCRIPT=/path/stub` replaces `/usr/bin/osascript`. Use it to check exit-code mapping and that help and argument errors don't reach osascript.

## Checks

```sh
tests/check-package.sh            # bash -n, osacompile, manifest/version consistency
tests/run.sh                      # fixture suite (~25 s)
MAC_CONTACTS_BIN=/installed/bin/mac-contacts tests/run.sh   # test an installed copy
uv run --no-project --with pyyaml python \
  ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/mac-contacts
```

Run the marketplace-level checks and host install checks from the repo root. See the root `AGENTS.md`.

For an agent smoke test, set `MAC_CONTACTS_FIXTURE` so the model only ever sees synthetic data:

```sh
MAC_CONTACTS_FIXTURE=$PWD/tests/fixtures/contacts.json \
  claude -p --plugin-dir "$PWD" --allowedTools "Bash Skill Read" \
  "Who in my Mac contacts has the phone number 07700 900123? Use the mac-contacts skill."
```

Live checks need care. Only run `mac-contacts count` (its output is a single integer), from the host you are verifying. Run it under a timeout, because an unanswered consent prompt blocks for about two minutes. Never run `tccutil` or change privacy settings for the user. Live tests that need known records should use synthetic cards in a separate test account or profile, never the user's own contacts.

## Performance notes

- Live reads use bulk property retrieval: one Apple event per property across `every person`, never a loop over people.
- Objective-C bridge calls cost roughly 0.1 ms each. Per-record or per-field calls turned a 3,000-card run from about 1 s into 5–15 s. Keep per-record work in plain AppleScript: records, code-point scans (`id of text`), and script-object lists. Use Foundation for whole-array work, such as `NSPredicate` filtering, `NSSortDescriptor` sorting, `dictionaryWithValuesForKeys:` projection, `NSOrderedSet` dedupe and JSON serialization.
- `get` uses a native `whose id is` read, `--group` reads only that group's people, and `count` without filters uses `count every person`.
- Native name/organization narrowing (`whose name contains …`) is **not enabled**. Its parity with the engine's matching hasn't been proven against live data across fields, case, diacritics and missing values. Until that is benchmarked and verified on a synthetic test profile, keep full enumeration.

## Verification status (2026-11-30, macOS 26.6.2)

- Done:
  - Shell syntax and AppleScript compilation against the local Contacts dictionary.
  - The fixture suite: 312 checks, including the live-shape harness. It covers argv, output formats, exit codes, Unicode, CSV/JSON escaping, missing data, duplicates, labels, groups, and UK and international phone forms.
  - Installed copies, each run after the source copy was deleted: the CLI suite passed (311/311; the live-shape harness was added afterwards and always compiles the repo source) from a temporary-prefix `install.sh` install, from the Codex 0.172.0 plugin cache (local marketplace, isolated `CODEX_HOME`, skill present in `codex debug prompt-input`), and from the Claude Code 2.1.326 plugin cache (isolated `CLAUDE_CONFIG_DIR`).
  - `claude plugin validate .` passes.
  - 2026-11-30, after the move into the `10hith-skills` marketplace with `plugin.json` as the only manifest: Claude Code 2.1.326 and Codex 0.172.0 install `mac-contacts@10hith-skills` and load `mac-contacts:mac-contacts`.
  - A Claude Code `--plugin-dir` run on fixture data, where the model invoked `mac-contacts:mac-contacts` and the bundled `lookup`. This ran before the performance pass; the skill and package layout are unchanged since.
- Outstanding:
  - **Live Contacts.** The count-only probe from the Claude Code host under T3 Code got no consent answer and ended with -1712 after 120 s. Bulk-read timings and the live group/ID code paths still need a run from a host with Automation access granted by the user.
  - **Codex model run.** A Codex model-level invocation was not run, because the isolated `CODEX_HOME` has no login and credentials were deliberately not copied.
