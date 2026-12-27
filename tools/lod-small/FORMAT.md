# Small things: from the models to the site

Racks, bollards, benches, lamps, bins and signs are one model for each kind, with up to five levels, stored once and
placed many times. `pack.mjs` turns models and places into the files of the site and takes the old things out of the
street tiles; `src/small-things.js` draws them.

    node tools/lod-small/pack.mjs <models and lists> <result> [--public <folder>] [--commit <name>] [--listed <name>] [--cache <folder>]
    python tools/lod-small/pack-sheet.py <folder of the shared picture> <result>                      see 8

The input folder holds models/<kind>.bin, kinds.json (or one models/<kind>.json for each), places.json and take.npz.
The result is laid over public/; afterwards `node tools/shader-kinds.mjs` and `node tools/verify-site.mjs public`.
`node tools/small-things-test.mjs` tries materials, finding and the packer on tiles of its own.

Several tools change the street tiles. The order is: rooms and ground cuts, the small things, the paving, the planting.
`--commit` is the state with the ground cuts and without the others. The packer refuses tiles that lost their small things
before (always pack all of them from the state before that) and tiles with joints of the paving behind their triangles.

The page copies the wanted level of every thing near the visitor into one shared buffer in the format of the street
tiles, drawn by the material of the street tiles. So:

- light, finishes, evening, night and shadow are those of the tiles. Nothing to match, no new shader.
- the finest levels lie on one shared picture (8), read only within a few metres. No picture of its own for a kind.
- a level costs its triangles and its corners. Share corners wherever the normal is the same, split them at hard edges
  only. Good: corners <= 0.7 x triangles in L0, <= 1 x triangles in L1.
- draws do not grow with the number of kinds: 150 kinds are as good as 20.
- a level changes by a cross-fade of half a second in a fixed pattern of pixels. What would show is a difference of
  OUTLINE or of mean COLOUR between two levels, not a difference of triangles.

## 1. Frame

Metres. x along the long side, front to +z, y up, ground at y = 0 in the middle. (As in tools/things25/MODELS.md. From
Blender, z up: web = (x, z, -y).) Feet may reach below 0 (up to 0.15 m), so that they do not float on a slope.
Triangles counter-clockwise seen from outside. The material is two-sided, but shade is better with right normals.

## 2. models/<kind>.bin        (kind: letters a-z, digits, hyphen)

little endian:

    u32  0x314b4d53  ("SMK1"), or 0x324b4d53 ("SMK2") for a model with places on the shared picture
    u32  number of levels, 1 to 4 (L0, L1, L2, L3), with "close":1 up to 5 (LC, L0, L1, L2, L3)
    then for each level
      u32  n corners      u32  m = 3 x triangles
      f32  position [n][3]
      i8   normal   [n][4]     round(127*n), fourth byte: with which colour of "paint" the corner is painted, 1, 2, 3, else 0
      u8   finish   [n][4]     r g b sRGB as in the tiles, then the finish byte
      u16  uv       [n][2]     only SMK2: place on the shared picture in eighths of a pixel from its upper left, 0 0 for none
      u32  index    [m]

Finish byte (all the street tiles know, src/props.js):

    0 plain paint, plastic, render         2 metal, sheen of the sky
    4 stone, concrete, masonry scan        5 timber                   9 loose paver (only faces that look up)
    8 leaves, no scan                      1 dark glass of a lamp head or shelter, opaque
    64 lens of a lamp: glows at dusk and at night                     129 clear pane (own pass, only L0 and L1; count it dear)

The colour is that of the swatch in the tiles (sRGB bytes, no gamma). Metal looks darker than its swatch: take the
colours of the old thing, not of a photo.

## 3. kinds.json

    {"kinds":[
      {"id":"loop-rack",
       "phone":[12,45,120,230], "desktop":[20,80,200,400],     metres to which L0, L1, L2, L3 reach
       "close":1,               optional: the first level is LC, the one for a hand's breadth away, with a file of its own.
                                phone and desktop then have five distances, the first usually 4 and 6
       "walk":1,                level that stops the walker (default L1). -1: nothing stops him
       "shadow":[1,2],          levels that may throw the shadow (default L1 near, L2 further on). []: no shadow
       "paint":[[43,101,158]]   optional, up to three: colours of the model that a place may replace, see the fourth byte of the normal
      }, ...]}

phone / desktop may be missing: the packer then takes them from the size (see 5). A last level ends where the thing is about
three pixels high. On a phone the packer ends it at five pixels: hundreds of them stand around a visitor. Parts that sit on
another thing ("of" in places.json) keep the distance of their file, on a rack the eye would see a sleeve go.

A file models/<kind>.json with the same keys wins over kinds.json: its distances are measured. Without kinds.json these files
are the list.

