#!/bin/bash
# Areas one after the other, each until nothing that is built fails:
#   bash tools/ground25/areas.sh <OUT> A B ..        results in OUT/A, OUT/B ..; two calls may go at the same time
# area.sh, then steps/leave.py: what does not pass goes into steps/left-out.json, steps/ground.py keeps its ground as on
# the live site, and the area is made again without it. TURNS (3) = how often at most; HAVE=1: the first area is there.
set -o pipefail
OUT=$1; shift
cd "$(dirname "$0")"
P=${PYTHON:-$(node -p "JSON.parse(require('fs').readFileSync('local.json')).python ?? 'python'")}
D=$(node -p "JSON.parse(require('fs').readFileSync('local.json')).data")
export PYTHONIOENCODING=utf-8
for A in "$@"; do
  for ((n=1; n<=${TURNS:-3}; n++)); do
    log=$OUT/$A.turn$n.log
    if [[ -n $HAVE ]]; then unset HAVE; else bash area.sh "$A" "$OUT/$A" > "$log" 2>&1 || { echo "$A turn $n FAILED, see $log"; break; }; fi
    cp "$OUT/$A/report.json" "$OUT/$A.turn$n.json"
    "$P" steps/leave.py "$A" "$OUT/$A" > "$OUT/$A.turn$n.left.txt" 2>&1 || { echo "$A leave.py FAILED"; tail -3 "$OUT/$A.turn$n.left.txt"; break; }
    echo "$(date +%H:%M) $A turn $n: $(grep -o '{"area".*' "$log" | tail -1) $(tail -1 "$OUT/$A.turn$n.left.txt")"
    grep -q ' 0 left out' "$OUT/$A.turn$n.left.txt" && break
    until mkdir "$D/build/ground.lock" 2>/dev/null; do sleep 2; done
    "$P" steps/ground.py > "$OUT/$A.turn$n.ground.txt" 2>&1 || echo "ground.py FAILED after $A"
    rmdir "$D/build/ground.lock"
  done
done
