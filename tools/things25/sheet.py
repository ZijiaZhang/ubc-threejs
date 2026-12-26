"""Contact sheet in the page: the new things in rows on a sports field, beside them pieces that the site has.

    python tools/things25/sheet.py <public> <run folder>
    mkdir <browser slot>; SLOT=<browser slot> node tools/ground25/tests/shoot.mjs <run folder> <pictures> <run folder>/views.json [day|dusk|phone]

Writes only into the run folder: a public/ with the changed files, to be laid over the site for the
pictures. Heights come from the ground of <public>."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'ground25/steps'), str(HERE.parent/'ground25')]
import kinds
import kinds_check
from build import Ground

FIELD, X0, Z0 = '562,1340,646,1446', 577., 1352.
# rows from north to south, seen from the south. A text is a new thing: class, words, length, width, count;
# a text with '=' at the front is a piece of the site as it stands there: object, which of its groups
ROWS = [
    [('=Village | Promenade seat 1', 0), ('bench', 'bench with back', 1.8, None, 1), ('bench', 'wooden bench with back', 1.9, None, 1), ('bench', 'bench with back, light slats', 1.8, None, 1), ('=KAIS | Street furniture', 0),
     ('bench', 'bench with back in metal', 1.8, None, 1), ('bench', 'bench without back', 2.1, None, 1), ('=Walk | Slatted seat', 0), ('bench', 'light bench without back', 4.1, None, 1), ('bench', 'red bench', 2.3, None, 1), ('bench', 'bench, light slab', 1.9, None, 1)],
    [('bench', 'square wooden platform bench', 1.7, None, 1), ('bench', 'wide wooden seat block 1.1 m', 3., None, 1), ('bench', 'timber bench with concrete ends', 2.4, None, 1), ('bench', 'wooden lounger with raised head', 1.8, .65, 1), ('bench', 'wedge-shaped timber seat, 1.3 m wide', 4., None, 1),
     ('bench', 'bench with back, light slabs', 2., None, 1), ('bench', 'round concrete stool 0.6 m', None, None, 1), ('seat wall', 'round concrete seat', 1.3, None, 1), ('seat wall', 'light concrete seat wall 0.55 m wide', 5., None, 1), ('seat wall', 'curved low concrete seat wall, 0.45 m wide', 5.4, None, 1)],
    [('bench', 'curved double bench with a back in the middle and arms every 1.9 m', 7.6, None, 1), ('bench', 'curved timber bench 0.8 m wide', 7., None, 1), ('seating group', 'bleacher with several rows of white seats, 2.6 m wide', 6.2, None, 1), ('seating group', 'yellow seats close together', 3., None, 5), ('seating group', 'two round concrete stools 0.6 m wide', 1., None, 2)],
    [('=Vanier grounds | Picnic table 1', 0), ('picnic table', 'picnic table', 2.3, None, 1), ('picnic table', 'long table with separate benches, red', 2.6, None, 1), ('picnic table', 'yellow picnic table', 1.9, None, 1), ('picnic table', 'white picnic table with two benches', 1.9, None, 1), ('seating group', 'cafe table with four loose chairs', 2., None, 1),
     ('seating group', 'round white table 0.8 m with chairs', None, None, 1), ('seating group', 'table with chairs below a dark parasol 2.3 m wide', None, None, 1), ('seating group', 'table below a turquoise square umbrella of 1.8 m side', 1.8, None, 1)],
    [('=Life | Steel cycle hoops', 0), ('bike rack', 'row of 5 single hoops', 3.4, None, 5), ('bike rack', 'row of six ring racks 0.75 m apart', 3.8, None, 6), ('bike rack', 'hoops one behind the other', 2.2, None, 3), ('bike rack', 'straight rack, upright bars in a frame', 1.9, None, 1), ('bike rack', 'rail rack on two feet', 1.6, None, 1), ('bike rack', 'wide hoops 2 m long, 1 m apart, between two rails', 4., None, 5)],
    [('=bollard 17', 0), ('bollards', 'row of 4 bollards', 3.6, None, 4), ('bollards', 'row of slim posts', 3.6, None, 4), ('bollards', 'row of thick posts', 3., None, 3), ('bollards', 'posts with bright tops (bollard lights)', 3., None, 3), ('bollards', 'low posts at the edge of the lawn', 3.6, None, 3), ('bollards', 'low concrete posts', 2.4, None, 3),
     ('hydrant', 'hydrant', None, None, 1), ('hydrant', 'hydrant with a pale yellow top', None, None, 1), ('post box', 'red post box 0.6 m wide', None, None, 1), ('bin', 'wide box 1.5 by 0.6 m', None, None, 1), ('fountain or drinking water', 'drinking fountain', None, None, 1)],
    [('planter', 'round concrete planter 1.9 m wide, about 0.6 m high', None, None, 1), ('planter', 'raised planting box 1.3 m wide', 3.5, None, 1), ('planter', 'raised wooden planting box', 1.79, 1.3, 1), ('planter', 'long raised beds with round ends, 3.1 x 1.0 m', 3.1, None, 1), ('planter', 'stone troughs with plants', .8, None, 1),
     ('planter', 'box of light stone or concrete', 1.6, .75, 1), ('planter', 'square raised bed with a tree, light stone rim 0.3 m wide', 3.3, None, 1), ('=Brockhouse | Boulders', 0), ('big stones', 'boulder', 1.1, None, 1), ('big stones', 'white boulder', 1., None, 1), ('big stones', 'row of boulders 0.6 m', 3.4, None, 5), ('big stones', 'boulder', 1.9, None, 1), ('big stones', 'upright stone, shadow 1.8 m', None, None, 1)],
    [('=Flagpole | Diffuser rings and globes', 1), ('street lamp', 'globe lamp', None, None, 1), ('street lamp', 'globe lamp on arm with banner', None, None, 1), ('street lamp', 'double lamp', None, None, 1), ('street lamp', 'road lamp', None, None, 1), ('street lamp', 'tall road lamp', None, None, 1), ('street lamp', 'tall mast with four lamp heads', None, None, 1),
     ('emergency phone', 'emergency phone column', None, None, 1), ('flagpole', 'flagpole with banner', None, None, 1), ('flagpole', 'flagpole with flag', None, None, 1), ('guide post or board', 'board between two posts, about 2 m high', 1.6, None, 1), ('guide post or board', 'upright board 0.9 m wide on a base', .9, None, 1), ('guide post or board', 'board on a post, 1.3 m wide', 1.3, None, 1)],
    [('bus shelter', 'glass shelter with a dark end panel 3.6 x 1.65 m', 3.6, None, 1), ('bus stop', 'bus shelter 4.7 x 2 m, with stop pole', 4.7, None, 1), ('bus shelter', 'shelter with curved pale roof 4 x 2 m', 4., None, 1), ('bus stop', 'bus stop pole with sign', None, None, 1), ('fountain or drinking water', 'round basin, 0.65 m high', 3.4, None, 1)],
]


def main():
    from take import Pieces, turned
    public, run = sys.argv[1], Path(sys.argv[2])
    work = run/'work'
    work.mkdir(parents=True, exist_ok=True)
    world = str(HERE.parent/'ground25/steps/world.mjs')
    subprocess.run(['node', world, 'out', public, FIELD, str(work)], check=True)
    G, box = Ground(work), [float(v) for v in FIELD.split(',')]
    ground = lambda x, z: G.height(np.asarray(x, 'f8'), np.asarray(z, 'f8'), box)[1]
    S, parts, views, z, bad = Pieces(), [], [], Z0, []
    for k, row in enumerate(ROWS):
        x = X0
        for j, q in enumerate(row):
            if q[0][0] == '=':
                try:
                    p, n, c, i, t = S.get(q[0][1:], q[1])
                except IndexError:
                    bad.append(q[0])
                    continue
                p, n = turned(p, n, 'back' if np.ptp(p[:, 1]) > .8 and 'seat' in q[0].lower() else 'long' if np.ptp(p[:, 1]) < 3 else 'as')
                t = dict(vertices=p, normals=np.rint(n*127), colours=c, indices=i, levels=t, at=np.zeros((1, 2)), piece=np.zeros(len(p), int), line=np.zeros((len(p), 2)), plants=[], lamps=[], round=False)
            else:
                t = kinds.make(*q, seed=11*k+j)
            a, b = t['vertices'][:, 0].min(), t['vertices'][:, 0].max()
            parts.append(kinds.place(t, x-a, z, ground))
            x += b-a+(1.1 if k < 7 else 1.6)
        # three pictures a row
        n = max(int(np.ceil((x-X0)/(9. if k < 7 else 13.))), 1)
        far = 5.6 if k < 7 else 11.
        views += [dict(id=f'row{k}-{e}', name=f'row {k}', view=[round(X0+(x-X0)*(e+.5)/n, 1), round(z+far, 1), 0, -.13 if k < 7 else .12]) for e in range(n)]
        z += 7. if k < 6 else 13.
    tiles = kinds_check.write(work, {(979, 0): parts})
    plants = [p for q in parts for p in q['plants']]
    (work/'new.json').write_text(json.dumps(dict(tiles=tiles, plants=plants)))
    (work/'files.json').write_text('[]')
    for f in ('y.f32', 'xyz.f32', 'ns.i8', 'flat.u8'):
        (work/f).write_bytes(b'')
    (run/'views.json').write_text(json.dumps(views, indent=1))
    subprocess.run(['node', world, 'in', public, str(work), str(run/'public')], check=True)
    print(len(parts), 'things,', len(views), 'pictures; not found:', bad)


if __name__ == '__main__':
    main()
