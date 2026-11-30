# mac-contacts implementation plan

Status — implementation plan. Confirmed decisions and proposed defaults are identified below.

## Scope

Build a read-only macOS CLI for contacts and groups available in the native Contacts app, including iPhone contacts once they have synced to the Mac. Run locally using shell, AppleScript, and Foundation. Ship one maintained runtime through a standalone installer and an Agent Plugins package containing a skill. Runtime dependencies are limited to macOS tools and frameworks.

## Confirmed decisions

- Centralize query behavior so matching and normalization rules are shared across commands.
- Exact phone search and `lookup` use normalized equality. For example, `07700900123` matches a stored `+44 7700 900123`.
- JSON `count` is the page size and `total` is the full result count before pagination. The `count` command reports the full result count.
- `--unique` removes identical projected records before pagination. Selecting `id` keeps cards with different Contacts IDs distinct. With `--unique`, `total` counts the deduplicated records.
- The first release verifies standalone terminal use and plugin installation and invocation in both Codex and Claude Code on the local Mac. Other CLI agents can call the standalone utility.

## CLI contract

The following defaults fill in details left open by the brief.

| Command | Behavior |
| --- | --- |
| `search QUERY` | Case-insensitive substring search over display name, first name, last name, organization, phones, and emails. `--field name\|phone\|email\|organization` restricts the fields. `--exact` uses whole-field equality, including normalized equality for phones. |
| `lookup PHONE` | Return every card with a matching normalized number. A phone query with no digits is an argument error. |
| `get CONTACT_ID` | Match the opaque Contacts ID exactly. A missing ID is a successful empty result. |
| `list` | Return all contacts, optionally filtered by group. |
| `count [QUERY]` | Apply the same matching, group, and deduplication rules as `search` or `list` and report the full result count without pagination. |
| `groups` | List each group exposed by the native scripting dictionary with its ID and name. Use `--group GROUP_ID` on `search`, `list`, or `count` to select direct members by ID. An unknown group ID is an argument error. |
| `--help` | Show commands and valid options without accessing Contacts. |

- **Phone handling.** Preserve the original value and label alongside `normalized`. The normalizer handles the supplied UK local, `+44`, `0044`, bare `44`, and explicit international forms. For partial phone search, also compare digits with common formatting removed so `7700 900` can match `+44 7700 900123`. Apply UK trunk-prefix conversion only to complete numbers. Keep unfamiliar formats best-effort, and document that extensions are outside the v1 matching contract. `--phone-format 44` emits the normalized form as the phone `value` without prepending `44` to explicit non-UK international numbers.
- **Order of operations.** Select and match contacts, sort, apply phone output formatting and field projection, deduplicate if requested, compute `total`, then apply `--offset` and `--limit`. Use ID order by default and ID as the tie-breaker for `--sort name`. One invocation reads the current Contacts view, so changes to Contacts between calls can shift page boundaries.
- **JSON.** Contact results include `count`, `total`, and `contacts`. Include `query` for search and lookup. Preserve labeled phone and email arrays and use empty strings for missing scalar contact fields. No matches produce zero counts and `contacts: []`. `count` emits a count result and `groups` emits a group list. `--pretty` indents JSON.
- **CSV and text.** CSV uses one row per contact, with projected field names as headers. Encode each multivalue array as JSON in a correctly escaped CSV cell so every value and label survives export. Text shows labeled values for human use. Reject invalid field names, invalid numeric arguments, and unsupported command and flag combinations before accessing Contacts.

## Module design

- `bin/mac-contacts` owns shell argument validation, host prerequisites, and exit-code translation. Pass arguments directly to `/usr/bin/osascript` through argv. Keep successful results on stdout and diagnostics on stderr. Use exit codes 0 for success, 1 for unexpected failures, 2 for invalid arguments, 3 for denied Automation access, and 4 for unavailable Contacts.
- `src/contacts.applescript` owns one query implementation and one output implementation. Keep the native acquisition seam internal to the CLI. Live Contacts and synthetic fixtures supply the same record shape so verification exercises the public command interface. Use explicit Foundation collections for JSON serialization.
- Acquire fresh data for each invocation. Prefer cheap native ID or membership reads when equivalent, and benchmark bulk property retrieval. Enable native name or organization narrowing only after proving it preserves all matches for the eligible query types. Keep full enumeration for cases where equivalence is uncertain. Preserve permission errors as failures when probing or falling back.

