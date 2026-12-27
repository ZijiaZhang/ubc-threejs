# Planting with fewer triangles

Shrubs, beds, hedges, reeds, tufts and the timber planters are part of the street tiles (`public/props`). This tool
takes triangles out of them without a visible change for somebody who stands in front of them. It is the first of two
steps: the shapes stay, there are no levels for a distance here.

What it does to each of the 861 models:

* **Never seen**: a leaf goes when practically no look reaches it from any place where a visitor can stand: on the ground,
  stairs, terraces, decks, bridges and porches, before the windows of the open ground floors, and along the way of the
  camera in the film. The eight sides and the look from above are counted one by one, so what one sees from one side only
  stays. Many leaves that one hardly sees are a lot together: from no side may a model lose more than 0.8 % of what one
  sees of it. Where nobody gets within nine metres the looks come from up to 85 m. Gardens on roofs count as places to
  stand even where no stairs were found. Triangles of more than 200 cm2 always stay: a few looks can miss the strip of
  them that shows. Leaves in the sun that nobody sees keep a light form, because of their shadow.
* **Leaves** are cut anew between corners they have already. Of all possible cuts the one is taken whose light is nearest
  to the old leaf; that is the cut along the fold. If the light would still change too much for the size of the leaf, the
  leaf stays as it was: a leaf of 8 cm fills fifty dots of a phone at 1.5 m, there one sees its fold. The outline may move
  by 1.2 mm; a dot of a phone at 1.5 m is 1.65 mm. The surface may sink by 5 mm where the outline stays, more lets other
  leaves poke through, and on a leaf of 8 cm it may turn by 0.1 radian. The last one decides most: one looks along the
  leaves of a hedge at the height of the eyes, and there the arch of a leaf decides whether one sees its light upper or
  its nearly black lower side. That is the strict form. `levels.py` tries three freer ones on every model and measures the
  picture; a model gets the freest one that changes no more than 2 % of its picture (`levels.json`). Many beds take the
  freest because their leaves are small, dark or seen from above, the clipped evergreens stay strict.
  Every corner keeps its colour (dark foot, light tip) and shading.
* **Stems, trunks, closed bodies**: single triangles that no look reaches go (the ends inside, the undersides). What
  remains gets lighter where the surface moves by less than 1.5 mm and by less than a tenth of the thickness. Every
  stem is reckoned in its own frame: over a square of 24 m the simplifier is off by several millimetres and closes the
  ends of twigs.
* **Planters**: boards with rounded edges have 44 triangles instead of 188, wires 20 instead of 236, posts 44 instead of
  332, screws 22 instead of 332, and only sides that can be seen. The baked light stays: a new triangle uses corners of
  the old board in one and the same light picture.
* Hedge bodies and balls of 20 triangles that the page itself turns into something else (`src/hedges.js`,
  `src/round-crowns.js`) stay as they are, or go as a whole when nobody sees them.

## Running it

    python run.py "<newest folder>;<public>" <ubc-lightmaps>/v2 <inventory> <props-cache> <work> <out>

The first folder that has a file wins, so the input can be the published tiles or what another tool wrote. Nothing is
changed in place: `<out>/public` gets the changed files, the tables and `props/thinned.bin`. The run takes about a quarter
of an hour with four processes, up to half an hour on a busy computer, and needs 3.5 GB in `<work>`.

The inventory (`tools/ground25`) knows triangles by number, so `find` must see the tiles it was made for. When another
tool has changed the tiles since, name the older ones with `--learn "<older>;<public>"`, or begin with `--from gather` in
a work folder that has done `find` before. All further steps know planting by place and colour alone.

| step | file | |
|---|---|---|
| find | `find.py` | which triangles are planting: from the inventory of the exported models, kept as numbers made of place and colour. So the tool finds them in any state of the tiles |
| gather | `gather.py` | all planting, cut into leaves and stems, in squares of 24 m |
| solids | `solids.py` | ground and buildings that stand in the way of a look |
| stand | `stand.py` | where a visitor can stand, every half metre, up to five floors above one another; roofs with gardens; windows; film |
| levels | `levels.py` | only with `--levels`: how freely the leaves of each model may be cut, by pictures before and after. Its result, `levels.json`, goes by the names of the models and stays valid for other states of the tiles. `--keep`: only models that are not in it yet |
| work | `work.py` | `see.py` (looks), `leaf.py` (leaves), `simplify.mjs` (stems), `planter.py`; one file for each square |
| pack | `pack.py` | puts it into the tiles |
| check | `check.py` | everything that is not planting is there as before: place, colour, shading, paving mark, light, order |
| compare | `compare.py` | draws every model before and after by rays, 1.5 and 5 m away, by day and in the evening. Sun, shade and sheen are fitted to pictures of the page on a phone; there the same three views differed by 5.4, 5.8 and 1.6 %, here by 5.0, 5.1 and 1.4 % |

