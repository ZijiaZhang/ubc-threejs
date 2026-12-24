"""Writes the object files of the village and of Block F.

python build.py [id ... | rows | blockf]     into $OUT, or <scratch>/outer/e/parts/village

Every building has a function in mixed, courts, centre, rows or blockf. data/places.json holds size, place and turn of
each (survey, satellite and street view), data/ground.npz the height of the page's ground round it (ground.py).
solid.json (walker), lamps.json (lanterns) and doors.json (for paths) are written with every run, also for a few ids.
"""
import importlib, json, sys, time, os
import numpy as np
from kit import *
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('OUT') or os.path.normpath(os.path.join(HERE, *['..'] * 4, 'e', 'parts', 'village'))
V = {b['id']: b for b in json.load(open(HERE + '/data/places.json'))}
G = np.load(HERE + '/data/ground.npz')

def heights(id):
    """Heights (rows of z) and the corner x, z and the step of their grid."""
    h = np.cumsum(G[id], 1) / 1000.; return np.where(h < 0, np.nan, h), *G[id + '_at']

MAKERS = dict(mixedE=('mixed', 'east'), mixedW=('mixed', 'west'),
              courtNW=('courts', 'northwest'), courtNE=('courts', 'northeast'), courtSW=('courts', 'southwest'), courtSE=('courts', 'southeast'), wesN=('courts', 'wes_north'), wesS=('courts', 'wes_south'),
              towerN=('centre', 'north_tower'), towerS=('centre', 'south_tower'), shopsN=('centre', 'shops'), regent=('centre', 'college'))
ROWS = dict(allK='allk', allT='allt', kingsN1='kings_n1', kingsS1='kings_s1', kingsS2='kings_s2', kingsN2='kings_n2', kingsL='kings_l', kingsC='kings_c', torN1='tor_n1', torN2='tor_n2', torN3='tor_n3', manorW='manor_w', manorE='manor_e', manorM='manor_m',
            lodge='lodge', garages='garages', dalH1='dal_h1', dalH2='dal_h2', dalW='dal_w', dalWlow='dal_low', fratW='frat', fratE='frat_e', acN='ac_n', acM='ac_m', acS='ac_s', shell='shell', chapel='chapel', chapelPorch='chapel_porch', shopsW='shops_w')
MAKERS.update({k: ('rows', v) for k, v in ROWS.items()})
BLOCKF = dict(bfTower='cedar', bfBlvd='boulevard', bfShops='shops_flats', bfAcadia='acadia', bfCommunity='community', bfLowE='low_east', bfLowS='low_south')
MAKERS.update({k: ('blockf', v) for k, v in BLOCKF.items()})

def maker(id, x=None, z=None, turn=None):
    b = V[id]; H, x0, z0, step = heights(id); nz, nx = H.shape
    x, z, turn = x if x is not None else b['x'], z if z is not None else b['z'], turn if turn is not None else b['turn']
    r = math.radians(turn); c, s = math.cos(r), math.sin(r); base = b['ground']
    def ground(a, b):
        a, b = np.asarray(a, float), np.asarray(b, float); X = (x + a * c - b * s - x0) / step; Z = (z + a * s + b * c - z0) / step
        i, j = np.clip(np.floor(X).astype(int), 0, nx - 2), np.clip(np.floor(Z).astype(int), 0, nz - 2); f, h = np.clip(X - i, 0, 1), np.clip(Z - j, 0, 1)
        return (H[j, i] * (1 - f) + H[j, i + 1] * f) * (1 - h) + (H[j + 1, i] * (1 - f) + H[j + 1, i + 1] * f) * h - base
    return Building(id, x, z, turn, base, ground)

SPOT = .75          # a lit shop (.42 and more) gives the pavement most of what a street lantern gives, a front door much less
ROOM = 66           # 832 live lamps less 543 of the campus and 223 lanterns on the streets (edges/furniture.py)

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    ids = sys.argv[1:] or list(MAKERS); solid = {}; near = far = 0
    p = OUT + '/solid-parts.json'; solid = json.load(open(p)) if os.path.exists(p) else {}
    ids = dict(rows=list(ROWS), blockf=list(BLOCKF)).get(ids[0], ids)
    for id in ids:
        t = time.time(); m, f = MAKERS[id][:2]; B = getattr(importlib.import_module(m), f)(lambda i=id, **k: maker(i, **k)); n, q = B.save(OUT)
        solid[id] = dict(outlines=B.outlines, walls=B.walls, ramps=B.ramps, lamps=B.lamps, doors=B.doors); near += n; far += q
        print(f'{id:12s} near {n:6d} far {q:5d}  {time.time() - t:.1f} s')
    print('together', near, far)
    json.dump(solid, open(p, 'w'))
    oc.write_solid(OUT + '/solid.json', *[[q for v in solid.values() for q in v[k]] for k in ('outlines', 'walls', 'ramps')])
    # Lit shops and front doors shine live in the page (load/lamps.py), the small lamps on the walls are traced.
    lamps = [q for v in solid.values() for q in v.get('lamps', []) if q[4] > 0]
    json.dump([q for q in lamps if q[4] < .39], open(OUT + '/lamps.json', 'w'))
    # The page has room for so many beside the lanterns on the streets (lanterns.py): of two close together one shines for both.
    spots, reach = sorted((q for q in lamps if q[4] >= .39), key=lambda q: -q[4]), 5.
    while True:
        kept = []
        for q in spots:
            near = min(kept, key=lambda k: np.hypot(k[0] - q[0], k[2] - q[2]), default=None)
            if near is None or np.hypot(near[0] - q[0], near[2] - q[2]) > reach: kept.append(list(q))
            else: near[4] = min(near[4] + .3 * q[4], 1.4 * q[4])
        if len(kept) <= ROOM: break
        reach += .25
    print(len(spots), 'lamps under roofs, live', len(kept), 'at least', round(reach, 2), 'm apart')
    json.dump([[*q[:4], round(q[4] * SPOT * (1.5 if q[4] >= .42 else 1), 2)] for q in kept], open(OUT + '/spots.json', 'w'))
    json.dump([q for v in solid.values() for q in v.get('doors', [])], open(OUT + '/doors.json', 'w'))