## Delivery sequence

1. **Validate the macOS prerequisites.** On the intended Mac and launch host, run a count-only Contacts probe and validate its permission behavior. Compile representative AppleScript against the local Contacts dictionary and verify AppleScriptObjC JSON serialization on synthetic values. Confirm direct argv passing before wiring extraction.
2. **Build the core CLI.** Validate arguments before accessing Contacts. Implement read-only acquisition, missing-value handling, labeled multivalue extraction, case-insensitive matching, and exact lookup on normalized phone numbers. Implement the seven entry points and keep output and errors on their respective streams. Map unexpected execution errors, argument errors, permission denial, and missing Contacts to exit codes 1 through 4.
3. **Complete output and filtering.** Implement JSON, pretty JSON, CSV, and text. Add projection, stable sorting and pagination, duplicate handling, and group filtering. Document the order of operations and which options each command accepts after the interview.
4. **Measure and optimize.** Compare cross-field enumeration, bulk property retrieval, and native narrowing on the same data. Verify result parity across field, case, and missing-value cases before enabling a native predicate. Keep acquisition live on each call.
5. **Package and verify.** Author the skill, install the package in both agents, and check the standalone installer. Document usage, host setup and the output contract in `README.md`, and maintainer workflows in `AGENTS.md`.

## Distribution

- **Shared plugin package.** Use a root `plugin.json` (Agent Plugins format) as the only manifest. Every supported host reads it; see the repository's `docs/adr/0002-agent-plugins-manifest-only.md`. Put `skills/mac-contacts/SKILL.md`, `bin/mac-contacts`, and `src/contacts.applescript` in the same package. Follow the skill-creator workflow to write and validate the skill. It should show agents how to invoke the installed package's command, scope queries to the request, and interpret errors. The plugin should run its bundled CLI without a separate PATH install. Verify that the installed copy can resolve its own assets even when the source checkout is unavailable.
- **Standalone installation.** `install.sh` installs the matching executable and AppleScript into user-owned locations, with `mac-contacts` exposed in `~/.local/bin`. Test repeat installation and a temporary prefix. Document any PATH setup for the user.
- **Host verification.** Install from a local marketplace for Codex. For Claude Code, run `claude plugin validate` and load the package using `--plugin-dir` as a development smoke check, then verify the documented installation path. Record each host and version tested. Keep macOS Automation setup specific to the launcher used by each host.

## Verification

- Compile AppleScript and check shell syntax. Run fixture tests through the CLI for argv handling, output and exit codes, Unicode and CSV quoting, missing data, duplicate contacts, multivalue labels, groups, and the supplied UK and international phone forms.
- Run a count-only permission check from the intended launch host. Use synthetic Contacts records on an appropriate test profile for any live tests that require known contacts or groups. Verify a fresh plugin installation from the chosen host and a standalone installation in a temporary prefix.
- Confirm that help and invalid argument paths work without access to Contacts, success output can be piped, and permission errors leave stdout empty.

## References

- [OpenAI Agent Plugins packaging guide](https://developers.openai.com/plugins/build/plugins)
- [Claude Code plugin manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference)
- [Claude Code plugin overview and local loading](https://code.claude.com/docs/en/plugins/overview)
- [Apple Foundation JSON serialization](https://developer.apple.com/documentation/foundation/jsonserialization?language=objc)
- [Apple macOS Automation permissions](https://support.apple.com/en-hk/guide/mac-help/mchl108e1718/mac)
- Local `man osascript` and the Contacts scripting dictionary on the target Mac
