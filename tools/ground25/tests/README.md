# Test bench of the ground

Compares two states of the site: the present one (`present` in `tools/ground25/local.json`,
a built site; its sources in `present_code`) and a run, a folder with `public/` and `src/` that
holds only changed files, as `run.py --area E --out DIR` writes it. The run is laid over the
present state. A file that is in neither is an error. Nothing is written into either.

    python bench.py E DIR                       all checks of area E, a few minutes each part
    python bench.py E DIR --only flood,walks    parts: files, heights, flood, walks, pictures
    python bench.py X DIR --box=x0,z0,x1,z1     a box of one's own under a new name
    python bench.py summary                     the last results of all areas in one table
    python selftest.py                          plants faults and looks whether they are found

Results go to `<tests>/E/`: `report.md` (pass or fail for every limit, places to look at, the
numbers against the raw survey), `report.json` (all places), `sheets/*.jpg` (left the present
state, right the run). Exit code 1 if a limit is broken. `--only` keeps the last result of the
other parts as long as it is of the same folder; after a new run into the same folder repeat all.
`GROUND25_JOBS=2` changes the number of processes (3).

A run of the whole campus can be given to every area; its files are read only once. With 3
processes on a busy machine the parts of one area took: files 15 s for the whole campus, heights 85 to
181 s, flood 65 to 174 s, walks 38 to 113 s, pictures 4 to 6 minutes including the wait for a browser.
A process of the flood takes up to 1.4 GB.

## Limits

| limit | how it is found |
|---|---|
| no newly unreachable patch over 0.2 m2 | `flood.py`: all places a visitor can stand, 0.2 m apart (0.8 m on open ground away from objects), with the steps between them by the page's walking code. Parts of 20 m2 and more in which one can get from every place to every other are compared level by level. Strips of a single cell are listed apart. An upper floor is followed across the squares, and what is cut off within 100 m of the border of the area is looked at again with the ground beyond it. Ground more than 60 m from any object is not flooded |
| no new stop on mapped ways, on the ways to doors | `walks.py`, `walk.mjs`: the page's walker is steered along every way of the map both ways, from 8 m in front to each door, and along straight random lines. A stop within 0.7 m of an old one is the same, within 2.5 m on the same walk it counts as moved |
| no new door step over 2 cm on level doors | `heights.py`: median level 0.25 to 1.05 m in front of the door against the sill in `doors/doors.json` |
| no paving, floor or step newly under soil by over 5 mm | seen from above on a raster of 6.25 cm; places from 0.02 m2 |
| no new gap over 1 cm | joints between pieces that were level (a slope of the change itself does not count); corners of the ground that were at one place; the lowest corners of every piece against what they stood on (2 cm if set into the soil) |
| no paving newly steeper than the survey by 10 points | slope over 1 m, against the raw survey and the present state; places from 0.25 m2 |
| rim | `rim.py`: corners shared with the ground of the shore, and open edges to the outside, do not move |
| room doors, start places | the project's own `tryDoors`, and the walker's landing at every start place |
| files | `files.py`: byte by byte only heights and normals differ; sizes and checksums in the lists are right; no building, no file of the shore or the outer map but the lists with checksums and the stand-in ground |

Heights are compared with the raw 2025 survey plus the offset of `map/lift.npy` (12.5 cm where
that file is missing), not with the target of the tool. Buildings with 0.5 m around them, and pits
and heaps of 2025, are left out there.

## What a run builds or takes out

Steps and walls that a run adds are files of their own (`props/<a>_<b>_<c>.bin`), named by a row at the
end of `props/index.json` and one in `props/cells/heights.json`; new beds likewise in `beds/index.json`.
The bench takes them as the top surface of the new state: what they cover is neither buried nor steep nor
apart, and the flood looks at squares they stand in in steps of 0.2 m. Corners lowered by more than 3 m
count as taken out; what stood on them must stand on something else. Both are listed in the report. The
bench does not judge the new pieces themselves (how foot and top meet the ground, open undersides); only
the walks, the flood and the pictures see that.

## Pictures

`views.py` chose the views once: start places, doors, missing steps, walls, two controls where
nothing should change, and the places with the largest change. They are in `<tests>/views/<A>.json`
and stay, because the pictures of the present state (`<tests>/before`) belong to them. More views:
`<tests>/views/<A>.more.json`, a list of `{"id", "name", "view": [x, z, yaw, pitch], "look"}` with
look day, dusk or phone. A picture counts once two in a row, half a second apart, agree: baked light
and reflections fade in after their files. Both pictures are taken from the eye height above the ground of their own
state. `python pictures.py before E` takes only what is missing.

A browser needs one of the three places `browser.1` to `browser.3` in the data folder. `pictures.py`
waits for one, `shoot.mjs` gives it back when it ends, also after an error. If a process was killed
from outside the folder stays: remove it only if it was yours.

## Pairs for steps and walls

    python pairs.py OUT <folder> A [--air] [--most N]
    python pairs.py OUT <folder> new-A07-1 W25-894

takes what `area.sh` built (OUT/report.json) from the walk in front of it at eye height: one jpg per place, left the
live site, right the run, with `--air` a cutting of the air photo with an arrow for the direction of view. The air photo
may not be passed on: keep these sheets out of the repository. Pictures of the live site are taken once per folder.

## Kept results of the present state

`<tests>/present`: `blocks.npz` (squares near objects), `flood.<A>.*.gz` (format in `flood.mjs`; `flood.<A>.json` lists them, later files replace squares of
earlier ones),
`ways|lines|doors.<A>.json` (the walks), `walk.<A>.<kind>.<sum>.gz` (their results), `rooms.<A>.json`,
`rim.npy` (x, y, z of the corners that stay). Delete a file to have it made again. When
`doors/doors.json` changes, the walks to doors of the present state are repeated by themselves.
