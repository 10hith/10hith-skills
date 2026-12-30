#!/bin/bash
# Test suite. Needs python3 and ffmpeg. Never touches the Muse app: agent-desktop is a stub.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
export PYTHONDONTWRITEBYTECODE=1
fail=0
for t in cinematic-director/scripts/test_cine.py cinematic-director/scripts/test_library.py issue-muse-job/scripts/test_job.py; do
	echo "-- $t"; python3 "$root/skills/$t" || fail=1
done

echo "-- go.sh with a stub"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/ai-film-tests.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/agent-desktop" <<'S'
#!/bin/bash
case $1 in
snapshot) cat "$STUB/tree.json" ;;
click) echo "$2" >> "$STUB/clicked" ;;
esac
S
chmod +x "$tmp/agent-desktop"
cat > "$tmp/tree.json" <<'S'
{"ok": true, "data": {"tree": {"role": "window", "children": [{"role": "textfield", "name": "Message", "value": "Hello  there"}, {"role": "button", "name": "Send", "ref_id": "@s:e1"}]}}}
S
echo "Hello there" > "$tmp/same message.txt"; echo "Something else" > "$tmp/other.txt"
before=$(find "$root" -type f | sort | shasum)
go=$root/skills/issue-muse-job/scripts/muse/go.sh
if STUB=$tmp PATH="$tmp:$PATH" "$go" "$tmp/other.txt" >/dev/null 2>&1 || [ -e "$tmp/clicked" ]; then echo "FAIL a different message was sent"; fail=1; else echo "ok   a different message is not sent"; fi
STUB=$tmp PATH="$tmp:$PATH" "$go" "$tmp/same message.txt" >/dev/null 2>&1
if [ "$(cat "$tmp/clicked" 2>/dev/null)" = "@s:e1" ]; then echo "ok   the matching message is sent once"; else echo "FAIL send"; fail=1; fi
if [ "$before" = "$(find "$root" -type f | sort | shasum)" ]; then echo "ok   nothing was written into the plugin"; else echo "FAIL files were written into the plugin"; fail=1; fi
exit "$fail"
