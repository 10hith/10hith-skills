#!/bin/zsh
# paste.sh <message file>: paste into Muse's message box, restore the clipboard, show the result. Does not send.
D=${0:a:h}
W=$(agent-desktop list-windows --app Muse | python3 -c "import json,sys;print(json.load(sys.stdin)['data'][0]['id'])")
REF=$(python3 "$D/muse.py" 400 | grep -E "textfield .* Message" | grep -oE '@[a-z0-9]+:e[0-9]+'|tail -1); echo "ref=$REF win=$W"
[ -n "$REF" ] || exit 1
OLD=$(pbpaste)
pbcopy < "$1"
agent-desktop focus "$REF" --headed | head -c 350; echo
sleep .4
agent-desktop press cmd+a --window-id $W --headed >/dev/null; sleep .3
agent-desktop press cmd+v --window-id $W --headed | head -c 350; echo
sleep 1.2
print -rn -- "$OLD" | pbcopy
python3 "$D/muse.py" 400 | grep -v " statictext" | tail -9 | cut -c1-300
