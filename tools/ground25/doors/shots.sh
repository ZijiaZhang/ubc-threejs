#!/bin/sh
# Pictures of doors with the present site: shots.sh <name> <door> ...   (takes one of the two browser slots)
here=$(dirname "$0"); name=$1; shift
data=$(node -p "JSON.parse(require('fs').readFileSync('$here/../local.json')).data"); out="$data/doors/w/shots/$name"
mkdir -p "$out"; "${PYTHON:-python}" "$here/views.py" "$out/targets.json" "$@" && node "$here/../tests/aim.mjs" "$out/targets.json" "$out/aimed.json" || exit 1
node -e "const f=require('fs'),r=JSON.parse(f.readFileSync('$out/aimed.json'));for(const q of r){q.view??=q.tries?.[0]?.view;delete q.tries;if(q.bad)console.log(q.name,q.bad)}f.writeFileSync('$out/views.json',JSON.stringify(r.filter(q=>q.view)))"
for k in $(seq 200); do
  for s in 1 2; do mkdir "$data/browser.$s" 2>/dev/null && slot=$s && break 2; done
  sleep 3
done
[ -n "$slot" ] || { echo "no browser slot"; exit 1; }
trap 'rmdir "$data/browser.$slot"' EXIT
node "$here/../tests/shoot.mjs" "${SITE:-before}" "$out" "$out/views.json"
