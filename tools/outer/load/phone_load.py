"""What a phone would draw of the tiles, at every eighth metre of the outer map and in sixteen directions.

    python tools/outer/load/phone_load.py [--public public] [--limit 79000] [--thin <layout.json> --parts <parts/edges>]

Follows choose() and settle() of src/outer-tiles.js: near tiles nearest first until the cap, but always those within `stand`, far blocks tile by
tile, nearest first, until the total is reached but at least to `least` metres, everything culled by its ball. Street things (up to 1,600 triangles) come on top.
--thin: --public then holds the map without cars at the curb. Takes entries kerbNNN out of the layout until no place is over the limit that was
not over it without them, --parts <folder with kerbNNN.npz>; then edges/build.py, light.py, pack.py again.
"""
import argparse, gzip, json, os, re, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); WEB = os.path.abspath(HERE+'/../../..')
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('--public', default=WEB+'/public'); a.add_argument('--limit', type=float, default=79000); a.add_argument('--thin', default=''); a.add_argument('--parts', default=''); a.add_argument('--at', default=''); a.add_argument('--rule', default='', help='try other numbers: cap=48000,total=85000')
a = a.parse_args(); O = a.public+'/outer/'; src = open(WEB+'/src/outer-tiles.js', encoding='utf8').read()
row = re.search(r'PHONE=\{([^}]*)\}', src)[1]; reach, cap, stand, end, least, total = (float(re.search(k+r':([\d.e]+)', row)[1]) for k in ('reach', 'cap', 'stand', 'end', 'least', 'total'))
for o in filter(None, a.rule.split(',')): globals()[o.split('=')[0]] = float(o.split('=')[1])
I = json.load(open(O+'index.json')); T = I['tile']; N = np.array(I['near'], float).reshape(-1, 9); F = []
for i, j, *_ in np.array(I['far'], float).reshape(-1, 9):
    raw = gzip.decompress(open(O+f'tiles/far/{int(i)}_{int(j)}.bin', 'rb').read())
    head = struct.unpack_from('<5I3f5I', raw); F.append([struct.unpack_from('<hhII', raw, struct.calcsize('<5I3f5I')+12*k) for k in range(head[9])])
FB = np.array(I['far'], float).reshape(-1, 9); key = {(int(n[0]), int(n[1])): k for k, n in enumerate(N)}
R = np.array([(b, i, j, c/3, key.get((i, j), -1)) for b, rows in enumerate(F) for i, j, s, c in rows], float); has = R[:, 4].astype(int); block = R[:, 0].astype(int)
ball = lambda B: ((B[:, 5]+B[:, 7])/2, (B[:, 6]+B[:, 8])/2, np.sqrt((B[:, 5]-B[:, 7])**2+(B[:, 6]-B[:, 8])**2+(B[:, 3]-B[:, 4])**2)/2+1)
# upright phone, 440 x 796: 72 degrees high
half = np.arctan(np.tan(np.radians(36))*440/796); YAW = np.arange(16)*np.pi/8
def seen(B, x, z, yaw):
    "balls that touch the wedge between the left and the right side of the picture"
    cx, cz, r = ball(B); dx, dz = cx-x, cz-z; go = -np.sin(yaw)[:, None]*dx-np.cos(yaw)[:, None]*dz; side = np.cos(yaw)[:, None]*dx-np.sin(yaw)[:, None]*dz
    return (go > -r) & (go*np.sin(half)-np.abs(side)*np.cos(half) > -r)
def view(x, z, yaw, tri, far):
    "triangles in sight for every direction, and which near tiles stand there"
    d = np.hypot(np.maximum(0, np.maximum(N[:, 5]-x, x-N[:, 7])), np.maximum(0, np.maximum(N[:, 6]-z, z-N[:, 8]))); near = np.zeros(len(N), bool); left = cap; held = 0
    for k in np.argsort(d):
        if d[k] >= reach: break
        if d[k] < stand or tri[k] <= left: near[k] = True; left -= tri[k]; held += tri[k]
    away = np.hypot(np.maximum(0, np.maximum(R[:, 1]*T-x, x-(R[:, 1]+1)*T)), np.maximum(0, np.maximum(R[:, 2]*T-z, z-(R[:, 2]+1)*T))); free = ~((has >= 0) & near[has])
    o = np.argsort(away, kind='stable'); s = held+np.cumsum(np.where(free[o], far[o], 0)); k = int(np.searchsorted(s, total, 'right')); stop = end if k == len(o) else min(end, max(least, away[o[k]]-.01))
    open_ = free & (away <= stop); f = np.bincount(block[open_], far[open_], len(F))
    return seen(N, x, z, yaw)@(near*tri)+seen(FB, x, z, yaw)@f, near, open_
