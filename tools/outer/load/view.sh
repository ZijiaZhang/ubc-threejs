# See single objects of your package in the page, without touching anybody's files:
#   bash tools/outer/load/view.sh <letter d|e|f> <picture name> '<only>' [light] [desk|phone] [webgpu|original] 'name|x z yaw pitch' ...
# <only> is a list for pack.py like 'homes/06*,edges/h12*', or '' for all parts that are there. Without a view it only packs and
# prints a place to look from for every object (12 at most). Output: S/outer/<letter>/pics/<picture name>.png
# BUILD=0 keeps the last build, PACK=0 the last packed tiles, PARTS=<folder> takes the objects from another folder than S/outer/parts.
S=${SCRATCH:-$(cd "$(dirname "$0")/../../../../.." && (pwd -W 2>/dev/null || pwd))}; W=$S/outer/web; l=$1 n=$2 only=$3; shift 3
light=sun mode=desk render=webgpu
while [ $# -gt 0 ] && [[ $1 != *'|'* ]]; do case $1 in sun|gold|night) light=$1;; desk|phone) mode=$1;; webgpu|original|webgl2) render=$1;; esac; shift; done
D=$S/outer/$l; mkdir -p "$D/view" "$D/pics"
[ "$PACK" = 0 ] || python $W/tools/outer/load/pack.py --parts "${PARTS:-$S/outer/parts}" --out "$D/view/outer" ${only:+--only "$only"} || exit 1
[ $# -gt 0 ] || exit 0
[ "$BUILD" = 0 ] || ROOT=$W node $S/kit/build.mjs "$D/dist" || exit 1
DIST="$D/dist" OVERLAY="$D/view;$W/public;$S/shore/web/public" bash $S/outer/pics.sh "$D/pics/$n" $light $mode $render "$@"
