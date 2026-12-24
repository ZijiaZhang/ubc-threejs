# bash make.sh [rubble logs poles boulders cobbles wrack heaps bits]
# With names: model those shapes again, export and pack them all. Always: lay everything out on a/height.npy and on the stones of built/rows.bin,
# trace the light (LIGHT=0: take that of the nearest earlier row), fill the Blender file, write the index and check.
# Needs a/height.npy, a/inside.npy, built/rows.bin and built/walk.bin, woods/walk.bin, tools/shore/load/trails.json.
# SHORE = work folder (default: four above this file), WEB = the page in it, SITE = public folder of the site, PY = Python with numpy, scipy, embreex, BL = Blender 4.5.
T=$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd)); SHORE=${SHORE:-$(cd "$T/../../../.." && (pwd -W 2>/dev/null || pwd))}; export SHORE; WEB=${WEB:-$SHORE/web}; OUT=$SHORE/c/out
PY=${PY:-python}; BL=${BL:-blender}; mkdir -p $OUT/export $OUT/rows; set -e
if [ -n "$1" ]; then
  "$BL" -b --factory-startup -t 4 --python $T/ShoreThings.py -- $SHORE/blender/ShoreThings.blend "$@"
  rm -f $OUT/export/*.npz; "$BL" -b $SHORE/blender/ShoreThings.blend -t 4 --python $T/export.py -- $OUT/export
  $PY $T/pack.py $OUT/export $WEB/public/shore/things
fi
if [ "$LIGHT" = 0 ]; then $PY $T/place.py $OUT/rows; else
  $PY $T/place.py $OUT/rows --light      # trace.py takes heavy.lock by itself
fi
cp $OUT/rows/*.bin $WEB/public/shore/things/
"$BL" -b $SHORE/blender/ShoreThings.blend -t 4 --python $T/PlaceThings.py -- $OUT/rows.npz $SHORE/blender/ShoreThings.blend
cd $WEB; $PY tools/shore/load/merge.py; node tools/shore/load/verify.mjs public ${SITE:?set SITE to the public folder of the site}
ROOTS="$WEB/public;$SITE" node tools/shore/load/walk.mjs trails belt beach sea creek bridge breakwater stairs
