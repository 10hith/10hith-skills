#!/bin/bash
# Marketplace-level checks for 10hith-skills. Run before every push.
#
#   scripts/check.sh          # static checks (fast)
#   scripts/check.sh --full   # also runs each plugin's tests/run.sh
#
# Checks that .claude-plugin/marketplace.json and plugins/*/ agree, that each
# plugin.json is a valid Agent Plugins 1.0.0 manifest, and that each skill has
# name/description frontmatter. Then runs `claude plugin validate . --strict`
# and each plugin's own tests/check-package.sh. Bash 3.2 compatible; uses only
# tools that ship with macOS (plutil, osascript) plus the claude CLI.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root" || exit 1

full=0
case ${1:-} in
--full) full=1 ;;
"") ;;
-h | --help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
*) echo "check.sh: unknown argument: $1" >&2; exit 2 ;;
esac

fail=0
ok() { echo "ok   $*"; }
bad() { echo "FAIL $*"; fail=1; }
check() { if "$@" >/dev/null 2>&1; then ok "$*"; else bad "$*"; fi; }
field() { plutil -extract "$2" raw -o - "$1" 2>/dev/null; }
# Top-level keys of a JSON object, one per line.
keys() { osascript -l JavaScript -e 'function run(a){var s=$.NSString.stringWithContentsOfFileEncodingError(a[0],4,null).js;return Object.keys(JSON.parse(s)).join("\n")}' "$1" 2>/dev/null; }

schema=https://agent-plugins.org/schemas/1.0.0/plugin.schema.json
allowed=' $schema name version description author homepage repository license keywords extensions '
market=.claude-plugin/marketplace.json

# Marketplace -> plugins: every entry points at an existing plugin of the same name.
if [ -n "$(keys "$market")" ]; then ok "$market parses"; else bad "$market is missing or not valid JSON"; fi
listed=' '
n=$(field "$market" plugins)
i=0
while [ "$i" -lt "${n:-0}" ]; do
	name=$(field "$market" "plugins.$i.name")
	src=$(field "$market" "plugins.$i.source")
	listed="$listed$name "
	if [ "$src" = "./plugins/$name" ] && [ -f "plugins/$name/plugin.json" ]; then
		ok "marketplace entry $name -> $src"
	else
		bad "marketplace entry $name: source '$src' must be ./plugins/$name with a plugin.json"
	fi
	i=$((i + 1))
done

# Plugins -> marketplace, and each plugin's manifest and skills.
for dir in plugins/*/; do
	dir=${dir%/}
	name=${dir#plugins/}
	m=$dir/plugin.json
	case $listed in *" $name "*) ok "$name is listed in $market" ;; *) bad "$name is not listed in $market" ;; esac
	check test -f "$m"
	check test "$(field "$m" '$schema')" = "$schema"
	check test "$(field "$m" name)" = "$name"
	check test -n "$(field "$m" version)"
	for k in $(keys "$m"); do
		case $allowed in *" $k "*) ;; *) bad "$m: '$k' is not an Agent Plugins 1.0.0 field" ;; esac
	done
	if [ -e "$dir/.claude-plugin/plugin.json" ]; then bad "$dir/.claude-plugin/plugin.json: plugin.json is the only manifest"; fi
	links=$(find "$dir" -type l)
	if [ -n "$links" ]; then bad "$dir contains symlinks, which Codex drops on install: $links"; fi
	found=0
	for skill in "$dir"/skills/*/SKILL.md; do
		[ -f "$skill" ] || continue
		found=1
		sname=$(basename "$(dirname "$skill")")
		check grep -qx "name: $sname" "$skill"
		check grep -q '^description: .' "$skill"
	done
	[ "$found" -eq 1 ] || bad "$dir has no skills/<name>/SKILL.md"
done

if command -v claude >/dev/null 2>&1; then
	check claude plugin validate . --strict
else
	bad "claude CLI not found; cannot run claude plugin validate . --strict"
fi

for dir in plugins/*/; do
	dir=${dir%/}
	if [ -x "$dir/tests/check-package.sh" ]; then
		echo "---- $dir/tests/check-package.sh"
		"$dir/tests/check-package.sh" || fail=1
	fi
	if [ "$full" -eq 1 ] && [ -x "$dir/tests/run.sh" ]; then
		echo "---- $dir/tests/run.sh"
		"$dir/tests/run.sh" || fail=1
	fi
done

if [ "$fail" -eq 0 ]; then echo "all checks passed"; else echo "checks FAILED"; fi
exit "$fail"
