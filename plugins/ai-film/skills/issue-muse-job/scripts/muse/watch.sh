#!/bin/zsh
# watch.sh <expected output file>: look at Muse every 3 minutes until the file is saved and Muse has finished its report
D=${0:a:h}; F=$1; quiet=0; START=$(date +%s)
for i in {1..25}; do
  sleep ${2:-170}
  T=$(python3 "$D/muse.py" 3000); NEW=$(echo "$T" | awk '/statictext  You:/{b=""} {b=b"\n"$0} END{print b}')
  busy=no; echo "$T" | grep -qE "button .* (Stop task|Stop)$" && busy=yes
  have=no; [ -s "$F" ] && have="yes $(stat -f '%Sm' -t %T $F)"
  echo "$(date +%T) busy=$busy file=$have"
  echo "$NEW" | grep -q "video limit\|generation limit" && { echo "VIDEO LIMIT"; break; }
  [ "$busy" = no ] && [ "$have" != no ] && break
  [ "$busy" = no ] && quiet=$((quiet+1)) || quiet=0
  [ $quiet -ge 6 ] && { echo "QUIET too long"; break; }
done
echo "$NEW" | grep -vE "combobox|Reply|React|radio|switch" | sed '1,/Copy response/d' | head -80 | cut -c1-1200