## 4. places.json

    {"places":[
      {"kind":"loop-rack", "x":-193.02, "y":92.41, "z":-228.31,      web metres, foot of the thing (y = where y=0 stands)
       "yaw":119.0,                    degrees counter-clockwise from east, seen from above; the model's +x looks there
       "up":[0.01,0.9998,0.02],        optional: leaning with the slope (unit vector), default upright
       "scale":[1,1,1],                optional, factors along the model's own axes (kept to 1/4096)
       "paint":[[132,44,38],null],     optional, in the order of the kind's "paint", null: the colour of the model. Taken as a
                                       factor of light: corner * wanted / own; what is lighter than own (soil, chips) keeps its
                                       distance: wanted + (corner - own)
       "finish":[2,null],              optional, in the same order: made of something else than the model, null: as the model.
                                       0 paint, 2 metal, 3 rubber, 4 stone, 5 timber, no other byte
       "of":1565,                      optional, for a part put on another thing (a sleeve on a rack): the row of that thing. Both
                                       are written only when the models of the thing and of all its parts are there
       "take":[ ... ]                  what goes away from the street tiles for it, see below
      }, ...],
     "take":[ ... ]                    the same for things that only go away
    }

`finish` is for old things that share a model with another kind: a painted chair and one of metal. It changes the corners of
that colour which have the finish byte with the most of its surface; a screw or a gasket in the same colour keeps its own. The
shape, the place on the shared picture and what stops a walker stay the same.

What goes away: best as one table, `take.npz` beside places.json (np.savez or savez_compressed), one row per triangle of
the published tiles, in any order:

    tiles   (k)  str   paths as in public/: "props/2_1_3.bin", "props/cells/1_0_6_1.bin"
    tile    (n)  uint  row of `tiles`
    face    (n)  uint  number of the triangle in that file, in the state of --listed (default 5766ad28)
    thing   (n)  int   row of "places" for which it goes, or -1: it goes away for good
    corners (k)  uint  number of corners of each file, to be sure that it is the same file

With a `thing` whose model is missing the triangles stay and the place is not written: no thing stands double, none goes
missing. So a table can hold everything, and the models can come one after the other. `sunk.npz` has the same form: old
things below the ground, where nobody sees them.

Or in places.json, for few things: "take": [ any of ]

    {"tile":"props/cells/2_-3_5_1.bin","faces":[[120,2652],[5064,7596]]}      half open ranges of triangles
    {"tile":"props/cells/2_-3_5_1.bin","box":[x0,y0,z0,x1,y1,z1],"ink":[[r,g,b,f],...]}   triangles whose middle lies in the
                                       box; ink optional: only with these colours
    {"o":1234}  {"o":1234,"box":[...]}     an object of props-cache/site.json, found in the tiles by its corners (1/8192 m).
                                       Not for what tools/things25 has moved or sunk.

A tile that is another one in --commit than in --listed is searched for the listed triangles by the places of their corners
(`find.mjs`), whatever their numbers are now. Several in one place are told apart by finish and normals. What left its tile is
looked for among the new triangles of the other changed tiles. `missing.json` in the result has what was not found:

    {"commit", "listed",
     "tiles":{"props/2_1_3.bin":{"listed":120, "found":100, "elsewhere":0,   ranges of the numbers in --listed, half open:
                                 "shrunk":[[a,b]],                           its number is there and has no area any more
                                 "changed":[[a,b]],                          a new triangle has one of its sides: it was cut
                                 "gone":[[a,b]]}},
     "things":[{"place", "kind", "x", "z", "listed", "missing", "share", "written"}]}     share: of its surface

A thing of which more than half of the surface is missing was taken away in that state of the tiles. Neither it nor its parts are
written, and what is left of it stays as it is. Nothing has to be made anew when the tiles change; read missing.json.

`"box"` and `"o"` work on the tiles of --commit.

## 5. How different two levels may be

One pixel is 0.0011 m per metre of distance on a phone, 0.0008 on a computer.

    change      phone   computer   largest error of the outline   colour, mean over the thing seen from the side
    L0 -> L1    12 m    20 m       13 mm                          within 3 of 255
    L1 -> L2    45 m    80 m       50 mm                          within 4 of 255
    L2 -> L3    120 m   200 m      130 mm                         within 6 of 255

A thing smaller or finer than that may change earlier: give the distances in kinds.json (error / 0.0011 and error / 0.0008).
Height, width and the place of the feet are the same in all levels. Tubes: L0 12 to 16 sides, L1 6 to 8, L2 3 or 4 with the
same width seen (a square tube turned by 45 degrees is 1.41 wide: use 0.85 x the radius to the corners). Mesh, spokes, grates: from L2 on
bars that are fewer and thicker so that the same share of the picture is covered, in a colour between bar and what is behind.

