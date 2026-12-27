# Street objects from far off

`tools/campus/pack_props.py` sorts the triangles of the street objects by size into three layers. Layer 0 is seen
to 226–366 m, layer 1 to 120–212 m, layer 2 to 64–118 m (the lower number with *low*, the higher with *high*, less
where a tile is dense). A crown of small leaves or a walk of small blocks has nothing in layer 0 and vanishes as a
whole. `things.json` gives such an object a stand-in: a few hundred large faces that appear where its layer fades
out, by the same dither pattern, so that near by nothing changes.

The stand-ins are tiles of their own: `props/0_980_<n>.bin` for what layer 1 loses, `props/0_981_<n>.bin` for
layer 2. `src/props.js` (`far`, `farFrom`) shows them from the end of the layer below; nobody walks on them, they
cast no shadow and have no baked light. All other tiles stay as they are, byte for byte.

## Commands

Python is that of the web source, with `PYTHONIOENCODING=utf8`. `<public>` is the site's data; several folders with
`;` between them are laid over each other, the first that has a file wins. `<inventory>` is the folder that
`tools/ground25/inventory` made. `<work>` keeps what is slow to find out (510 MB, 800 MB with the squares,
about two minutes the first time); without `--work` it is `<out>-work`. The first run needs
`public/ground/cells/lawn-edge.bin` in the same checkout, because `tools/ground25` reads it there.

    # all stand-ins: about 45 s
    python tools/lod/things.py <public> <inventory> <out> --work <work>

    # when small things (tools/lod-small) and the planting (tools/campus/fewer) have changed the tiles since: the stand-ins
    # from the older tiles without what went into the pool, then their rows for the lists of the newest state
    python tools/lod/things.py <older public> <inventory> <out> --work <work> --taken <take.npz>
    python tools/lod/things.py <older public> <inventory> <out> --lists "<newest>;<public>"

    # one object: picture and numbers in about 10 s, <out> is not touched
    python tools/lod/things_look.py <public> <inventory> <out> <pictures> "OASW | Groundcover" --work <work>

    # every object of the table: 2 minutes. The campus in squares of 96 m on its ground: 5 minutes
    python tools/lod/things_look.py <public> <inventory> <out> <pictures> --all --work <work>
    python tools/lod/things_look.py <public> <inventory> <out> <pictures> --squares --least 1500 --work <work>

`<out>` gets `props/0_98*.bin`, `props/index.json`, `props/cells/heights.json` and `props/cells/index.json`; delete
`public/props/0_98*.bin` and copy it over `public/`, then run `node tools/shader-kinds.mjs`. A run over data that has stand-ins already replaces them. `--only "<name>"` writes nothing but that
object, to look at it in the page; run without it again before you copy. `--table` takes another table, `--jobs` the
number of processes (4).

`<pictures>/<number>.jpg` shows the object as a phone sees it from 110 m (`--dist`): all layers, the large pieces
alone, the large pieces with the stand-in. `numbers.json` has each value before and after: `off` the share of the
visible area that differs clearly, `gone` what is missing, `extra` what is too much, `pc` is `off` at 300 m on a
computer. An object stands before the sky there, which is harder than in the page; the squares are nearer to what
a visitor sees. In the page compare `?lod=low` with
`?lod={"structure":510,"fittings":360,"bevel":240}`, which shows everything as it is near by.

## Settings

One line per object, its name as in the export:

    "OASW | Groundcover": {"as": "leaves", "triangles": 2370}

`as`, the kind of stand-in:

* `leaves` — planting, crowns, climbers, stones: of the many small leaves some stay and grow until they cover what
  all covered. Looks nearly the same from afar. The usual choice.
* `sheet` — paving of small blocks, rows of earth: a cloth over the upper faces, 3 cm above, in their mean colour.
* `blocks` — rails, wires, posts, slats: every piece as a crossed band, a plate or a box.
* `coarse` — slides, boulders, seats: its own surface with fewer faces. Not for heaps of small separate parts.
* `own` — its largest faces as they are. `mass` — a lumpy skin around dense foliage; heavier, seldom better.

Numbers, all optional:

| name | for | usual | meaning |
|---|---|---|---|
| `triangles` | leaves, coarse, own | 100–5000 | how many it may have; 200 if left out. 6 (large crowns) to 12 (small hedges) for every m² that `things_look.py` calls lost. At 110 m a leaf below 0.3 m is smaller than a point of a phone: more triangles bring nothing |
| `cover` | leaves | 1 (0.5–3) | how dense. 0.6 for thin climbers, 1.3–3 for stones and beds without holes |
| `own` | leaves | 0.5 (0–1) | how much of its own colour a leaf keeps, the rest is the mean around it. Less where flowers give single large spots |
| `up` | leaves | 0 (0–1) | light as on a face that looks up: against dark specks in stones and gravel |
| `size` | leaves | – | edge of a leaf in metres instead of a count (0.3–1.5) |
| `cell` | sheet | 0.5 (0.3–1.5) | grid in metres that finds the outline; larger is simpler |
| `fill` | sheet | 0.3 (0.03–0.5) | how much of a cell must be covered; less for rows with gaps |
| `join` | sheet | 1 (0–3) | gaps up to twice as many cells are closed |
| `span` | sheet | 8 (4–16) | longest edge in metres; less where the ground is bent |
| `lift` | sheet | 0.03 | metres above the paving |
| `paving` | sheet | true | the look of weathered paving; false for earth |
| `wide` | blocks | 0.03 (0.02–0.08) | thinnest band in metres, so that a wire does not flicker |
| `long` | blocks | 0.6 (0.2–2) | thin pieces shorter than this are left out |
| `least` | blocks | 0.02 | smallest piece in m² |
| `colour` | all | – | `"#rrggbb"`, mean colour instead of that of the object |
| `only` | all | – | `[x0, z0, x1, z1]`, a part of the object, in metres of the page |

## How to tune one object

1. Find the name: the lists `props.json` of a comparison, or `names.json` of the inventory.
2. Add or change its line, run `things_look.py` for it, look at the picture. Good is `gone` below 0.2 and `extra`
   below 0.2; `off` stays at 0.3 to 0.5 for leaves, because no leaf is where it was.
3. Too thin: `cover` up, then `triangles`. Too coarse: `triangles` up. Too dark or spotted: `up` 0.6, `own` 0.25.
4. Run `things.py`. It prints the sums: at most 250,000 triangles and 3 MB altogether (12 bytes a triangle), and
   not much more than 10,000 in one square, since a phone draws all squares around it.
5. The page is what counts: look at it from 80 to 200 m with `?lod=low`, and once near by.
6. After a change of the street tiles (`tools/ground25`, `tools/things25`, a new export) run it again; after a new
   export the inventory and the work folder have to be made anew.

`stays` in the table lists what has no stand-in, and why.
