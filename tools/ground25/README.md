# ground25: the campus ground to the 2025 heights

Moves the ground of the site, and all that stands on it, to the provincial height survey of 2025.
Only heights and normals change. Number and order of corners and triangles, plan positions and
colours stay as they are, so the baked light still fits. Buildings never move.

| folder or file | what it does |
|---|---|
| `map/` | how far the ground has to move, per 0.5 m cell |
| `inventory/` | which corner of `public/props` belongs to which thing, and how the thing follows |
| `doors/` | the ground in front of every door |
| `steps/` | places where the right height needs steps or a wall |
| `decisions/A.json` .. `H.json` | hand decisions, one file per area |
| `decisions/built.json` | the ground beside steps and walls that are built, made by `steps/ground.py`, never by hand |
| `decisions/far.json` | places that wait for a later round: the ground keeps its present height |
| `area.sh` | one area with everything that is built in it, in one go |
| `areas.sh` | the same for several areas; what fails is left out |
| `steps/left-out.json` | flights and walls that are not built because they failed, with the reason |
| `settings.json` | start commit, areas, distances, limits of the check |
| `local.json` | folders outside the repository, git-ignored |
| `run.py`, `check.py` | build and measure |
| `cache.py`, `things.py`, `decisions.py`, `field.py`, `build.py`, `rest.py` | parts of run.py |
| `codec.py`, `codec.mjs`, `area.mjs`, `shape.mjs`, `shown.mjs` | file formats, lists of files, the ground as the page shows it |

## Run

    python tools/ground25/run.py --area E --out DIR        what touches area E, into the overlay DIR
    python tools/ground25/run.py --all                     everything, then copied into public/ and src/
    python tools/ground25/run.py --all --out DIR           everything, only into the overlay DIR
    python tools/ground25/check.py DIR                     the check alone (run.py ends with it)
    python tools/ground25/check.py DIR --area E            one area of a full run, into check-E.json

`--jobs N` sets the number of processes (3 for an area, 10 for all). Every file is read from the start
commit, never from the working copy, so a run does not depend on earlier runs and gives the same bytes again.

`--all` without `--out` works in `tool/all` of the data folder. After the check it copies the changed files into the
working copy and puts files that an earlier run had changed, and this one does not, back to the start commit. Typed
levels of an earlier run (`placed.json`, commit it with the result) are taken back first. Commit or drop other
changes to these files before.

An area run writes only below `DIR`: `DIR/public` and `DIR/src` hold the changed files and nothing else (lay
them over the site), `DIR/work` what the run knows. Use one `DIR` per area and keep it: a second run with the
same `DIR` works out only the tiles of the field that an entry has changed. It needs about 200 MB. Several runs may go at the same
time; they share the cache, which the first of them makes. The change is full up to 16 m outside the area
and ends 26 m outside it; every file there is written, so the overlay fits together at its border. All decision
files count in every run. Inside the area an area run and the full run give the same heights, apart
from things that reach over the border.

`DIR/work/check.json` has every number of the check and all places (`what`, `x`, `z`, `much`, `text`).
`DIR/work/groups.json`: `values` = move of every rigid group, `uneven` = groups with uneven change below them
`[id, follow, move, lowest, highest difference]`, `parts` = parts of split groups.

## One area with its steps and walls

    bash tools/ground25/area.sh A OUT

runs the ground of the area, lays it over the present site, calls `steps/flights.py`, `steps/walls.py` and
`steps/paving.py`, writes the files, walks every flight up and down and against every wall, each once. `OUT/public`
and `OUT/src` are the result, to be laid over the site; `OUT/report.json` has one row for everything in the measured
list: built, foot and top (ground right before the first and behind the last step against the steps, cm), walkable, or
why not. For walls `through` names the places where one gets through. `SKIP=run` takes the ground of the last run again
when only flights or walls changed.
After a new measured list or new wishes of the walls: `python steps/walls.py ground <data>/build/walls-ground.json`,
then `python steps/ground.py`.

