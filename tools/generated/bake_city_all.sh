#!/bin/sh
# Bakes the named city models one after another (one Blender at a time), then renders them.
# sh art_src/generated/bake_city_all.sh LOGDIR name1 name2 ...   (names as in city_models.json)
cd "$(dirname "$0")/../.."
B="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
LOG="$1"; shift
mkdir -p "$LOG"
for n in "$@"; do
  "$B" -b --factory-startup -P art_src/generated/bake_city.py -- "$n" > "$LOG/$n.log" 2>&1
  r=$(grep '^RESULT ' "$LOG/$n.log")
  if [ -n "$r" ]; then echo "$r" >> "$LOG/results.jsonl"; echo "OK $n"; else echo "FAIL $n"; grep -E "Error|Traceback" "$LOG/$n.log" | head -3; fi
done
