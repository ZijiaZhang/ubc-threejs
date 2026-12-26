## Seen on the pictures

24 places along the main walks, live and new from the same standpoint in daylight, each beside the air photo.
On these sheets number, place and direction agree with the photo, nothing floats and nothing stands before a
door. Repaired after the first round (the second round shows it):

- New posts were grey-brown beside the black ones of the site: they have the same black paint now.
- Wooden tables and benches were mostly weathered grey; the photo shows light wood. Now one in eight is grey, and
  those that the photo describes as grey.
- Seats and tables of the roof lawn over the bus loop stood in the hall below it. What the photo shows on top of a
  roof of the model is left out now.
- A hydrant in Wesbrook Village had been moved as if it were a post. It stays, the post is new.
- The three bowls of flowers at the west end of University Boulevard stood where the photo has empty paving, just
  behind the row of posts. The photo has five on the turning circle: the three moved there, two are new, with
  the same shape and green plants instead of red flowers (a copy of the flowers would cost 36,000 triangles each).

Left as it is:

- Posts, benches and tables follow the photo, the beds and lawns are those of the model. In a few places a thing
  that stands at the edge of paving in reality stands in a bed or on grass (nine short posts at x 117, z 250).
- The ground keeps the baked shade of what went away: soft dark spots at old places, seen at x -70, z 8. New
  things have no baked shade of their own. Both go with the next bake.
- New lamps shine without shadows until `tools/campus/lamp_depth.py` has run.
- The planned middle line of some walks runs through things that stand there in reality; the walker gets past beside
  them. Where the script finds no way past (row of stone boxes at x 897, z 645, a table at x -384, z -278) it only
  fails to get back onto the line: walked by hand 1.5 to 3 m beside them, both ways are free.
- `gap` in the geometry check: covers, collars and rounded bottoms that end above the ground while the foot
  stands in it. The reported stones lean deeper into each other, or into a thing of the model, than allowed, and
  one moved bench (x 372, z 346) sinks 3.5 cm. Left as they are.
- Things of the model that could not move ("it stays where it was" in the table above) stand where the photo does not have them.
- A dark slab, 4.9 m long, in the paving at x -160, z -205 is a bench or a drain: not built.

Not tried: phones, other times of day (at night only two of the corrected lamps, before and after), the new steps and walls (this trial ran on the ground alone).

## After the closer look (`seen.py`)

172 rows were corrected, 24 things are new, 17 things of the model went away. Each row says in `note` what is
measured and what is estimated by eye. The list of what was seen but could not be confirmed is not in the data.

- The three seat steps at x 378, z 781 lie on their measured line now, and their tops run even, as the 2025 survey has
  them (5 cm along the line). The model has a slope there instead of terraces: the outer edge stands about 0.2 m out of
  the lawn, 0 to 0.35 m at a few places. Only another ground can change that. The hole in the lawn between the outer and
  the middle row (x 376 to 388, z 777 to 782) is closed by `tools/ground25/steps/lawns.json`.
- Two unchanged things sit too low, because the lawn laid beside new walls was not seen when they were placed: bench
  A616 (142.9, 517.7), its lowest top 2 cm above the lawn, and seat wall A887 (464.5, 1372.0), 0.39 m too deep.
- Eight square lamps of the model stood 0.8 to 3.6 m beside the measured foot. New ones stand there, and the street
  names that hung on three of them went along. Posters on the old posts are gone with these.
- The lamps that changed have an empty layer in `finishes/lamp-depth.bin`: they shine without shadows until
  `tools/campus/lamp_depth.py` has run. All other lamps keep theirs.

Seen on street views, not built, because the photo of 2025 does not show them well enough to measure. The places are rough:

- About 16 plain hoops in a row of 25 m, south of the Kaiser entrance (x 250 to 262, z 530 to 560). Between branches the
  photo shows bicycles or something like them at x 257 to 263, z 531 to 539, no single hoop.
- About ten hoops with one level bar each, 0.9 m apart, at the foot of the flight OSM-1547816351 at the Wesbrook
  Building (x 289 to 294, z 171 to 178). On the photo there is deep shade and a tree.
- Dark wedge-shaped seat blocks about x 185 to 200, z 14 to 30. The photo has pale slabs and seat walls there, which stand
  in the model, and nothing dark.
- A closed evergreen hedge, about 4 m high, between East Mall and the bleachers A285 and A286. The photo has a closed row
  of green crowns there (x 697 to 715, z 944 to 972); the model has four trees and shrubs.
- A blue building sign on the forecourt of the Learning Centre: not found on the photo.
- A sign post with two small boards at the bus loop. Its foot is at the end of the railing, x 449.4, z -74.6 (0.3 m), by its
  shadow on the photo, which is 3 m long; the boards throw theirs at z -76.0 and -76.5. What the boards are is not known,
  so nothing stands there yet.

## What only a photo on the ground can settle

Of what is not in `seen.py` yet:

- Heights of everything: the air photo shows place, length and direction. Seats are 0.41 to 0.45 m, flagpoles
  5 or 7 m by assumption.
- What the dark slab named above is.
- The type of bike racks (hoops, rails, waves), benches (arms, finish) and posts (band, light in the head, chain
  between them), wherever the list says only "bench", "post" or "rack".
- Heads of the street lamps without `look`: globe, cap or flat head, number of arms, colour of the pole.
- Which side of a bench without words about its back is the front, and which way the bus shelters open.
- Signs: colours, text and maps on boards, bus stops and phones. New ones carry none.
- 20 works of art: place known, shape unknown.
- What trees, roofs and deep shade hide: most bins, half of the benches and bike racks, many phones and hydrants.
- The 53 things that are not on the photo, but were looked at only once: do they still stand?
- Loose furniture (tables and stools on terraces, yellow and red seats): one day in 2025, it moves.
- What grows in the bowls and boxes, and how high the raised beds are.