`python steps/leave.py A OUT [--see]` finds what does not pass (a gap of more than 2 cm at foot or top, no lane that can
be walked, in a building, more than 0.7 m above held ground behind its top, where the paving would climb to it as a
mound, a wall one gets through or whose ground is more than 1 m off) and writes it into
`steps/left-out.json` with the reason. Nothing in that list is built, and `steps/ground.py` keeps its ground as on the
live site. To try such a thing again, take its line out. `bash tools/ground25/areas.sh OUT A B ..` does all of it by
itself: area, leave.py, ground.py and the area again.

Where the ground as built lies more than 6 cm off the measured level of a foot or a top, `steps/flights.py` bends it
there. Right outside the line it lies at the level; all around moves along, every corner by what it is off itself and
never by more than the line is, eased out over 15.6 times the difference (2.5 m at least, 8 m at most: no steeper than
12 %, `STEEP`). Old paving that lay on that ground and the plants move by the same rule, so nothing is cut along the
sides of the flight. Nothing moves at a building, under other flights or where they laid their pieces. A building
straight before the line, or beside it with open ground between (not a wall the steps run along), leaves no room:
where the bend would get steeper than 30 % before its wall (`FOLD`), the flight is not built and `leave.py` lists it
with that reason. `log.json` has `ground_bent` and `eased_over` (m) for every bent flight.

`bash tools/ground25/steps/whole.sh OUT` makes the one result for the whole campus when all areas are good: the ground
of everything, then the flights and walls of A to H one area after the other on the same result. The results of single
areas cannot be laid over one another, each writes the lists of files and the tables of the whole campus anew.

### One thing on the finished site

A few flights or walls can be added, taken away or changed without building the campus again. All else stays byte for
byte, also the small things that were laid over the steps later.

- New: `bash tools/ground25/steps/one.sh A OUT <public folder of the site> <id> [<id> ..]`, about 20 seconds.
- Away, or in another look: build the area twice on the ground of the last whole build (`SKIP=run bash
  tools/ground25/area.sh`, with a copy of `OUT/run` of that build), once with the tools as published and once with the
  change. Then `node tools/ground25/steps/carry.mjs OUT1 OUT2 <public folder of the site> <overlay> x0,z0,x1,z1` lays the
  difference inside the box into the files of the site.

- Lawn that ends in a step or a hole beside them, because the ground went down further than the pieces of lawn reach: write
  the place into `steps/lawns.json` and run `node tools/ground25/steps/lawn.mjs <public folder of the site> <overlay>`. It
  adds pieces to `ground/cells/laid.bin` only. (Behind a low free wall it is the key `lawn` in `walls.json`.)

All of them write an overlay and never into the site. Take one place after the other, each on the result of the one before,
because every result holds the lists of files of the whole campus. Afterwards run `steps/pits.mjs --write` and
`tools/new-steps-test.mjs`. `steps/ground.py` renews `decisions/built.json` for the next whole build.
What is new stops a visitor by itself, if it stands more than about 0.32 m above the ground. What is taken away still holds
people up in `public/ground/barriers.bin`, until `node tools/bake-covered.mjs` has run in a checkout with all data.

`steps/added.json` holds what was found after the measured list, in the same form; every step reads it as a part of that
list. Places, plan sizes and levels come from the photo and the survey of 2025 there too. What was only seen by eye,
such as the number of risers or a rail, is named in `estimated by eye`.

`node tools/ground25/steps/standin.mjs OUT/public <live public> --write` comes last, after the small things. The 8 m
stand-in ground (both `base.bin`), which the page draws 0.4 m lower while a sector is not complete, is written by
`run.py` only: flights and walls lower the ground again after it, and the old ground would stand in the new steps as a
mound for everybody who arrives there directly. The step lets the squares go down where the grid would come through the
ground of the cells (with the pieces of `laid.bin`) more than on the live site, and renews the entry of
`ground/base.bin` in `shore/index.json`. `<live public>` is the public folder of the state the result was made from.
The checksums of the cells the beach cuts (`shore/ground/faces.json`) are not renewed by flights and walls either:
`node tools/shore/load/verify.mjs` names the cells whose checksum has to be written anew.

`node tools/ground25/steps/pits.mjs --write`, run in the checkout that has the finished result in `public/`, makes
`src/step-pits.json` anew: the square metres where the ground lies more than a step below the flights and the laid
paving. The page uses it for as long as one of these files is on its way: the walker waits in front of such a square
instead of going down into the hollow (`awaited` in `src/props.js`), and the file goes to the front of the line. Run it
after every change to flights, laid paving or the ground below them, and then `node tools/new-steps-test.mjs`. The
files `props/0_900` to `0_949` and `1_900` to `1_949` keep their walking faces on a phone too for as long as they are
loaded; a new range of files that stands over dug out ground has to be added to `solid` in `src/props.js`.

