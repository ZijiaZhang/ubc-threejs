#!/bin/bash
# The whole judgement again after a new version of the map part, about 8 minutes with two
# processes: PYTHON=... bash tools/ground25/steps/all.sh <data>/steps/w
# (the present ground in w/now.f32 and w/now.k and the objects in w/things.* come from dump.mjs)
cd "$(dirname "$0")" && P=${PYTHON:-python}
$P bulk.py && $P worse.py && $P judge.py && $P hold.py && $P lists.py && COMBINED=1 $P bulk.py after && $P worse.py after && $P needs.py && $P batch.py && node world.mjs size ../../../public "$1/batch"
