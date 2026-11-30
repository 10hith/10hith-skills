#!/bin/bash
# Static package checks: shell syntax, AppleScript compilation, and the CLI
# version matching plugin.json. Never accesses Contacts. Marketplace-level
# checks live in the repo's scripts/check.sh.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root" || exit 1
fail=0
check() { if "$@"; then echo "ok   $*"; else echo "FAIL $*"; fail=1; fi; }
field() { plutil -extract "$2" raw -o - "$1" 2>/dev/null; }

for f in bin/mac-contacts install.sh tests/run.sh tests/check-package.sh; do
	check /bin/bash -n "$f"
done
check test -x bin/mac-contacts
check test -x install.sh
tmp=$(mktemp -d "${TMPDIR:-/tmp}/mac-contacts-check.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
check /usr/bin/osacompile -o "$tmp/contacts.scpt" src/contacts.applescript

cli_version=$(sed -n 's/^VERSION=//p' bin/mac-contacts)
check test "$(field plugin.json name)" = mac-contacts
check test "$(field plugin.json version)" = "$cli_version"
check grep -qx 'name: mac-contacts' skills/mac-contacts/SKILL.md

[ "$fail" -eq 0 ] && echo "package checks passed"
exit "$fail"
