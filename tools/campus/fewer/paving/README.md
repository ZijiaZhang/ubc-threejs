# Fewer triangles for paving, kerbs and slats

A modelled paving stone has 18 triangles: top, rounded edges and the sides down into the joint. Here
it becomes one flat face that reaches the middle of the joints. The joint, the rounded edges and their
shade are drawn by `src/gpu-joints.js` (WebGPU) and `drawnJoint()` in `src/paver-finish.js` (older path).

| file | what it does |
|---|---|
| `convert.py` | takes street tiles in any state and writes those that change |
| `objects.json` | which object is treated in which way |
| `blocks.py`, `worn.mjs` | `blocks`: stones, flags, segmented kerbs; which of them have worn edges today. `pale`: the same where light sand fills the joints |
| `strips.py`, `strips.mjs` | `strips`: sidewalks and kerbs in one piece, same corners, fewer triangles, 4 mm |
| `boxes.py` | `boxes`: slats and seats, without the sides that lie against each other |
| `scene.py`, `tiles.py`, `book.py` | scene of the export, format of the tiles and of their light, shared access |
| `footing.py` | heights under a visitor before and after |

```
python convert.py --scene test-results/modular/props-cache --tiles public/props \
  --light ../ubc-lightmaps/v2 --out FOLDER
python footing.py --scene test-results/modular/props-cache --tiles public/props --new FOLDER/props
node tools/paving-joints-test.mjs
node tools/shader-kinds.mjs check
```

About ten minutes with four processes. Several folders are separated by `;`, the first that has a file
gives it, so the result of another tool can lie on top of the published tiles. `--only "Commons;Mall"`
takes the objects with that in their names.

## What comes out

- `props/`: the changed tiles, to be laid over `public/props`. If a tile had an entry in `paving.bin`
  or `thinned.bin`, what it said is in the tile now, and the table comes without it. `index.json`,
  `cells/index.json` and `heights.json` stay.
- `light/<area>/uv-<name>-<i>.bin`: the light coordinates of these tiles, for `v2/` of `ubc-lightmaps`.
  The name is the checksum of the coordinates and stands in the tile, so nothing published is
  overwritten and an older page goes on with its own. Publish the light first, then the tiles.
- `log.json`: triangles, corners and bytes of every tile, stones and kinds of joint of every object.

## Format

Behind the indices of a changed tile follows, from the next multiple of four: `JINT`, the first corner
with distances, how many corners, the name of the light coordinates (0: those of the bake) and the number
of their files, all u32, then four columns of u16 as differences in two byte planes. `tileExtra()` in
`src/tile-codec.js` reads it. A tile without that part is drawn as before.

The distances are those of `src/paver-edges.js` in 0.1 mm to the four edges of the stone. The top bits of
the four spell the kind of joint, a row (at most 15) of `src/joint-kinds.json`. For a stone with a kind they
count from 10 mm beyond the middle of the joint, and they are shifted so that the edge of the top lies where
the row says: the joint is as wide as it was modelled, the row only gives the rounding, the colour and the shade.

## Rules

- Objects are found by the plan position of their triangles in the scene, whatever the order in the tile.
  Stones that have a kind of joint already are left alone, and so are the `strips` in a tile that carries
  the added part (`left alone` in the output); to do one again, take the tile and its neighbours from before.
- Tiles are written in this order: small things out, paving, planting, stand-ins. A tool that comes later
  and changes corners has to carry the added part along (`tiles.py` reads and writes it).
- A stone that lies bent over the ground (more than 0.8 mm) or whose light lies in several pieces or tiles keeps
  the triangles of its top, each in its own tile, and loses only bevels and sides.
- The four distances follow the edges of the stone even where these run up to 15 degrees askew (the wedges of a
  curved border). A stone with a joint along any other cut stays modelled.
- Sides without a neighbour, or that stand more than 2.2 mm above it, stay. Where the difference is smaller,
  the lower stone goes on up to 10 mm under the higher one, or one would look through the crack between them. That is
  decided with the heights of the finished tops: what came out on top would be a dark strip.
- Over a crease of the ground the top of a stone is no plane: its edges and the sides that stay follow the old
  outline, or dark crescents would open along the crease.
- Chips and dirt are drawn along the edges only where the page finds edges today (`worn.mjs` asks
  `src/paver-edges.js`); the other stones get a kind of joint that is `unworn`.
- Brick linings, ashlar and other walls are not in the list: people stand beside them.
- Slabs with square edges and an open gap in which one sees the ground, sunlit concrete or grass are not in the
  list either (87 small objects, 0.36 million triangles): no drawn line looks like that.
- Nor are the beams of the timber pavilion, whose bright edges one sees at arm's length, and the narrow brick
  thresholds of Thunderbird, whose dark joints are wider than any drawn one.
- Width and depth give the kind of joint, but not what lies in it. `pale` in `objects.json` names the walks where
  it is lighter than the stones; after a change of the ground below them compare pictures in the shade.
- Where tiles meet, the corners of `strips` do not move.