Beside a flight and behind a wall the ground goes down, and what lay there is laid again at its old height. Paving is
laid as an object. Lawn, garden beds and earth are not: an object has neither the grass blades nor the colour of the
lawn beside it. Their pieces go into `ground/cells/laid.bin` (`codec.mjs`, `laid`), a table of the whole campus like the
lists of files, and the page lays them into the ground cell itself (`openGround` in `src/open-ground.js`, loaded by
`src/terrain-cells.js`): before the triangle they lie over, with its surface, its verge and its place in the baked
light, so that walkers and the roots of the grass find them first and the file of the cell keeps its corners. Earth at
a planted wall on a lawn gets the surface of a garden bed. Which surface is laid how follows the page (`KIND` in
`steps/lib.py`): the dark grass of kind 2 is lawn and the bark mulch of kind 1 a bed, both laid into the ground; only
the gravel of kinds 9 and 10 is laid as a gravel object. Where two flights lay the same piece of lawn at two heights,
the upper one is seen and the one laid first is walked on. A site without that file is drawn as before. The test bench
and `tests/pairs.py` draw the page from the sources in `present_code`: they show laid ground only if that checkout has
these two files of this branch. `tools/verify-site.mjs` and the export for a light bake (`tools/campus/atlas_meshes.py`)
do not know the file yet.

Asphalt is laid as an object with the finish of loose paving that carries (11) in one colour (`ASPHALT` in
`steps/lib.py`), each piece with a corner in its middle: a plain finish gets the scan of cast concrete with the marks of
its formwork from the page and never the baked light of the ground, and came out pale, brownish and striped beside the
asphalt of the ground. The grain is finer than that of the ground's asphalt; outside the plan of the ground's baked
light the piece has the light of the probes.

`steps/paving.py` (called by area.sh after both builders) lets the old paving follow what they made of the ground. Where
they move the ground or lay pieces of its own kind, every loose thing that lay on it (bricks, concrete walks, slabs,
covers, kerbs) moves by the change of what is on top below each of its corners, so brick stays brick and concrete stays
concrete and the laid pieces of the ground stay hidden below it as the ground was. A face that cannot follow, because the
outline of steps, of a cheek or of a wall runs through it or because the ground under a face longer than 0.3 m changed
unevenly since the live site (by more than 8 mm off the plane through its corners; asked only within 3 m of what the
builders did, of its shape and not of its box, further along a road the faces stay as the run left them), goes down
and is laid again with
its own colour and finish, in pieces of 0.45 m at most and smaller where the surface bends, cut along that outline:
these pieces are new files `props/0_<940 + area>_<n>.bin`. They lie as high above what is on top as the face lay above
the ground at its corners; where the live site showed the face although its corners lay a centimetre in the ground,
they lie 6 mm above what is on top (`FLOOR`), so that paving one saw is not laid under the ground. Paving that the
ground of the live site hid stays hidden, also where the run alone would let it come through. A paver, slab or cover is never torn, it follows whole or
all of it is laid again; a kerb or the bar of a drain stays whole or goes whole. A corner of a large piece goes down only
where every face above it that looks up is laid again: a face that stays keeps its corners, so none hangs by one and
opens a hole. Pieces laid again have no page of the
baked light, like the steps themselves: they are lit by the coarse light of the ground until the light is baked anew.
`OUT/steps/paving.txt` and `paving.json` have the numbers. A file of old objects that cannot be worked out stays as the
builders left it; the others are done, and the last line of `paving.txt`, which area.sh prints, says `PAVING FAILED`
with the names (`failed` in `paving.json`). In `steps/whole.sh` an area works on the result of the areas before it:
corners of a long piece that such an area took out or put under the paving it laid again do not count when the pass
asks whether the piece lies on the ground, so a walk that runs from one area into the next follows in both. `steps/roots.py` takes the pieces laid again as ground, as it
does with everything else that is laid. Lawn and earth that the builders laid into the ground itself (`laid.f32` of the
work folder) count as laid for this pass like their objects: what lay on them keeps its height.