A second run on its own result takes out another 1 % and leaves the rest alone. On the tiles without the small things
(`tools/lod-small`, their corners have other numbers) it finds the same triangles as on the published ones.

Squares that fail are tried once more, one at a time, because that is mostly a lack of memory; if one still fails
`work.py` stops with an error and nothing is packed.

## Settings for single models

`plants.json` has numbers for all models and, by name, for single ones (a pattern; later ones win, and all of them win over
`levels.json`). `leave`: do not
touch. `hidden`: the share of what one sees of a model that may get lost from any side, 0 keeps everything. `edge`: how far
the outline of a leaf may move, in metres, `sink`: its surface. `tilt`: how much
that surface may turn, in radians. `bend`: share of a leaf that may get visibly lighter or darker. `fold`: factor for how much its light may change, less
than 1 is stricter. `area`: share of a leaf that may go with its corners. `stem`: how
far the surface of a stem may move, in metres; 0 leaves stems alone. `table.csv` has the result for every model.

After a whole run with `--compare`, `levels.py ... --tighten <work>/look` gives the models that still change by more than 2 %
a smaller `hidden` in `levels.json` and prints their numbers and squares; `work.py --squares ...`, `pack.py`, `check.py` and
`compare.py --models ...` then do only those again.

## What hangs on the numbers of the corners

* **Baked light** knows the corners by their numbers. No light picture and no light list changes: corners with light keep
  their order, and `props/thinned.bin` tells the page which numbers are gone. Rows are
  `[corners when the light was made, how many stay, how many went, stay, went, ...]`, with `"gaps":true`. The tool of the
  small things (`tools/lod-small/pack.mjs`) writes the first corner of each gap instead; `pack.py` reads both and writes
  this one, which is a sixth of the size.
* Leaves have no baked light. A leaf that gets a corner in a file where it had none takes a number without light, so it
  does not matter in how many files a leaf lies. A file without a free number of that kind (the marsh, where nearly
  everything has light) hands the triangle to another file of the same leaf.
* Tiles that `paving/` changed before have a part of their own behind the triangles: the distances to the joints, corner by
  corner, and the name of their own light coordinates. The distances move with their corners and the name stays; name both
  light folders then, `"<paving out>/light;<ubc-lightmaps>/v2"`. Run the paving first: its reader takes gaps in
  `thinned.bin` in the other form.
* `props/paving.bin` is written anew for changed files, as are boxes, sizes and heights.
* `<out>/trace/<file>.npy` has for each corner its number in the input file, -1 for a new one. Tools that go by the
  numbers of the inventory (`tools/lod/things_site.py`) need it.
* Every changed file has a row in `thinned.bin`, also without baked light: the page asks for those files under a new
  address. Files that only `paving/` changed get theirs from `address.py`, a row with the number of corners and no gap:
  `python address.py "<out>/public;<paving out>;<public>" "<public of the release>" <out>/public`, as the last step.
  Tiles that are gone or new since the release are allowed.
* **Order when more than one tool runs**: the small things first (`tools/lod-small/pack.mjs`, it goes by the numbers of the
  triangles and writes gaps in the form that the paving reads), then `paving/`, then this tool, then the rows of the stand-ins
  (`tools/lod/things.py --taken ... --lists ...`), then `address.py`, at last `node tools/shader-kinds.mjs`. Each reads the
  folders of those before it, the newest first. Tiles that lost everything are deleted; `gone.txt` of the first step names them.
* `solids.py` reads `public/ground/cells/lawn-edge.bin` of its own work copy; a sparse one needs that file. `stand.py`
  takes the open ground floors from `src/rooms.json`, or from `--src`.
