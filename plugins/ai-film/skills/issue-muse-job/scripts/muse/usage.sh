#!/bin/zsh
# usage.sh: open Muse Settings fresh, print the usage meters, close it again
D=${0:a:h}; W=$(agent-desktop list-windows --app Muse | python3 -c "import json,sys;print(json.load(sys.stdin)['data'][0]['id'])")
shut(){ C=$(python3 "$D/muse.py" 2000 | awk '/dialog  Settings/{f=1} f&&/button .* Close$/{print;exit}' | grep -oE '@[a-z0-9]+:e[0-9]+'); [ -n "$C" ] && agent-desktop click $C >/dev/null; sleep 1; }
shut
agent-desktop focus-window --window-id $W >/dev/null; agent-desktop press cmd+, --window-id $W --headed >/dev/null; sleep 4
python3 "$D/muse.py" 2000 | awk '/heading  Usage/{f=1} /button .* (Language|Upgrade)|heading  Appearance/{f=0} f' | grep statictext | sed 's/ *statictext *//' | paste -sd'|' -
shut