`steps/roots.py` (called by area.sh) lets shrubs, trees and bed plants follow the ground that flights and walls moved.
`steps/landing.py` (called by area.sh too) writes `landing` into `places.json` for destinations of the menu that lie on
paving laid above the ground: without that height one lands in the hollow below it. A spot picked on the map
has no such height: `src/walk.js` takes the highest surface there from which a straight way of steps, 15 m at most,
leads down to open ground, and else the ground as before. `node tests/landing.mjs <public of a run | ->` lets the
walker of before and the present one arrive at points on the new objects and all over the campus, without a browser.

`python tests/pairs.py OUT <folder> A [--air] [--most 8]` puts live site and run side by side at every place that was
built, or at the most visited ones. `python steps/summary.py A OUT page.md <folder>` writes what is built, left out and
looks wrong (`looks.json` in that folder, by hand) on one page.

## local.json

`data` (folder with `map/ inventory/ doors/ steps/`, and `tool/` for the cache), `survey` (folder with
`ground25.npy` and `grid.json`). `measured` (list of the steps and walls), `present` (the built live site), `python` (program for area.sh), `air` (folder with
photo.py, only for `pairs.py --air`). Optional: `map`, `inventory`, `doors`, `decisions`, `cache` when they
lie elsewhere, `settings` (values that replace those of settings.json). `GROUND25_LOCAL` names another file.
The other keys belong to the scripts in the subfolders.

## Decisions

All entries of all files count wherever they lie; an area file is only the place to write them. Metres, web
frame: x east, z south, y up. Polygons are lists of `[x, z]`. Extra keys inside an entry (`why`, `seen`, `ids`)
are kept and not read.

| key | entry | effect |
|---|---|---|
| `hold` | `{name, polygon, value, reach, why, needs}` | the ground in the polygon keeps its present height, or moves by `value` as one piece. The change around it eases in over `reach` metres; without `reach` it follows the difference, 2 to 16 m. With `needs` (`steps`, `wall`) the place goes to the list of missing steps and walls |
| `release` | `{name, polygon, reach, why}` | lifts a hold of the map: the ground follows 2025 (`change_wanted.npy`) in the polygon and eases out over `reach` metres around it (2). For places that have their steps or wall now; beside walls it may fall steeply there. Things that stay (follow `set`) still hold the ground below them: give them a `groups` or `split` entry too. With `lists` proposals (entries with `from`) end there as well, except floors |
| `sides` | `{name, polygon, line, across, reach}` | the ground beside a flight or wall: in the polygon it takes the levels of the line (`[x, z, y]`, between them evenly), changed by `across` per metre from it, right up to the polygon's edge, so that a jump stays a jump. Things that stay, holds and doors win |
| `levels` | `{name, polygon, level, reach}` | the ground gets this level (y) |
| `groups` | `"id": {value, reach, free, why}` | a rigid thing moves by `value`, a number or `"ground"`: as one by the median change below it, as things with follow `stand` do anyway; `free`: the ground below does not take part |
| `split` | `"id": "levels"`, `"pieces"` or a list `{name, as, polygon, value}` | takes a thing apart: steps of a flight, every piece, or the pieces with their middle in the polygon, `as` `stand` (a thing of its own) or `mass` (loose) |
| `doors` | `"id": "stay"`, `"map"` or a level | the ground in front of the door, instead of `action` in doors.json |
| `doors_as_the_map` | `[id]` | short for `"map"` |
| `door_places` | `"id": [x, z, out_x, out_z, sill]` | where the model has the door |
| `terraces` | `{name, polygon, level}` | floor below a roof, stays at this level |
| `banks` | `{name, polygon}` | a planted bank between two paved levels carries the whole difference |
| `new_buildings` | `[code]` | newer than the old ground: around them the level counts, not the change |
| `typed` | `"src/file.js": [[old text, new text]]` | levels typed in the sources; the old text must be there once |
| `needs` | `{name, x, z, needs, why}` | another place for the list of missing steps and walls |

What wins where entries meet: things and floors that stay, then holds, then levels of doors, then the map.
A corner of the ground belongs to all triangles around it, so a hold reaches at least to their other corners.

