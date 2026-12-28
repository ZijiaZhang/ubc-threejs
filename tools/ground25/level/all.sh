#!/bin/bash
# Everything that makes the ground level, from the site to one overlay:
#   bash tools/ground25/level/all.sh <SITE> <OUT>
# SITE: public folder of the site, or several, best first ("a;b"); only read. Together they must hold what level.py needs
#   (ground, props, trees, beds, buildings, finishes/street-lamps.json, shore, places.json); beside one of them lie
#   the src/ and tools/ of the site, whose own code is used for the last steps.
# OUT/public and OUT/src: changed files only, to be laid over the site. OUT/run/1..3: the overlay of every step with its log.
#
#   1 level.py      even ground, and all that lies and stands on it  places/*.json
#   2 breaks.py     steps, walls and levels the model lacks        breaks/*.json
#   3 crossings.py  surfaces that go through one another
#   4 one overlay; addresses of the changed object files (props/thinned.bin), stand-in ground, src/step-pits.json, checks
# Levelling comes before the walls: breaks.py lays exact planes and eases them into the ground around. The other way round the
# levelling bends new ramps and walls, which its places do not know.
#
# A step whose site, code and places are as in the last run into the same OUT is not done again. FORCE=1 does all anew.
# JOBS: processes (3). PYTHON: the program, with numpy, scipy, shapely, embreex, pillow.
# UPTO=2: without the crossings, for a look at the places. ONLY="name ...": these places alone.
# BARRIERS=1: railings and walls that stop a visitor are found anew (long), needed when things were taken away.
set -eo pipefail
SITE=$1; OUT=$2
[[ -n $SITE && -n $OUT ]] || { sed -n 2,21p "$0"; exit 1; }
L=$(cd "$(dirname "$0")" && { pwd -W 2>/dev/null || pwd; })
mkdir -p "$OUT/run"; OUT=$(cd "$OUT" && { pwd -W 2>/dev/null || pwd; }); RUN=$OUT/run
P=${PYTHON:-$(node -p "try{JSON.parse(require('fs').readFileSync('$L/../local.json')).python??'python'}catch{'python'}")}
"$P" -c 'import numpy, scipy, shapely, embreex, PIL' 2>/dev/null || { echo "$P lacks numpy, scipy, shapely, embreex or pillow: name another with PYTHON="; exit 1; }
export JOBS=${JOBS:-3} PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
t0=$(date +%s)
say() { echo "== $(( $(date +%s)-t0 )) s  $*"; }
# the folder of the site that has the code
ROOT=
IFS=';' read -ra LAYERS <<< "$SITE"
for q in "${LAYERS[@]}"; do [[ -z $ROOT && -f $q/../tools/walk-world.mjs && -f $q/../src/walk.js ]] && ROOT=$(cd "$q/.." && { pwd -W 2>/dev/null || pwd; }); done
[[ -n $ROOT ]] || { echo "no folder of SITE has src/ and tools/ beside it"; exit 1; }

# step <number> <name> <files its result hangs on> -- <command>
step() {
  local n=$1 name=$2 files=() k; shift 2
  while [[ $1 != -- ]]; do files+=("$1"); shift; done; shift
  k=$("$P" "$L/overlay.py" key "$SITE" "$(cat "$RUN"/$((n-1)).key 2>/dev/null || echo first)" "only $ONLY" "$L"/{scene,files}.py "$L"/../codec.py "${files[@]}")
  if [[ -z $FORCE && -f $RUN/$n.key && $(cat "$RUN/$n.key") == "$k" ]]; then say "$name: as before"; return; fi
  rm -f "$RUN/$n.key"
  say "$name"
  "$@" > "$RUN/$n.log" 2>&1 || { tail -20 "$RUN/$n.log"; echo "$name FAILED, see $RUN/$n.log"; exit 1; }
  tail -1 "$RUN/$n.log"
  echo "$k" > "$RUN/$n.key"
}
T=("$L"/{level,relief,along,surface,pieces}.py)
S1="$RUN/1/public;$SITE" S2="$RUN/2/public;$RUN/1/public;$SITE"
step 1 "even ground" "$L/places" "$L/doors.json" "${T[@]}" -- "$P" "$L/level.py" build "$SITE" "$RUN/1" --jobs "$JOBS" ${ONLY:+--only $ONLY}
step 2 "steps and walls" "$L/breaks.py" "$L/breaks" "${T[@]}" -- "$P" "$L/breaks.py" build "$S1" "$RUN/2" --jobs "$JOBS"
mkdir -p "$RUN/tmp"
if [[ ${UPTO:-3} -lt 3 ]]; then rm -rf "$RUN/3" "$RUN/3.key"; else
step 3 "crossings" "$L"/{crossings,apart,layers}.py "$L/crossings.json" "${T[@]}" -- "$P" "$L/crossings.py" build "$S2" "$RUN/3" --jobs "$JOBS" --work "$RUN/tmp"
fi
rm -rf "$RUN/tmp"

say "one overlay"
"$P" "$L/overlay.py" join "$OUT" "$SITE" "$RUN/1" "$RUN/2" "$RUN/3"
"$P" "$ROOT/tools/campus/fewer/address.py" "$OUT/public;$SITE" "$SITE" "$OUT/public"
say "stand-in ground"
node "$ROOT/tools/ground25/steps/standin.mjs" "$OUT/public" "$ROOT/public" --write | tail -2
# node tools of the site, on the site with the overlay
over() { ROOT=$ROOT LAYERS="$OUT/public;$SITE" TO=$OUT node --import "file:///$L/over.mjs" "$ROOT/tools/$@"; }
if [[ -n $BARRIERS ]]; then say "railings and walls that stop a visitor"; over bake-covered.mjs | tail -3; rm -rf "$OUT/work"; fi
say "hollows below steps"
over ground25/steps/pits.mjs --write
"$P" - "$OUT" "$SITE" <<'EOF'
import sys
from pathlib import Path
out, site = Path(sys.argv[1]), sys.argv[2].split(';')
a = out/'src/step-pits.json'
b = next((Path(p)/'../src/step-pits.json' for p in site if (Path(p)/'../src/step-pits.json').is_file()), None)
if a.is_file() and b and a.read_bytes().split() == b.read_bytes().split():
    a.unlink()
EOF
say "checks"
R=0
"$P" "$L/overlay.py" check "$OUT" "$SITE" || R=1
[[ -f $RUN/2/walk/walk.json ]] && { over ground25/steps/walk.mjs "$ROOT" "$OUT/public" "$RUN/2/walk" > "$RUN/walk.log" 2>&1 || true; echo "walks over the new steps and against the new walls: $(grep -c '"ok":true' "$RUN/walk.log" || true) good, $(grep -c '"ok":false' "$RUN/walk.log" || true) not, see $RUN/walk.log"; }
for t in new-steps-test ground-walk-test covered-test; do
  over $t.mjs > "$RUN/$t.log" 2>&1 && echo "$t: good" || { R=1; echo "$t FAILED: $(grep -m1 -i 'error' "$RUN/$t.log")"; }
done
rm -rf "$OUT/work"
say "done"
exit $R
