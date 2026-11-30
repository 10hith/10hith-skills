# mac-contacts

`mac-contacts` is a read-only command-line tool for the people and groups in the macOS Contacts app. That includes iPhone contacts once iCloud has synced them to the Mac. It runs locally using only `bash`, `osascript`/AppleScript and Foundation, which ship with macOS. It never creates, edits or deletes contacts.

It ships two ways:

- as an agent plugin from the [10hith-skills](../../README.md) marketplace, for Claude Code, Codex, Devin and Kiro. The plugin's skill calls the bundled command;
- as a standalone command that any terminal or CLI agent can run.

## Install

### As an agent plugin

Follow the install steps for your agent in the [repository README](../../README.md#install), using the plugin name `mac-contacts`.

The plugin runs its own `bin/mac-contacts` and needs no separate `PATH` install. To try a local checkout for one session without installing anything, run `claude --plugin-dir plugins/mac-contacts` from the repository root.

### Standalone

```sh
./install.sh                 # installs into ~/.local
./install.sh --prefix DIR    # or another prefix
./install.sh --uninstall     # removes it again
```

The installer copies `bin/mac-contacts` and `src/contacts.applescript` to `PREFIX/share/mac-contacts/`. It links `PREFIX/bin/mac-contacts` to that copy, so the checkout can be deleted afterwards. Re-running it replaces the installed copy. If `~/.local/bin` is not on your `PATH`, add this to your shell profile:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

## Contacts access (Automation permission)

macOS asks once per launching app before it lets that app control Contacts. The "launching app" is whatever starts `osascript`: Terminal, iTerm, the Codex app, Claude Code's host terminal, and so on. Each one needs its own approval.

- The first live query shows a consent prompt on the Mac. Until someone answers it, the command waits. After about two minutes it fails with exit code 1 and a message saying a consent prompt may be waiting.
- If access was denied, the command exits with code 3. To grant it, open **System Settings › Privacy & Security › Automation**, find the launching app, and enable **Contacts**.
- `mac-contacts count` is a cheap first check. It reads only the number of cards.

## Usage

```sh
mac-contacts search alice                      # name, phone, email, organization
mac-contacts search "7700 900" --field phone   # partial number
mac-contacts search "Example Ltd" --field organization --exact
mac-contacts lookup "07700 900123"             # normalized phone equality
mac-contacts get "ABCD-1234:ABPerson"          # exact Contacts ID
mac-contacts list --group "GROUP-ID:ABGroup" --sort name --fields name,phones
mac-contacts count alice
mac-contacts groups --format text
mac-contacts list --format csv > contacts.csv
```

Run `mac-contacts --help` for every option. Help and argument errors never access Contacts.

### Commands

| Command | Behavior |
| --- | --- |
| `search QUERY` | Case-insensitive substring match on display name, first name, last name, organization, phones and emails. `--field name,phone,email,organization` restricts the fields. `--exact` requires whole-field (case-insensitive) equality, and compares phones by normalized number. |
| `lookup PHONE` | Every card with a phone whose normalized form equals PHONE's. A PHONE without digits is an argument error. |
| `get CONTACT_ID` | The card with exactly this ID. A missing ID is a successful empty result. |
| `list` | All cards, or the direct members of `--group`. |
| `count [QUERY]` | The full result count of the matching `search` or `list`, ignoring pagination. |
| `groups` | Every group from Contacts' scripting dictionary, with its ID and name. |

### Options

| Option | Commands | Meaning |
| --- | --- | --- |
| `--field LIST` | search, count QUERY | Fields to match: `name`, `phone`, `email`, `organization` |
| `--exact` | search, count QUERY | Whole-field equality |
| `--group GROUP_ID` | search, list, count | Direct members of this group. An unknown ID is an argument error (exit 2). |
| `--fields LIST` | search, lookup, list, get; count with `--unique` | Output fields: `id,name,first_name,last_name,organization,phones,emails` |
| `--sort id\|name` | search, lookup, list | Default `id`. `name` is case-insensitive, with ties broken by ID. |
| `--offset N`, `--limit N` | search, lookup, list | Pagination (`--limit` ≥ 1) |
| `--unique` | search, lookup, list, count | Drop records whose projected output is identical to an earlier one |
| `--phone-format 44` | search, lookup, list, get; count with `--unique` | Emit each phone's normalized form as its `value` |
| `--format json\|csv\|text` | all | Default `json` |
| `--pretty` | all, JSON only | Indented JSON |

Options can be written `--opt value` or `--opt=value`. Put `--` before a query that starts with `-`.

**Order of operations:** select and match, sort, phone formatting and projection, `--unique`, compute `total`, then `--offset`/`--limit`. Each invocation reads Contacts fresh, so edits made between calls can shift page boundaries.

With `--unique`, selecting `id` keeps every card distinct, because Contacts IDs differ. `total` counts the deduplicated records.

### Output

JSON (keys sorted):

```json
{"contacts":[{"emails":[{"label":"work","value":"alice@example.com"}],
  "first_name":"Alice","id":"…","last_name":"Example","name":"Alice Example",
  "organization":"Example Ltd",
  "phones":[{"label":"mobile","normalized":"447700900123","value":"+44 7700 900123"}]}],
 "count":1,"query":"alice","total":1}
```

- `count` is the number of records on this page. `total` is the full result count before pagination.
- `query` appears for `search` and `lookup`.
- Missing scalar fields are `""`. No matches give `"count":0`, `"total":0` and `"contacts":[]`.
- Phones keep their original `value` and `label`, alongside `normalized`. Emails have `label` and `value`.
- The `count` command emits `{"count":N}` (plus `query`). `groups` emits `{"count":N,"groups":[{"id","name"}]}`.

CSV has one row per contact and a header of the projected field names. The `phones` and `emails` arrays are embedded as JSON inside a correctly quoted cell, so no label or value is lost. Text output is a readable list of labeled values.

Results go to stdout and diagnostics to stderr. When a command fails, stdout is empty.

### Phone numbers

The `normalized` form is international digits without `+`:

- UK numbers become `44…`. `07700 900123`, `+44 7700 900123`, `0044 7700 900123`, `447700900123` and `+44 (0)7700 900123` all normalize to `447700900123`.
- Explicit international numbers keep their own country code: `+1 (555) 010-0199` becomes `15550100199`. `--phone-format 44` never prepends `44` to these.
- The leading UK `0` is converted only for complete national numbers (10 or 11 digits). Unfamiliar formats fall back to their plain digits, best-effort.
- A non-exact phone search also compares digits with formatting removed, so `7700 900` matches `+44 7700 900123`. A partial number with a leading `0`, such as `07700 900`, matches only numbers that were stored with that `0`.
- Extensions are outside the v1 matching contract. Once digits have started, everything from the first ASCII letter (as in `ext` or `x`), `;`, `,` or `#` onwards is ignored for matching.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success (including empty results) |
| 1 | Unexpected failure, including a timeout while a consent prompt is unanswered |
| 2 | Invalid arguments, or an unknown group ID |
| 3 | Automation access to Contacts denied |
| 4 | Contacts unavailable (not macOS, Contacts.app missing or not launchable, osascript missing) |

## Limits

- `--group` selects direct members only. `groups` lists what Contacts' `every group` returns.
- Performance was measured on a synthetic 3,000-card fixture, through the same query engine that live data uses:
  - `count` without filters: about 0.3 s
  - `lookup`: about 1 s
  - full JSON `list`: about 2 s
  - CSV or text output of everything: about 2.5 s

  Live Contacts adds the cost of the Apple-event reads.

## Tested with

- macOS 26.6.2 (25G83)
- Codex CLI 0.172.0: marketplace install, skill loaded
- Claude Code 2.1.326: `claude plugin validate`, `--plugin-dir` run, marketplace install
- Devin and Kiro: not yet tested

See `AGENTS.md` for what was verified live and what is still outstanding.
