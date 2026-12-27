# The meshes that the scripts of groups 3, 10, 17 and 24 start from, made again:
#   bash inputs.sh <tool folder> <public folder> <finished automatic far versions>
# Then blender -b --factory-startup -P <CODE>/build.py for each, with START=<the folder glb made here>.
T=$1; P=$2; A=$3; here=$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd)); base=$here/base
[ -d "$base" ] || cp -r "$A" "$base"
b() { l=$1; shift; (cd "$T" && node tools/lod/buildings.mjs --from "$P" --out "$base" --table tools/lod/buildings.json --workers 2 --free --set least=$l "$@"); }
b .006 BOT3; b .0063 ECHO; b .009 IONA FNLH; b .0095 THRY CRSW SAL1; b .0105 ARGE ARGW; b .012 PACC
cd "$here" && mkdir -p glb && BASE=$base node seen.mjs BOT3 ECHO IONA FNLH THRY CRSW SAL1 ARGE ARGW PACC ACEN WSTR LGCY SOMS
