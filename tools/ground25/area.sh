#!/bin/bash
# One area with everything that is built in it, about 5 minutes with 4 processes:
#   bash tools/ground25/area.sh <A..H> <OUT>
# OUT/public (and OUT/src) = changed files, to be laid over the site; OUT/report.json = one row per flight and wall.
# OUT/run is kept: a second run into the same OUT works out only what has changed. Every check runs once.
# PYTHON or the key "python" of local.json names the program, JOBS the number of processes (4), SKIP=run takes the
# ground of the last run again.
set -eo pipefail
A=$1; OUT=$2
[[ $A =~ ^[A-H]$ && -n $OUT ]] || { sed -n 2,8p "$0"; exit 1; }
cd "$(dirname "$0")"
ROOT=$(cd ../.. && { pwd -W 2>/dev/null || pwd; })
P=${PYTHON:-$(node -p "JSON.parse(require('fs').readFileSync('local.json')).python ?? 'python'")}
export JOBS=${JOBS:-4} PYTHONIOENCODING=utf-8
mkdir -p "$OUT/run"
t0=$(date +%s)
step() { echo "== $(( $(date +%s)-t0 )) s  $*"; }
if [[ $SKIP != run ]]; then step ground; "$P" run.py --area "$A" --out "$OUT/run" --jobs "$JOBS" --no-check; fi
step site; "$P" steps/area.py begin "$A" "$OUT"
W=$OUT/steps
node steps/world.mjs out "$OUT/site" "$(cat "$W/box")" "$W"
step flights; "$P" steps/flights.py "$A" "$W" "$OUT/site" "$OUT/built" > "$W/flights.txt" 2>&1 || { tail -15 "$W/flights.txt"; echo "FLIGHTS FAILED, the area goes on without them"; }
"$P" steps/area.py next "$OUT"
step walls; "$P" steps/walls.py "$A" "$W" "$OUT/site" "$OUT/built" > "$W/walls.txt" 2>&1 || { tail -15 "$W/walls.txt"; echo "WALLS FAILED, the area goes on without them"; }
"$P" steps/area.py join "$OUT"
step paving; "$P" steps/paving.py "$A" "$OUT" > "$W/paving.txt" 2>&1 || { tail -15 "$W/paving.txt"; echo "PAVING FAILED, old paving stays as the builders left it"; }
tail -1 "$W/paving.txt"
step files; node steps/world.mjs in "$OUT/site" "$W" "$OUT/built"
"$P" steps/area.py finish "$A" "$OUT"
step walks
for ((i=0; i<JOBS; i++)); do node steps/walk.mjs "$ROOT" "$OUT/public" "$W/walk$i" > "$W/walk$i.txt" 2>&1 & done
wait
step report; "$P" steps/area.py report "$A" "$OUT"
step done
