# Models of the small things

`kinds.py` turns a row of `list.json` (class, words, size, count) into a mesh in the format of
`public/props`. It reuses pieces that the site already has and builds the rest in the same finishes.

    import kinds
    angle = kinds.turn(kind, angle)                 # back, front or arm where the words say so
    t = kinds.make(cls, kind, length, width, count, seed, posts=None, path=None, radius=None, look=None)
    q = kinds.place(t, x, z, ground, angle)         # ground(x, z): levels for arrays of places

- Own frame: metres, x along the long side, front to +z, ground at y = 0. A bench has its back at -z,
  the arm of a lamp or phone points to +x. `posts` and `path` are given in this frame
  (`kinds.local(points, x, z, angle)`); `kinds.told(kind, count, x, z, angle)` gives the posts where the
  words name the place of every one.
- `look` tells the shape by numbers instead of words, metres and degrees; `SHAPES` has a function for each.
  The main numbers:

  | shape | numbers (default) |
  |---|---|
  | `road lamp` | `high`, `reach`, `rise` of the curved arm; `tone` grey or brown; `rod`, `box` and `blades` for signs, `arms` and `low` for signal heads, `board` |
  | `square lamp` | `high`, height of the four `spots`, `dome` and `reach` of the single head, `banner` from and to |
  | `disc lamp` | `high`, `disc` across; `foot` yellow or round, `second` light, `tone` |
  | `mast` | `high`, `reach` of the four heads |
  | `phone` | `high` with the rod, `column` |
  | `pylon` | `high`, `foot` |
  | `info board` | `high`, `panel` width, lower and upper edge; the plan on it is a free drawing, no map |
  | `letter box`, `station` | `high` |
  | `post` | `thick`, `high`, `tone`; `square`, `bands` and `rings` at heights, `strip`, `lock`, `sleeve`, `chain` to a place |
  | `padded wall` | `high`, `pads` from and to |
  | `slatted wall`, `loop bench`, `plank bench` | `high` |
  | `seat step`, `kerb ring` | `high`; `every` block of the ring |
  | `barred hoops` | `wide`, `high`, height of the `bar` |
  | `grey double bench`, `metal cafe` | none |

  A shape may give `even`, metres: its base follows the ground smoothed over that length, so the top runs over hollows
  (`seat step`).
  No shape carries words that can be read, brand names or logos.
- `levels` is the mesh of the page a triangle belongs to: 0 far, 1 fittings, 2 fine. Only 0 and 1 stop
  the walker and throw a shadow, so whoever writes the files needs one file per level.
- Every post, hoop, stone and block is a `piece` with a ground height of its own; walls follow the ground.
- `footprints` has one outline per piece, `footprint` one around all; `height` is above the ground.
- `plants` are rows for `new.json` of `ground25/steps/world.mjs`; `lamps` are places of the light, in the
  order of `finishes/street-lamps.json` without the height. The light itself needs a bake.
- `make` gives `None` for works of art, the glass roof over the bus loop and water in the ground;
  `kinds.why(cls, kind)` tells the reason.

Files:

- `mesh.py` boxes, tubes, turned shapes, walls along a line
- `take.py` writes `library.npz`, the pieces taken over from the site (needs the inventory of ground25)
- `kinds_check.py` makes every row once: faults, triangles, and with a work folder the packed bytes
- `sheet.py` contact sheet in the page, on a sports field, new things beside old ones

Copies pack well because everything goes in steps: four variants a kind, lengths and stones in steps of
0.1 m, round things never turned. Put many things into one file.
