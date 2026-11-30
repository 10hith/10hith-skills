#!/bin/bash
# Fixture tests for mac-contacts. Exercises the public CLI only; never reads
# the native Contacts database (MAC_CONTACTS_FIXTURE is set for every call and
# argument/exit-code paths use a stub osascript).
#
#   tests/run.sh                 # uses ./bin/mac-contacts
#   MAC_CONTACTS_BIN=/path/to/mac-contacts tests/run.sh   # test an installed copy

set -u

here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
CLI=${MAC_CONTACTS_BIN:-$root/bin/mac-contacts}
FIXTURE=$here/fixtures/contacts.json
tmp=$(mktemp -d "${TMPDIR:-/tmp}/mac-contacts-tests.XXXXXX")
trap 'rm -rf "$tmp"' EXIT

pass=0 fail=0
OUT=$tmp/out ERR=$tmp/err

# run [ENV=VALUE ...] -- ARGS...   (fixture always set unless overridden)
run() {
	local envs=()
	while [ $# -gt 0 ] && [ "$1" != "--" ]; do envs+=("$1"); shift; done
	shift
	env MAC_CONTACTS_FIXTURE="$FIXTURE" ${envs[@]+"${envs[@]}"} "$CLI" "$@" >"$OUT" 2>"$ERR"
	RC=$?
	LAST="$*"
}

ok() { pass=$((pass + 1)); }
bad() {
	fail=$((fail + 1))
	printf 'FAIL: mac-contacts %s\n  %s\n' "$LAST" "$1"
	printf '  stdout: %s\n' "$(head -c 400 "$OUT")"
	printf '  stderr: %s\n' "$(head -c 400 "$ERR")"
}
rc_is() { [ "$RC" -eq "$1" ] && ok || bad "expected exit $1, got $RC"; }
out_is() { [ "$(cat "$OUT")" = "$1" ] && ok || bad "stdout mismatch; expected: $1"; }
out_has() { grep -qF -- "$1" "$OUT" && ok || bad "stdout lacks: $1"; }
out_empty() { [ ! -s "$OUT" ] && ok || bad "stdout should be empty"; }
err_empty() { [ ! -s "$ERR" ] && ok || bad "stderr should be empty"; }
err_has() { grep -qF -- "$1" "$ERR" && ok || bad "stderr lacks: $1"; }
json() { plutil -extract "$1" raw -o - "$OUT" 2>/dev/null; }
json_is() {
	local got
	got=$(json "$1")
	[ "$got" = "$2" ] && ok || bad "JSON $1: expected '$2', got '$got'"
}
ids_are() { # ids_are "F-001 F-002" — contact IDs in output order (prefix only)
	local n i got=""
	n=$(json contacts)
	i=0
	while [ "$i" -lt "${n:-0}" ]; do
		got="$got $(json "contacts.$i.id" | cut -d: -f1)"
		i=$((i + 1))
	done
	[ "${got# }" = "$1" ] && ok || bad "ids: expected '$1', got '${got# }'"
}

# ---------------------------------------------------------------- stubs
stub_calls=$tmp/stub-calls
mkstub() { # mkstub NAME STDERR_LINE EXIT [STDOUT]
	printf '%s' "${4:-}" >"$tmp/$1.out"
	printf '%s\n' "$2" >"$tmp/$1.err"
	cat >"$tmp/$1" <<EOF
#!/bin/bash
echo called >>"$stub_calls"
cat "$tmp/$1.out"
cat "$tmp/$1.err" >&2
exit $3
EOF
	chmod +x "$tmp/$1"
}
mkstub never "" 99
mkstub denied "/x/contacts.applescript:1:2: execution error: Not authorized to send Apple events to Contacts. (9003)" 1
mkstub denied_raw "/x/contacts.applescript:1:2: execution error: Not authorized to send Apple events to Contacts. (-1743)" 1
mkstub unavailable "/x/contacts.applescript:1:2: execution error: Contacts is unavailable: gone (9004)" 1
mkstub unavailable_raw "/x/contacts.applescript:1:2: execution error: Application isn't running. (-600)" 1
mkstub badgroup "/x/contacts.applescript:1:2: execution error: Unknown group ID: G (9002)" 1
mkstub unexpected "/x/contacts.applescript:1:2: execution error: Something odd. (-2700)" 1
mkstub garbage "segmentation fault" 139
mkstub success "" 0 '{"count":1}'

# ---------------------------------------------------------------- help and argument errors (never touch Contacts)
NEVER=MAC_CONTACTS_OSASCRIPT=$tmp/never
for args in "--help" "-h" "help" "search --help" "list --bogus --help" "count -h"; do
	# shellcheck disable=SC2086
	run "$NEVER" -- $args
	rc_is 0; out_has "Usage:"; err_empty
done
run "$NEVER" -- --version; rc_is 0; out_is "mac-contacts 0.1.0"

while IFS='|' read -r label args; do
	[ -n "$label" ] || continue
	eval "set -- $args"
	run "$NEVER" -- "$@"
	rc_is 2; out_empty; err_has "mac-contacts:"
done <<'EOF'
no command|
unknown command|frobnicate
unknown option|list --bogus
single dash option|search -x
bad format|list --format xml
missing option value|list --format
bad fields|list --fields id,phone
empty fields item|list --fields id,,name
bad field|search a --field phones
limit zero|list --limit 0
limit text|list --limit ten
negative offset|list --offset -1
huge offset|list --offset 12345678901
search no query|search
search empty|search ""
search two queries|search a b
lookup no digits|lookup "call me"
get no id|get
list positional|list extra
pretty csv|list --pretty --format csv
get sort|get X --sort name
get group|get X --group G
lookup group|lookup 0770 --group G
count exact no query|count --exact
count field no query|count --field name
count fields without unique|count --fields name
count phone-format without unique|count a --phone-format 44
groups group|groups --group G
groups limit|groups --limit 1
bad phone format|list --phone-format 33
flag with value|search a --exact=1
bad sort|list --sort phone
EOF
[ ! -e "$stub_calls" ] && ok || { LAST="(argument checks)"; bad "stub osascript was invoked by help/argument paths"; }

# ---------------------------------------------------------------- exit-code translation (stubbed osascript, no Contacts)
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/denied -- count
rc_is 3; out_empty; err_has "Not authorized"
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/denied_raw -- list
rc_is 3; out_empty
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/unavailable -- list
rc_is 4; out_empty; err_has "unavailable"
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/unavailable_raw -- list
rc_is 4; out_empty
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/badgroup -- list --group G
rc_is 2; out_empty; err_has "Unknown group ID: G"
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/unexpected -- list
rc_is 1; out_empty; err_has "Something odd. (error -2700)"
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/garbage -- list
rc_is 1; out_empty; err_has "segmentation fault"
run MAC_CONTACTS_FIXTURE= MAC_CONTACTS_OSASCRIPT=$tmp/success -- count
rc_is 0; out_is '{"count":1}'; err_empty
run MAC_CONTACTS_OSASCRIPT=$tmp/missing-osascript -- list
rc_is 4; out_empty

# ---------------------------------------------------------------- argv passing
contacts_was_running=0
pgrep -x Contacts >/dev/null 2>&1 && contacts_was_running=1
run -- search -- "-x"
rc_is 0; out_is '{"contacts":[],"count":0,"query":"-x","total":0}'
run -- search 'a"b $(whoami) `id` \n'
rc_is 0; json_is query 'a"b $(whoami) `id` \n'; json_is total 0
run -- search --field=name --exact -- "Alice Example"
rc_is 0; ids_are "F-001"
run -- --format=json search alice --limit=1
rc_is 0; json_is count 1; json_is total 2

# ---------------------------------------------------------------- search
run -- search alice
rc_is 0; err_empty; ids_are "F-001 F-010"; json_is query alice; json_is count 2; json_is total 2
run -- search ZOË
rc_is 0; ids_are "F-003"
run -- search "7700 900"
rc_is 0; ids_are "F-001 F-002 F-003 F-004 F-005 F-006 F-008 F-010"
# Partial numbers get no trunk conversion; "+44 (0)7700 900222" keeps its
# written zero in its digits, so it matches too.
run -- search "07700 900"
rc_is 0; ids_are "F-002 F-006 F-008"
run -- search 07700900123
rc_is 0; ids_are "F-001 F-008"
run -- search --field organization example
rc_is 0; ids_are "F-001 F-006 F-009"
run -- search --field email example.org
rc_is 0; ids_are "F-002"
run -- search --field name,email example.org
rc_is 0; ids_are "F-002"
run -- search --field name example.org
rc_is 0; json_is total 0
run -- search --exact alice
rc_is 0; ids_are "F-001"
run -- search --exact "alice example"
rc_is 0; ids_are "F-001"
run -- search --exact --field email ALICE@example.com
rc_is 0; ids_are "F-001 F-010"
run -- search --exact --field phone 07700900123
rc_is 0; ids_are "F-001 F-008"
run -- search --exact --field phone "+44 7700 900789"
rc_is 0; ids_are "F-003"
run -- search --exact --field phone 447700900222
rc_is 0; ids_are "F-006"
run -- search --exact --field phone "7700 900"
rc_is 0; json_is total 0
run -- search Dup --group G-001:ABGroup
rc_is 0; json_is total 0
run -- search example --group G-003:ABGroup
rc_is 0; ids_are "F-002 F-006"

# ---------------------------------------------------------------- lookup (normalized equality)
run -- lookup 07700900123
rc_is 0; ids_are "F-001 F-008"; json_is query 07700900123
run -- lookup "+44 7700 900123"
rc_is 0; ids_are "F-001 F-008"
run -- lookup 00447700900123
rc_is 0; ids_are "F-001 F-008"
run -- lookup 447700900123
rc_is 0; ids_are "F-001 F-008"
run -- lookup "+44 (0)7700 900123"
rc_is 0; ids_are "F-001 F-008"
run -- lookup 07700900789
rc_is 0; ids_are "F-003"
run -- lookup 07700900111
rc_is 0; ids_are "F-004 F-005"
run -- lookup "+1 555 010 0199"
rc_is 0; ids_are "F-006"
run -- lookup 0015550100199
rc_is 0; ids_are "F-006"
run -- lookup 02079460000
rc_is 0; ids_are "F-009"
run -- lookup "7700 900333"
rc_is 0; ids_are "F-010"
run -- lookup 7700900
rc_is 0; json_is total 0
run -- lookup 07700900999
rc_is 0; out_is '{"contacts":[],"count":0,"query":"07700900999","total":0}'

# ---------------------------------------------------------------- get, missing data, labels
run -- get F-001:ABPerson --pretty
rc_is 0; json_is contacts.0.phones.0.label Mobile; json_is contacts.0.phones.0.value "+44 7700 900123"
json_is contacts.0.phones.0.normalized 447700900123; json_is contacts.0.phones.1.label home
out_has '  "count" : 1,'
run -- get F-404:ABPerson
rc_is 0; out_is '{"contacts":[],"count":0,"total":0}'
run -- get F-007:ABPerson
rc_is 0
out_is '{"contacts":[{"emails":[],"first_name":"","id":"F-007:ABPerson","last_name":"","name":"","organization":"","phones":[]}],"count":1,"total":1}'
run -- get F-002:ABPerson --fields organization,emails
rc_is 0
out_is '{"contacts":[{"emails":[{"label":"home","value":"bob@example.org"},{"label":"","value":"bob.sample@example.org"}],"organization":""}],"count":1,"total":1}'
run -- get F-006:ABPerson --phone-format 44 --fields phones
rc_is 0
out_is '{"contacts":[{"phones":[{"label":"work","normalized":"15550100199","value":"15550100199"},{"label":"mobile","normalized":"447700900222","value":"447700900222"}]}],"count":1,"total":1}'
run -- get F-010:ABPerson --phone-format 44 --fields phones
rc_is 0; json_is contacts.0.phones.0.value 7700900333

# ---------------------------------------------------------------- list: sort, pagination, unique, groups
run -- list
rc_is 0; ids_are "F-001 F-002 F-003 F-004 F-005 F-006 F-007 F-008 F-009 F-010"; json_is count 10; json_is total 10
run -- list --sort name --fields id,name
rc_is 0; ids_are "F-007 F-010 F-001 F-002 F-006 F-008 F-004 F-005 F-009 F-003"
run -- list --offset 8 --limit 5
rc_is 0; ids_are "F-009 F-010"; json_is count 2; json_is total 10
run -- list --offset 20
rc_is 0; out_is '{"contacts":[],"count":0,"total":10}'
run -- list --sort name --limit 3 --offset 1
rc_is 0; ids_are "F-010 F-001 F-002"; json_is total 10
run -- list --fields name,phones --unique
rc_is 0; json_is total 9; json_is contacts.6.name "Dana Same-Number"; json_is contacts.7.name "Eve Extension"
run -- list --fields id,name --unique
rc_is 0; json_is total 10
run -- list --fields name --unique --limit 2 --offset 6
rc_is 0; json_is total 9; json_is count 2; json_is contacts.0.name "Dana Same-Number"
run -- list --group G-003:ABGroup
rc_is 0; ids_are "F-002 F-006"
run -- list --group G-002:ABGroup
rc_is 0; out_is '{"contacts":[],"count":0,"total":0}'
run -- list --group G-404
rc_is 2; out_empty; err_has "Unknown group ID: G-404"

# ---------------------------------------------------------------- count
run -- count
rc_is 0; out_is '{"count":10}'
run -- count --format text
rc_is 0; out_is '10'
run -- count alice --format text
rc_is 0; out_is '2'
run -- count "7700 900"
rc_is 0; out_is '{"count":8,"query":"7700 900"}'
run -- count "7700 900" --unique --fields name,phones
rc_is 0; out_is '{"count":7,"query":"7700 900"}'
run -- count --unique --fields name,phones
rc_is 0; out_is '{"count":9}'
run -- count --group G-001:ABGroup --format csv
rc_is 0; out_is "$(printf 'count\n2')"
run -- count --group G-404
rc_is 2; out_empty

# ---------------------------------------------------------------- groups
run -- groups
rc_is 0; out_is '{"count":3,"groups":[{"id":"G-002:ABGroup","name":"Empty"},{"id":"G-001:ABGroup","name":"Friends"},{"id":"G-003:ABGroup","name":"Work"}]}'
run -- groups --format csv
rc_is 0; out_is "$(printf 'id,name\nG-002:ABGroup,Empty\nG-001:ABGroup,Friends\nG-003:ABGroup,Work')"
run -- groups --format text
rc_is 0; out_is "$(printf 'Empty\tG-002:ABGroup\nFriends\tG-001:ABGroup\nWork\tG-003:ABGroup')"

# ---------------------------------------------------------------- CSV and text
run -- get F-003:ABPerson --format csv
rc_is 0
out_is 'id,name,first_name,last_name,organization,phones,emails
F-003:ABPerson,Zoë Ünicode-Test,Zoë,Ünicode-Test,"Café, ""Quoted"" & Co","[{""label"":""work"",""normalized"":""447700900789"",""value"":""0044 7700 900789""}]","[{""label"":""work"",""value"":""zoe@example.net""}]"'
run -- get F-008:ABPerson --format csv --fields id,organization
rc_is 0
out_is 'id,organization
F-008:ABPerson,"Line one
Line two"'
run -- list --format csv --fields id,emails --limit 1 --offset 6
rc_is 0; out_is "$(printf 'id,emails\nF-007:ABPerson,[]')"
run -- get F-404 --format csv --fields id,name
rc_is 0; out_is 'id,name'
run -- get F-001:ABPerson --format text
rc_is 0
out_is 'Showing 1-1 of 1 contacts

Alice Example
  id: F-001:ABPerson
  first_name: Alice
  last_name: Example
  organization: Example Ltd
  phone (Mobile): +44 7700 900123
  phone (home): 020 7946 0018
  email (work): alice@example.com'
run -- get F-007:ABPerson --format text
rc_is 0; out_has "(no name)"
run -- search nobody-matches --format text
rc_is 0; out_is 'No contacts found (total 0).'

# Escaping: CSV array cells must carry exactly the JSON output's arrays.
EDGE=MAC_CONTACTS_FIXTURE=$here/fixtures/edge.json
run "$EDGE" -- get E-001 --fields phones,emails
rc_is 0
out_is '{"contacts":[{"emails":[{"label":"a/b","value":"edge@example.com"}],"phones":[{"label":"we\"ird\\lbl\u0007","normalized":"447700900555","value":"+44 7700 900555\nline"}]}],"count":1,"total":1}'
run "$EDGE" -- get E-001 --fields phones,emails --format csv
rc_is 0
out_is 'phones,emails
"[{""label"":""we\""ird\\lbl\u0007"",""normalized"":""447700900555"",""value"":""+44 7700 900555\nline""}]","[{""label"":""a/b"",""value"":""edge@example.com""}]"'
run "$EDGE" -- get E-001 --fields name,last_name,organization --format csv
rc_is 0; out_is "$(printf 'name,last_name,organization\nEdge \\ Back/slash,Tab\there,Ctl\001char')"
run "$EDGE" -- list --fields name,phones --unique
rc_is 0; json_is total 1

# ---------------------------------------------------------------- live-only handlers
# assembleLive/liveError fed Apple-event-shaped lists; no Contacts access.
LAST="(tests/live-shape.applescript)"
if /usr/bin/osacompile -o "$tmp/engine.scpt" "$root/src/contacts.applescript" &&
	[ "$(osascript "$here/live-shape.applescript" "$tmp/engine.scpt" 2>&1)" = "$(cat "$here/fixtures/live-shape.expected")" ]; then
	ok
else
	bad "output differs from tests/fixtures/live-shape.expected"
fi

# ---------------------------------------------------------------- piping
got=$(env MAC_CONTACTS_FIXTURE="$FIXTURE" "$CLI" list --fields id | plutil -extract total raw -o - -)
LAST="list | plutil"
[ "$got" = 10 ] && ok || bad "piped JSON not parseable (got '$got')"

if [ "$contacts_was_running" -eq 0 ]; then
	LAST="(fixture runs)"
	pgrep -x Contacts >/dev/null 2>&1 && bad "fixture runs launched Contacts" || ok
fi

printf '%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
