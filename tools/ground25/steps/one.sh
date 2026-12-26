#!/bin/bash
# New flights and walls on the finished site, all else stays as it is, about 20 seconds:
#   bash tools/ground25/steps/one.sh <A..H> <OUT> <site[;site]> <id> [<id> ..]
# The things stand in the measured list or in added.json, a flight also in places/<A..H>.json (steps/measured.py writes
# them). <site> = public folder of the state they go into; of several folders the first one that has a file counts. It
# is only read. OUT/public = changed files, to be laid over it; new files get the next free numbers. One place after the
# other: each result holds the lists of the whole campus.
set -eo pipefail
[[ $1 =~ ^[A-H]$ && -n $4 ]] || { sed -n 2,8p "$0"; exit 1; }
cd "$(dirname "$0")/.."
PYTHON=${PYTHON:-$(node -p "JSON.parse(require('fs').readFileSync(process.env.GROUND25_LOCAL ?? 'local.json')).python ?? 'python'")}
export PYTHON PYTHONIOENCODING=utf-8
"$PYTHON" steps/one.py "$@"
GROUND25_LOCAL=$2/local.json SKIP=run MORE=1 bash area.sh "$1" "$2"
