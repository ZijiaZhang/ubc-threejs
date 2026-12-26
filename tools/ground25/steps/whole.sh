#!/bin/bash
# Everything on one ground: bash tools/ground25/steps/whole.sh <OUT>        about 40 minutes with 4 processes
# run.py --all makes the ground of the whole campus, then the flights and walls of A to H are built one area after the
# other, each on the result of the one before. The single areas (area.sh) must be good before: nothing is left out here.
# FROM=G goes on at area G after a stop. Result: OUT/public and OUT/src, to be laid over the site, and OUT/<A..H>.json
# (report.json of every area).
set -e
OUT=$1; [[ -n $OUT ]] || { sed -n 2,6p "$0"; exit 1; }
cd "$(dirname "$0")/.."
P=${PYTHON:-$(node -p "JSON.parse(require('fs').readFileSync('local.json')).python ?? 'python'")}
export JOBS=${JOBS:-4} PYTHONIOENCODING=utf-8
mkdir -p "$OUT"
[[ -n $FROM ]] || "$P" run.py --all --out "$OUT/ground" --jobs "$JOBS" --no-check > "$OUT/ground.log" 2>&1
from=$OUT/ground
for A in A B C D E F G H; do
  [[ $A < ${FROM:-A} ]] && continue
  mkdir -p "$OUT/$A/run"
  if [[ $A != "$FROM" ]]; then
    mv "$from/public" "$OUT/$A/run/public"
    [[ ! -d $from/src ]] || mv "$from/src" "$OUT/$A/run/src"
  fi
  SKIP=run bash area.sh "$A" "$OUT/$A" > "$OUT/$A.log" 2>&1
  cp "$OUT/$A/report.json" "$OUT/$A.json"
  echo "$(date +%H:%M) $(grep -o '{"area".*' "$OUT/$A.log" | tail -1)"
  from=$OUT/$A
done
mv "$from/public" "$OUT/public"
[[ ! -d $from/src ]] || mv "$from/src" "$OUT/src"
echo "$(date +%H:%M) done"
