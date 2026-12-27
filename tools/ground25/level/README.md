# Level ground

Makes paving, roads and plazas flat where they are flat in reality, on the finished site. The site is only read; the result
is an overlay with the changed files.

    python level.py preview SITE NAME [--out FOLDER] [--look=x,z,heading[,tilt] ...]   one place, about 15 s, writes no site files
    python level.py build SITE OVERLAY [--only NAME ...] [--jobs 4]                    all places, OVERLAY/public and /src
    python level.py check SITE OVERLAY [--only NAME ...] [--out FOLDER]                numbers and pictures of a built overlay

SITE is a public folder, or several, best first: `"a;b"`. Python with numpy, scipy, shapely, embreex, pillow. `preview` and
`check` write `FOLDER/level/NAME.txt`, `NAME-top.jpg` (before and after from above, heights three times, a line every 5 cm,
red = two surfaces go through one another) and `NAME-eye1.jpg` (plain view from eye height).

## Places

`places/*.json`, each a list of entries; everybody writes a file of their own. Mostly a polygon and a mode are enough:

    {"name": "bus-loop-lane", "polygon": [[x, z], ...], "mode": "slope", "reason": "what the street view shows"}

| key | meaning |
| --- | --- |
| `mode` | `plane`: one even plane (forecourts, courts); `slope` (default): even, may bend slowly over 20 m; `smooth`: only short humps go |
| `stiff` | a number instead of the mode: humps shorter than about 5 times this many metres go away (plane 40, slope 4.5, smooth 2.5) |
| `levels` | `[{"at": [x, z], "y": 81.2, "reach": 1}, {"line": [[x, z], [x, z]], "y": [81.2, 81.6]}]` given heights; `"y": "now"` = as today |
| `kerb` | height of the kerbs in m (default 0.13), 0 = road and walk are flush |
| `cut` | lines that part two surfaces the tool joined, `[[[x, z], [x, z]], ...]` |
| `keep` | polygons that stay at the present height |
| `stay`, `lay` | polygons: objects in them that must not move (walls), or that are paving and have to lie on the ground |
| `look` | views for the pictures: `[[x, z, heading, tilt], ...]`, heading 0 = north, 90 = east |
| `off` | true: leave the entry out |

Draw the polygon some metres larger than the bad spot, along real borders if possible: the change ends 6 m outside of it.
Places may overlap or touch; they are joined softly and the order of the entries does not matter.

## What it does

1. Hard ground that hangs together gets one even surface, as near as possible to the present one; it is fastened to doors,
   floors of buildings, steps and the ground around. Beside a kerb the walk gets its own height above the road, at ramps both meet.
   Drops of more than 20 cm part surfaces; lawns and beds follow and are as before after some metres.
2. Paving, marks and kerbs lie on the new ground at one height; rigid things move as one by the change below their feet; rails and
   hedges bend with it; walls, steps and buildings stay.
3. Plants, beds, laid lawn, lamps, light charts, barriers, floors under roofs, landing heights, stand-in ground, small things
   (props/small), lists, sizes and checksums follow. Corners, colours and light coordinates stay as they are.

## Limits

- Steps and retaining walls do not move: a flight that itself stands wrong is work for `../steps`.
- No corners are added. Where triangles are 8 m long a surface can only bend at their corners.
- Heights only; a wrong border between road and walk stays wrong.