## 6. Sizes

All L2 and L3 together are loaded at the start (about 100 kinds x 150 triangles: 100 kB). L0 and L1 of a kind are one file, asked for
when the first of its things comes within the reach of L1. Under 100 kB packed for each is good: 8,000 triangles are about 60.

## 7. What the page reads

All packed with gzip but the first; code: `src/small-codec.js`.

    props/small/index.json    {"kinds":[{id, own, count, first, reach:[phone, computer], walk, shadow, paint, made, box, radius, panes}]}
                              own: levels in <kind>.bin; count: levels in far.bin from number first on
                              made: finish byte of the model for each colour of paint, if a place has another one
    props/small/<kind>.bin    the first levels (L0, L1), asked for near the first thing of the kind
    props/small/<kind>.close.bin   LC, of a kind with "close", asked for five metres before it is wanted. Three things at a time
                              have it on a phone, eight on a computer: the nearest in the picture (choice() in small-things.js)
    props/small/sheet*        the shared picture, see 8
    props/small/far.bin       the other levels of all kinds, loaded at the start
    props/small/places.bin    columns: kind u16, at 3 x i32 (1/4096 m), turn u16, lean 2 x i16, scale 3 x u16 (1/4096), paint 9 x u8,
                              made u16: four bits for each colour, 0 as the model, else the finish byte + 1. settle() writes it into
                              the corners, so there is no shader and no attribute for it
    props/thinned.bin         {"version", "tiles":{"1_0_6_1":[corners before, first gone, how many, first gone, ...]}}
                              the baked light and the edges of the paving still count the corners as they were. A list that is there
                              already is read and carried on, also with "gaps":true: [corners before, how many stay, how many went, ...]

A site without small things has {"kinds":[]} and {"version":"","tiles":{}} there.

The distances of index.json belong to the usual setting, "low" on a phone and "high" on a computer; the other settings
stretch them (stretch() in small-things.js). A coarser level comes 7 % later than the finer one goes.

## 8. The shared picture

Boards, paint, zinc, steel, rust, concrete, plastic, and marks such as chips, screws, stickers and streaks: all small things
have ONE picture of 2048 x 2048, about a millimetre a pixel. Page: `src/small-sheet.js` (loading, strength of each effect, GLSL)
and `src/gpu-small.js` (WebGPU). The input folder holds sheet/sheet.json:

    {"size":2048, "strips":[72,1552], "areas":{name:{"rect":[x,y,w,h], "metres":[along,across], "repeat":true,
                                                     "mean":[r,g,b], "cut":true, "fades":true,
                                                     "round":.0035, "rim":.0032}}}

- It holds factors, not colours: 128 leaves the colour of the corner as it is. So one strip of boards serves every bench in every
  colour. The corners have the mean colour of what they lie on (`mean`, 128 for all strips), and so have the further levels, which
  do not read the picture: nothing jumps where it ends. An area that is darker as a whole and no mark (the end of a board) is
  kept at 128 all the same, its own mean stands beside it as `ink`: a factor of light that the corners on it take over.
- repeat: a strip over the whole width, u may run on to 8191 pixels. The rows `strips` are moved along by another length for
  every thing, so ten racks in a row are not worn alike.
- cut: the part has holes. fades: it is a mark that goes with the distance; a net or the figure of a sign stays.
- round, rim: edges are not modelled, their rounding is in the slopes of the picture. `round`: both long borders of the strip turn
  over so many metres from flat to 45 degrees, for a face that is laid on it from border to border. `rim`: a strip 8 or 16 mm wide for
  the edge of a wider face: its LOWER border is the edge itself and leans outwards by 45 degrees, its upper border is flat. Both
  faces at an edge do this, each its own half, with flat normals and corners of their own; so they meet in the same direction.
- slope = v*|v| with v = (byte-128)/127, 1 = 45 degrees; the normal of the face less slope along u and slope along v.
- Different parts share no corners. Mirrored and turned faces are right by themselves.
- Most kinds have one near level: L0 with places on the picture, no "close". Only kinds with hundreds of thin parts keep LC.
- It shows wholly up to 5 m on a phone and 6.5 m on a computer, and nothing of it from 9 and 12 m on.
- Within that reach every small thing, with or without a place on it, also gets dust where it faces the sky and marks of water
  down its sides, from the soil map of the paving.

`pack-sheet.py` takes colour.png (RGBA: factor, coverage) and surface.png (RGB: slope along u, along v, roughness) and writes four webp
for computers and eight files of ASTC blocks for phones, about 1.5 MB each. One texture of two layers, so one place among the
sixteen of a shader; 2.8 MB on a phone's card. The original renderer has no place left for it on a computer in the
material of the tiles: there the small things have a copy of that material, SMALL_THING in `src/props.js`.
