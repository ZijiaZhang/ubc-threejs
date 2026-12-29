# Steps, walls and ramps the model lacks

`breaks.py` builds what the street views show and the ground only hints at with a hump or a bank: flights, retaining walls,
garage ramps between walls, seat walls. It comes BEFORE `level.py` (`all.sh` does both).

    python breaks.py build SITE OVERLAY [--only NAME ...] [--jobs 3]     all places about 30 s; OVERLAY/public, /walk/walk.json, breaks.json
    python breaks.py keep                                                after every change here: writes places/steps.json

`keep` tells `level.py` to leave the ground of these places as it is; without it terraces behind walls sink by metres.
Walking test, up and down every flight and against every wall: `node ../../steps/walk.mjs <folder with src/> OVERLAY/public OVERLAY/walk`.

## Entries (`breaks/*.json`)

Sizes come from street views and are marked `estimated by eye`; positions come from edges of the model, buildings and an air photo.

| key | meaning |
| --- | --- |
| `flights` | `id`, `foot` and `top` (lines, same number of points), `steps`, `y` [foot, top], `look` (concrete, seat, pale, stripe, old, aggregate, slabs, stone, brick), `sides` (`cheek` or `none`), `rails` [0, 1], `rail` (dark, white, green, red), `landings` |
| `walls` | `id`, `line` (the face on the low side), `high` (a point on the earth side), `thick`, `foot` and `top` (a number or one a point; no `foot`: as the ground is), or `up`; `m` (concrete, white, old, dark, board, ribbed, brick, stone, pale, blocks, buff), `cap`, `rail` (tube, dark, white, picket, fence, mesh, hand, glass), `rail_all` |
| `zones` | `polygon` with a level: `y` (number, `fit`, `level`, `now`, `mend`: evenly between the heights around it) or `line` [[x, z, y], ...] with `on` (metres that stay level beside it), `rise` (from the line evenly to today's ground so many metres away); `only` (`road`, `walk`), `all` (lawn and beds too), `clear` (metres the zone keeps off steps and walls that stand there already), `surface` (number of the ground, 14 asphalt, 17 concrete, 6 bed) |
| `gone` | polygons in which old things are taken away; `{"polygon": ..., "keep": "paving"}` leaves the paving |
| `only ground` | true: only the earth moves, as below the floor of a room; paving, furniture and plants stay. `"plants"`: plants and the visitor go along, paving and kerbs stay, as where a lawn comes up to a slab |
| `ease` | metres over which the change ends outside (5) |

An earlier zone wins over a later one, flights and walls win over zones. A zone with a `line` is level across the line, so let two
zones meet at right angles to it. Before a door keep the ground 2 cm below the slab of the building, or a visitor stops there.
A sidewalk that `level.py` makes even needs no zone in front of a new wall (`wesbrook-bed`).

New files are columns 907 (flights, walls) and 947 (paving that was cut). Triangles that run over a new edge go below the ground
and are laid again in pieces, those of the ground in `laid.bin`. No light is baked, barriers and `src/step-pits.json` are work for `all.sh`.