`python tools/ground25/decisions.py` reads all files and names mistakes.

`python tools/ground25/decisions.py --take E [--without "steeper paving"]` puts the proposals of `steps/holds.json`,
`doors/floors-edge.json` and `inventory/proposals.json` into the file of the area, marked `"from"`, and names building
fronts to look at. To change a proposal, write an entry of your own with the same name (or the same group) and
no `from`; a second call replaces only entries with `from`. `--without` leaves out names that begin so. "steeper
paving" holds paving that would get steeper than it is today: less steep paving, but more of it stays off 2025.

## Working on one area

The first run of the whole campus is `tool/full3` in the data folder. Its faults, joined to places and ranked, are in
`first/<A..H>.md`; all numbers of every place in `first/<A..H>.json`. No new full run is needed for a correction: only
the area that changed is worked out again.

    python first/apply.py A                      ready entries (fronts, paths, places to hold) into decisions/A.json
    python first/apply.py A "front COSD" path    only entries whose name holds one of these words
    python tools/ground25/decisions.py           names mistakes in the decision files
    bash tools/ground25/area.sh A OUT            the area with its steps and walls; OUT/public, OUT/src
    python tools/ground25/check.py OUT/run       the check of the tool on the ground of that run
    python tools/ground25/tests/bench.py A OUT --only files,heights,flood,walks
    python tools/ground25/tests/bench.py A OUT --only pictures
    python first/peek.py out.jpg X Z 60 [OUT/run]     air photo, survey, map, change and slope of one place

(`first/` lies in the data folder, run everything from the root of the repository.) `OUT` is one folder per area, kept
between runs. When only the ground matters, `run.py --area A --out DIR` does it without steps and walls; let
`GROUND25_LOCAL` name a copy of `local.json` whose `decisions` is a folder without `built.json`, or the ground
already goes down to steps that are not there.

`check.py` does not know what is built: ground that drops behind a wall or lies under a flight counts as steep for it (C
1374 m2, D 630 m2). For a run of `area.sh` the bench decides, it sees steps, walls and what covers the ground behind them
(steep roads and walks, first run and with steps: C 189 and 206 m2, D 195 and 138 m2).

Times, measured with C and D at the same time, 3 processes each, on a machine with 10 to 20 other processes:

| step | D | C |
|---|---|---|
| `run.py --area`, new folder, with its check | 726 s, 314 s of it the check | 803 s, 209 s of it the check |
| `area.sh` over the same folder | 642 s | 961 s |
| `bench.py --only heights`, 4 processes | 204 s | about 240 s |
| `bench.py`, heights, flood and walks, 4 processes, three areas at once | 12 min | 24 min |

Two areas at once do not disturb each other: they share only the cache, which they read. The pictures are the slow part:
with more than three browsers on the graphics card pages get stuck while they start. Take pictures of the places that
changed (`<tests>/views/<A>.more.json`), not of everything.

An entry of the lists: `**x z**, building | kind | place of reality.json | rank`, then what is wrong (both checks), what the
map wants and gives within 5 m, the likely remedy, and a view `[x, z, yaw, pitch]` to put into
`tests/views/<A>.more.json`. An entry is settled when both checks name nothing new within 9 m of it.

## One rule per question

| question | rule |
|---|---|
| What is "2025"? | the raw survey plus `map/lift.npy` (median 11 cm). The map's target is a means, never the measure; accuracy is given against the survey |
| Which version of the map? | the one the first run was made with; `DIR/work/run.json` names it. The map stays as it is, corrections go into decision files |
| What is there: steps, wall, bank, nothing? | `reality.json` alone. Earlier lists (`steps/build-order`, `trial.json`) no longer count |
| How large is it? | the measured list (`measured` in `local.json`); its heights are raw survey, add the lift |
| What is built? | `steps/` and `decisions/built.json`; where something is built it wins over holds, so holds end at it (`apply.py` cuts them) |
| What may lift a hold? | `release` lifts holds of the map only. Never write a hold for something that is to be built later, list it under `needs` |
| May a place follow 2025 without its steps? | no. No place gets worse than the live site: hold it and list it |
| Buildings on the wrong level | they never move. Doors that stay hold only their own few metres, which makes a steep collar when the ground around them moves by 0.3 to 1.5 m. Then hold the whole front or yard (C: 670 to 173 m2 of steep paving, D: 527 to 267 m2) |
| Which list of doors? | `doors/doors.json`; the trial's doors gave way to it |
| "Steeper paving" proposals | all taken; drop one only where the survey itself is steep |
| Newly steep paving where the survey is steep too | an entry, no fault by itself: right if the picture shows a slope, else hold |
| Which check decides? | the limits of the test bench. `check.py` is the quick look before |
| Door steps | count only if the ground there moved by more than 1 cm |
| Things on roofs (28 trees in D) | stay; the notice of the bench about them is no fault |
| Paths in the file of a building | the tool knows floors up to 3 m from the outline. Flat paths further out are covered where the ground rises: hold them (entries `path ...`) |
| Releases that the reality list allows | try them one by one. D08 and D24 made paving beside them steep (up to 39 %) and were dropped |

