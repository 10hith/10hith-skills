#!/bin/zsh
# go.sh <message file>: check the box holds the whole message, then press Send
D=${0:a:h}; T=$(mktemp -d) || exit 1; trap 'rm -rf "$T"' EXIT
agent-desktop snapshot --app Muse --compact --timeout-ms 20000 > "$T/s.json"
python3 - "$1" "$T/s.json" <<'P' > "$T/sendref" || { echo "text mismatch, not sent"; exit 1; }
import json,sys,re
want=re.sub(r'\s+','',open(sys.argv[1]).read());d=json.load(open(sys.argv[2]));box=[];send=[]
def w(n):
    if n.get('role')=='textfield' and n.get('name')=='Message': box.append(str(n.get('value') or ''))
    if n.get('role')=='button' and n.get('name')=='Send': send.append(n['ref_id'])
    for c in n.get('children',[]): w(c)
w(d['data']['tree'])
got=re.sub(r'\s+','',box[-1] if box else '')
print(len(want),len(got),file=sys.stderr)
if got!=want or len(send)!=1: sys.exit(1)
print(send[0])
P
agent-desktop click "$(cat "$T/sendref")" | head -c 300; echo; sleep 6
python3 "$D/muse.py" 400 | grep -E "Thinking|statictext  You|Stop|textfield|Got it" | tail -5 | cut -c1-200