def all_views(tri, far, places):
    r = np.array([view(x, z, YAW, tri, far)[0].max() for x, z in places]); return r
tri, far = N[:, 2].copy(), R[:, 3].copy()
if a.at:
    x, z, y = map(float, a.at.split(',')); s, near, open_ = view(x, z, np.array([y]), tri, far); print(f'{s[0]:,.0f} in sight; held {tri[near].sum():,.0f} near in {near.sum()}, {far[open_].sum():,.0f} far in {len(set(block[open_]))}'); raise SystemExit
g = np.array([(x, z) for x0, z0 in {(int(n[0]), int(n[1])) for n in N} for x in x0*T+np.arange(4, T, 8) for z in z0*T+np.arange(4, T, 8)], float)
v = all_views(tri, far, g); o = np.argsort(-v); print(f'{len(g)} places, {len(YAW)} directions each: most {v.max():,.0f}, over {a.limit:,.0f} at {int((v > a.limit).sum())}, median of the places {np.median(v):,.0f}'); print('worst', [(int(x), int(z), int(t)) for (x, z), t in zip(g[o[:8]], v[o[:8]])])
if a.thin:
    # --public holds the map without the cars at the curb; they are put in here and taken out one by one.
    import sys; sys.path.insert(0, HERE); import outer_codec as oc
    allowed = np.maximum(a.limit, v); items = json.load(open(a.thin)); cars = []
    for i in items:
        if not i['id'].startswith('kerb'): continue
        n, f = oc.read_object(f"{a.parts}/{i['id']}.npz")[:2]; t = (int(i['at'][0]//T), int(i['at'][1]//T)); r = np.flatnonzero((R[:, 1] == t[0]) & (R[:, 2] == t[1]))
        if t in key and len(r): cars.append((i['id'], key[t], int(r[0]), len(n['tri']), len(f['tri']), *i['at']))
    C = np.array([c[1:] for c in cars]); names = np.array([c[0] for c in cars]); stay = np.ones(len(C), bool); cn, cr = C[:, 0].astype(int), C[:, 1].astype(int); np.add.at(tri, cn, C[:, 2]); np.add.at(far, cr, C[:, 3])
    close = np.hypot(C[:, 4:5]-C[None, :, 4], C[:, 5:]-C[None, :, 5]) < 7.5; todo = np.arange(len(g)); print(len(C), 'cars', flush=True)
    while True:
        v = all_views(tri, far, g[todo]); bad = np.flatnonzero(v > allowed[todo])
        if not len(bad):
            if len(todo) == len(g): break
            todo = np.arange(len(g)); continue
        todo = todo[bad]; gain = np.zeros(len(C))
        for q in todo:
            x, z = g[q]; s, near, open_ = view(x, z, YAW, tri, far); y = YAW[s > allowed[q]]; much = (s[s > allowed[q]]-allowed[q])[:, None]
            here = np.where(near[cn], seen(N, x, z, y)[:, cn]*C[:, 2], open_[cr]*seen(FB, x, z, y)[:, block[cr]]*C[:, 3]); gain += np.minimum(here, much).sum(0)
        gain *= stay*(1+.2*(close@stay))
        if gain.max() <= 0: print('no car helps any more at', len(bad), 'places'); break
        for k in np.argsort(-gain)[:3]:
            if gain[k] > .6*gain.max(): stay[k] = False; tri[cn[k]] -= C[k, 2]; far[cr[k]] -= C[k, 3]
    v = all_views(tri, far, g); gone = set(names[~stay]); print(len(gone), 'cars taken out,', int(stay.sum()), f'stay; most {v.max():,.0f}, over {a.limit:,.0f} at {int((v > a.limit).sum())}'); json.dump([i for i in items if i['id'] not in gone], open(a.thin, 'w'))
