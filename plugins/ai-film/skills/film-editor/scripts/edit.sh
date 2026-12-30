#!/bin/bash
# Start and look after a film's HyperFrames edit. FOLDER is the edit folder, e.g. films/panipat-battle/panipat-edit
#   edit.sh new FOLDER [portrait|landscape|square]   make an empty edit
#   edit.sh clip MOVIE FOLDER [NAME]                 copy a clip into the edit, ready for smooth scrubbing
#   edit.sh open|stop|status FOLDER                  the editor in the browser
#   edit.sh check FOLDER                             look for errors
#   edit.sh look FOLDER 1.5,20,59.9 OUTFOLDER        still pictures at these seconds
#   edit.sh render FOLDER OUT.mp4 [draft|delivery]   make the movie (ask the user first)
set -euo pipefail
VERSION=0.9.47
export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 HYPERFRAMES_SKIP_SKILLS=1

usage() { sed -n '2,9p' "$0" | cut -c3-; exit 2; }
hf() {  # the copy already on this Mac, if it is the right version; else npx, which downloads it
  local dir
  for dir in "$HOME"/.npm/_npx/*/node_modules/hyperframes; do
    if grep -q "\"version\": \"$VERSION\"" "$dir/package.json" 2>/dev/null; then
      "$dir/../.bin/hyperframes" "$@"; return
    fi
  done
  npx --yes "hyperframes@$VERSION" "$@"
}
need() { [ -f "$1/index.html" ] || { echo "No edit in $1" >&2; exit 1; }; }

[ $# -ge 2 ] || usage
case "$1" in
  new)
    [ ! -e "$2" ] || { echo "$2 exists already" >&2; exit 1; }
    mkdir -p "$(dirname "$2")"
    (cd "$(dirname "$2")" && hf init "$(basename "$2")" --example blank --resolution "${3:-portrait}" --skip-skills --non-interactive --skill=hyperframes >/dev/null)
    mkdir -p "$2/assets" "$2/compositions"
    printf 'node_modules/\n.hyperframes/\nrenders/\n' > "$2/.gitignore"
    echo "Made $2" ;;
  clip)
    [ $# -ge 3 ] || usage; need "$3"
    name=${4:-$(basename "${2%.*}")}; out="$3/assets/$name.mp4"
    [ ! -e "$out" ] || { echo "$out exists already; give another name" >&2; exit 1; }
    ffmpeg -v error -n -i "$2" -c:v libx264 -preset slow -crf 14 -g 12 -bf 0 -pix_fmt yuv420p -c:a aac -b:a 256k -movflags +faststart "$out"
    count() { ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets,r_frame_rate,width,height -of csv=p=0 "$1"; }
    echo "from: $(count "$2")"; echo "to:   $(count "$out")   (width,height,fps,frames)  $out" ;;
  open) need "$2"; hf preview "$2" --background ;;
  stop) need "$2"; hf preview "$2" --stop ;;
  status) need "$2"; hf preview "$2" --status ;;
  check) need "$2"; hf check "$2" 2>&1 | grep -v 'check: craft' ;;
  look) [ $# -ge 4 ] || usage; need "$2"; hf snapshot "$2" --at "$3" --no-end --keep --output "$4" ;;
  render)
    [ $# -ge 3 ] || usage; need "$2"
    [ ! -e "$3" ] || { echo "$3 exists already; use the next version number" >&2; exit 1; }
    hf render "$2" --output "$3" --quality "${4:-delivery}" ;;
  *) usage ;;
esac
