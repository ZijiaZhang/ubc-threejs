# Buildings from far off

Every building has two versions: the near one, `public/buildings/<uid>.bin`, and the far one in
`public/buildings/horizon/<block>.bin`. A computer changes over at 300 m, a phone already at 34 to 68 m, because all
near facades together may have 180,000 to 240,000 triangles there. So 40 m on a phone is the distance to judge by.

`buildings.mjs` makes the far version from what one sees of the near one: it takes the faces that mend most of the
picture for their number, gives them the colour of the bricks, stones and boards before them, draws rows of thin
things as fewer strips, and looks again. `buildings.json` has one line per building; 131 of them name a mesh that
was made by hand in Blender or face by face.

## Commands

`<from>` is the site's data, `public` in a full checkout. `<out>` gets the same layout as `public/buildings`:
`index.json`, `horizon/index.json`, `horizon/<block>.bin`.

    # some buildings, about 15 s each, with pictures (near left, far right)
    node tools/lod/buildings.mjs --from <from> --out <out> --pictures <out>/pictures FRAS IONA

    # try a setting without writing it down; --free leaves the numbers of the table aside
    node tools/lod/buildings.mjs --from <from> --out <out> --free --set least=.008 FRAS

    # all 434: 25 minutes with four workers
    node tools/lod/buildings.mjs --from <from> --out <out> --keep --workers 4

    # look and check
    node tools/lod/compare.mjs <out> <pictures> FRAS --from <from>
    node tools/lod/check.mjs <out> FRAS --from <from>
    node tools/verify-glazing.mjs <from> <out>

`compare.mjs` looks from 40 m as a phone does and from 300 m as a computer does, on four sides, and says how much of
the building differs clearly. `check.mjs` looks for flicker, faces before the wall, the largest patch of a wrong
colour, and lamps at night. To publish, copy `<out>` over `public/buildings` and give both tables and the packets a
new word behind `?v=` in `src/buildings.js`.

## Settings

| name | usual | meaning |
|---|---|---|
| `triangles` | 0 | the wanted number, met within a twentieth where possible; 0 takes what `least` gives. It counts the backs of thin plates, which go at the end, so the result may have fewer |
| `least` | .014 | square metres of wrong picture that one triangle has to mend: .0045 fine, .024 coarse. The best single knob |
| `detail` | .03 | metres: bevels and roundings below this go. .004 where the bed under a paving comes through |
| `large` | 1 | square metres: faces from this size on are there from the start |
| `colour` | true | faces take the colour of what lies before them |
| `regions` | 1 | cutting a face where its colour changes: 0 never, 2 finer, .3 coarser |
| `keep` | [] | boxes `[x0,y0,z0,x1,y1,z1]` in the building's own metres in which more is kept |
| `rows` | true | balusters, pickets, louvres as fewer strips. false for wire mesh and louvred gates (CEME, CHBE) |
| `hedges` | true | a hedge as some boxes. false where that looks worse |
| `scatter` | true | fewer, larger leaves. false where pieces of lamps or screens are left lying about |
| `panels` | true | rectangles for skins with nothing behind them |
| `rounds` | 3 | how often to look again for what is missing |
| `later` | false | of two faces in one plane the later one counts. For LIU, whose round hall has boards and concrete in one plane at its foot: the page shows the boards |
| `reach` | 1 | factor on the distance at which this building changes over, read by `src/buildings.js` |
| `hand` | | a mesh made by hand, `hand/FRAS.bin`. The numbers beside it are those of the automatic version |

## By hand

    node tools/lod/glb.mjs FRAS near.glb --from <from>
    node tools/lod/glb.mjs FRAS far.glb --built <out> --from <from>

The first gives the near version for Blender, the second the present far one as a start. Export as glTF binary with
"+Y up", normals and materials, and keep the names of the materials: `brick 6c584d`, `glass 2b3338 clear`,
`metal 9ca0a2 group 1`. The classes are plaster, glass, metal, roof, masonry, timber, granite and brick. Put the file
into `tools/lod/hand/` and name it in the table. For the repository

    node tools/lod/glb.mjs small tools/lod/hand/FRAS.glb

writes the same as `FRAS.bin`, about a fortieth of the size. Name that one in the table; while the `.glb` lies beside
it, the `.glb` counts. The `.glb` files stay out of the repository.

What has proved itself:

* Window frames: a plate in the colour of the frame, the panes a little smaller before it, a few fins for the bars.
* Mullions: one long strip through behind the floors instead of a piece per storey.
* Walls of bricks and small stones: one face in the class brick or masonry, the page lays its scan over it.
* Letters: all of a word or none. Strokes of two triangles, about ten triangles a letter.
* Two layers need 3 cm between them, or they flicker from 200 m on.
* Do not sort the faces by colour or place: the order of the near version packs best, by a third.

`hand/scripts/` has the scripts that made the 131, for whoever wants to change one: `strips.py`, `kit1.py`, `far4.py`,
`far5.py`, `hand6.py` and `kit3/` are the tools of the scripts in `<CODE>/`, `panes/` made the ones without a folder.
They start from GLB files that the two commands above write; paths come from the command line or from `DATA`
(the site's data) and `START` (the folder of the GLB files).
`hand/scripts/NSDC/near.mjs` changed the near version of NSDC: its ball fence was thinner than a pixel.

## What a far pane needs

The page lights panes at night by their shape and place (`markWindows` in `src/buildings.js`). `glass.mjs` compares
that with the near version and, where a far pane would get another lamp, writes the code of the right one into the
class of its corners, so that no window changes its light when the building changes over.