## What became of the trial's own decisions

| trial | now |
|---|---|
| bank below the clock tower, ramp of 8 steps, old stair of the garden | held by the map, listed as `needs` in A; no holds of their own, so that finished steps can lift them |
| Buck Fountain, 116 | group 4344, keeps its height. 25 cm lower only together with the garden west of it, and then with the typed levels in `src/fountain.js`, `fountain-jets.js`, `gpu-architecture.js`, `gpu-reflections.js` and `tools/bake-fountain.mjs` |
| seat 693, bollard 468 | 3704 stays; 4339 stands on the ground |
| flights 466, 467, stones 747, 748 | 3672, 3699, 3669, 3673, stay |
| steps of the David Lam garden, 364 | group 5245 stays; the trial's reach of 3.5 m is a choice for B |
| doors 717, 883, 885 | as in `doors.json`: stay |
| new building IRSC | in the map |

## What a run does

1. **cache** (once): the shown ground, floors above it, feet of walls, distance to the rim, feet of all things.
2. **field**: the change of the ground, one field of 0.25 m cells for the whole campus. Made in tiles of 128 m, each
   with 36 m around it, which are blended over a skirt of 8 m: no edges between tiles or areas.
3. **levels**: one change for every place, so shared corners stay together. Triangles in front of doors that stay
   and below things that stay do not move; the ground stays above the feet of walls and below the floors of buildings.
   What such a rule moves, its neighbours follow with a slope of 10 %. Drops that were there before stay.
4. **soften**: the change the ground really makes, every 0.5 m, softened over 0.75 m, for what stands above the ground.
5. **props**: loose pieces take the change of the ground triangle below each corner, rigid things the median below their foot.
6. **fill**: ground in a hollow below a large slab, which would hang in the air more than today, comes up. Where ground
   has to go down by more than 1.5 cm below paving or a floor, it does so now. Files on ground that moved are laid again.
7. **sink**: ground that would still come through thin paving or a floor goes down, no more than each such point needs.
8. **ground**, plants, stand-in ground, floors under roofs, barriers, lamps, light charts, byte columns, checksums.

## Cache

`tool/cache` in the data folder: `ground` (start commit), `map-<key>` and `things-<key>` (copies of the map and the
inventory with what follows from them). A run keeps the versions it began with, so the map, the inventory and the
list of doors may be written anew at any time; the next run makes new copies (map 5 s, inventory about 100 s).
Versions that no run has used for 25 minutes are deleted. Delete the folder `busy` in it if a run was stopped
while making one. `DIR/work/run.json` names the versions of a run, `DIR/work/doors.json` its doors.
Arrays are described at the top of `cache.py`.

## Sources and licences

The heights are from the airborne lidar survey of 2025 of the Province of British Columbia (LidarBC, GeoBC); they are modified here.
Contains information licensed under the [Open Government Licence – British Columbia](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc).

Positions and sizes of steps and walls in `steps/` were measured on the Metro Vancouver ortho photo of 2025 and on the same survey.
Contains information licensed under the [Open Government Licence – Metro Vancouver](https://open-data-portal-metrovancouver.hub.arcgis.com/pages/Open%20Government%20Licence).

Ids that begin with `OSM-` are ways of OpenStreetMap: © OpenStreetMap contributors, [Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Ids that begin with `UBC-` are records of UBC Geospatial Open Data (PDDL).
Neither the photo nor the survey files belong in this repository.
