# Small things of the 2025 photo

Bollards, benches, racks, lamps, hydrants, planters, boulders and the like stand where the Metro Vancouver
ortho photo of 2025 has them. Only positions measured on the photo are used.

Everything with one command, whenever the ground, steps or walls are new:

    python run.py <joined public folder> <folder for the result>

Its parts:

    python place.py <public in> <overlay out> [--main] [--work <folder>]
    python check.py <public in> <overlay out> [--work <folder>]
    python check.py <public in> <overlay out> --walk
    python look.py <public in> <overlay out> <folder for sheets> [--again [NN ...]]

- `list.json` is the input: `add` (new, `A..`), `move` (things of the model, `M..`), `hide` (go away,
  `H..`), `stay` (known, but not done, with the reason). x east, z south, angles counter-clockwise from
  east. `move` and `hide` name corners of object files and the number of corners of the file; if a file is
  exported again with other corners, the thing stays as it is and is reported.
- `make_list.py` makes `list.json` from the result of the photo comparison (not in the repository). What
  the pictures say about single cases is in `SPECIAL` and `looked()` there.
- `place.py` takes every height from `<public in>` (missing files from `present` in
  `tools/ground25/local.json`), so run it again whenever the ground, steps or walls change. `<public in>`
  must be without things of an earlier run: it is read, never written. Beside the overlay lies
  `things25.json`: places, nudges, and what was left out and why.
- `look.py` takes live and new pictures at 24 places and puts the air photo beside them; these sheets
  never go into a commit. It needs the browser tests of `tools/ground25`. `run.py --report` writes only
  `report.md` again: numbers from the run, and `notes.md`, which is written by hand.
- To take a thing back, delete its line in `list.json` and run again.
- New files are `props/<0|1|2>_<950..979>_<n>.bin`, squares of 256, 128 and 128 m for the page's three distances.
- `site25.py` reads the site, `kinds.py` and `MODELS.md` are the meshes, `walk.mjs` steers the page's walker.

Rules: a level thing sinks at most 2.5 cm on the high side, its feet reach down on the low side; walls,
racks and rows follow the ground part by part; boulders lean half with the slope and may touch each other. A thing may be nudged by
25 cm. If it still meets a building, a tree, a door (2 m before it), a lane, water, an edge or something
else, or a roof of the model covers it (the photo shows it on top), it is left out and listed. Bollards may
stand on roads, other things only with `road` in the list.

Not baked: new things have no baked light, moved ones keep that of their old place, and the ground keeps
the old shade. New lamps shine without shadows until `tools/campus/lamp_depth.py` runs again.

## Source and licence

`list.json` holds positions and sizes measured on the Metro Vancouver ortho photo of 2025.
Contains information licensed under the [Open Government Licence – Metro Vancouver](https://open-data-portal-metrovancouver.hub.arcgis.com/pages/Open%20Government%20Licence).

The photo itself does not belong in this repository. The lists of UBC bike parking and of UBC emergency phones have no clear licence:
no position and no id of them may be written into `list.json` or any other file here.
