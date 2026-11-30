---
name: mac-contacts
description: Look up people, phone numbers, emails and groups in the macOS Contacts app (including iPhone contacts synced to the Mac) with a read-only CLI. Use when a request needs contact details stored on this Mac; it cannot add, edit or delete contacts.
---

# mac-contacts

Read-only queries against macOS Contacts through the `mac-contacts` command bundled in this package.

## Running the command

The executable is `bin/mac-contacts` at the package root, two directories above this `SKILL.md` (`<skill dir>/../../bin/mac-contacts`). Resolve that absolute path from this file's location and run it directly; do not rely on `PATH` or the current directory. Use a bare `mac-contacts` only if this package's copy is missing and the standalone install is on `PATH`.

Run `mac-contacts --help` for the full option list. It never touches Contacts.

## Scope queries to the request

Contact data is personal. Fetch only what the task needs and avoid repeating unrelated entries back to the user.

- Phone number known: `lookup PHONE`. It matches normalized numbers, so `07700 900123`, `+44 7700 900123` and `00447700900123` find the same card.
- Name, email, organization or partial number: `search QUERY`. Narrow it with `--field name|phone|email|organization` and `--exact` where possible.
- Known Contacts ID (from earlier output): `get CONTACT_ID`.
- "How many…": `count [QUERY]`. Prefer this to listing.
- Groups: `groups`, then `--group GROUP_ID` on `search`, `list` or `count`.
- Use `list` only when the user really wants everything. Even then, page it with `--limit`/`--offset` and project with `--fields`, for example `--fields name,phones`.

Output is JSON by default. `count` is the page size and `total` is the full number of matches. Multiple cards can share a number or name, so report every relevant match rather than picking one silently. Use `--unique` to collapse cards whose projected output is identical.

## Errors

Diagnostics go to stderr and stdout stays empty on failure.

| Exit | Meaning | What to do |
| --- | --- | --- |
| 2 | Invalid arguments or an unknown group ID | Fix the command using the message or `--help`. |
| 3 | Automation access to Contacts denied | Tell the user to allow the app that launched the command (the terminal or agent host) under System Settings › Privacy & Security › Automation › Contacts, then retry. Do not change privacy settings or run `tccutil` yourself. |
| 4 | Contacts unavailable (not macOS, Contacts.app missing or not launchable) | Report it; retrying will not help. |
| 1 | Unexpected failure | Report the stderr message. A timeout on the first run usually means a consent prompt is waiting for the user on the Mac. |
