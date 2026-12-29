#!/usr/bin/env bash
# names of 5-man tables whose .rtbw and .rtbz both exist and have not changed for 60 seconds
d=@SHARED@/tb/men5
now=$(date +%s)
for w in "$d"/*.rtbw; do
  [ -e "$w" ] || continue
  z=${w%.rtbw}.rtbz
  [ -e "$z" ] || continue
  if (( now - $(stat -c %Y "$w") > 60 && now - $(stat -c %Y "$z") > 60 )); then basename "${w%.rtbw}"; fi
done
