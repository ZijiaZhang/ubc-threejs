# The outer woods from the survey to public/outer/woods. sh make.sh [all]
# Needs the scratch folder of the outer map (survey, parts, occluders) and PY, a Python with numpy, scipy, shapely, embreex and PIL.
# all: also the ground heights, the plants and their far pictures. Afterwards: pack.py --index is run by files.py.
set -e; cd "$(dirname "$0")"; PY=${PY:-python}
[ "$1" = all ] && { $PY ground.py; $PY plants.py; }
$PY domain.py; $PY rows.py; $PY check.py; $PY floor.py; $PY light.py --samples ${SAMPLES:-48}; $PY files.py ${1:-rows pictures}
