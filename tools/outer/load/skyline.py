"""How much of the real skyline is still missing in the page, with the new objects in (section 8, number 1).

    D:/UBC/ubc-web-source/.venv/Scripts/python.exe tools/outer/load/skyline.py [--parts S/outer/parts] [--none] [--crowns <file.npz with xyz f4>]

The survey (S/edge/chm.npz, 2 m) says what stands there and how high. A cell is missing when it is over 1.2 m high and the page has neither
a building nor a tree there. A new object fills a cell when it is at least .6 of the surveyed height or ends less than 1.5 m below it.
Counts, over all directions, how often the highest thing in sight is a missing one. Goal: homes and village below 25 % (hedges and trees
of the survey that belong to package B count as missing until they are there; the line 'only what is not a tree' leaves them out).
"""
import argparse, contextlib, glob, io, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
OUTER = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..')); PLAN = os.path.join(OUTER, '..', 'edge', 'planner', 'pl2.py')
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('--parts', default=os.path.join(OUTER, 'parts')); a.add_argument('--none', action='store_true'); a.add_argument('--crowns', default=''); a = a.parse_args()
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(PLAN, encoding='utf-8').read().split('for n,q in G.items():')[0])
import numpy as np
import outer_codec as oc

top_of = np.full((H, W), -99., 'f4')
def put(x, y, z):
    i, j = ((z+1536)/2).astype(int), ((x+1280)/2).astype(int); k = (i >= 0) & (j >= 0) & (i < H) & (j < W)
    np.maximum.at(top_of, (i[k], j[k]), y[k].astype('f4'))
count = 0
if not a.none:
    for path in glob.glob(os.path.join(a.parts, '*', '*.npz')):
        o = oc.read_object(path)[0]
        if path.endswith('.part.npz') or not len(o['tri']): continue
        c = o['xyz'][o['tri']]; count += 1
        # Points every metre or closer on every triangle.
        side = np.sqrt(((c-np.roll(c, 1, 1))**2).sum(2)).max(1); n = np.clip(np.ceil(side), 1, 40).astype(int)
        for m in np.unique(n):
            q = c[n == m]; u, v = np.meshgrid(np.arange(m+1)/m, np.arange(m+1)/m); f = (u+v <= 1.0001).ravel(); u, v = u.ravel()[f], v.ravel()[f]
            p = q[:, 0, None]*(1-u-v)[None, :, None]+q[:, 1, None]*u[None, :, None]+q[:, 2, None]*v[None, :, None]; p = p.reshape(-1, 3); put(p[:, 0], p[:, 1], p[:, 2])
if a.crowns:
    p = np.load(a.crowns)['xyz']; put(p[:, 0], p[:, 1], p[:, 2])
new = top_of-dem; filled = nd.maximum_filter(new, 3); there = (filled >= .6*chm) | (filled > chm-1.5) & (filled > .5)
miss &= ~there
def skyline(p):
    x, z = p; i, j = int((z+1536)/2), int((x+1280)/2); eye = dem[i, j]+1.66
    r, c = ((z+sz+1536)/2).astype(int), ((x+sx+1280)/2).astype(int); inside = (r >= 0) & (r < H) & (c >= 0) & (c < W); r, c = r.clip(0, H-1), c.clip(0, W-1)
    top = np.where(inside, dem[r, c]+np.where(steps < 9, 0, chm[r, c]), -5); e = np.degrees(np.arctan2(top-eye, steps)).clip(-20, 60); k = e.argmax(1); n = np.arange(len(az))
    m = (miss[r, c] & inside)[n, k]; return m.mean(), (m & (chm[r, c][n, k] < 9)).mean()
print(f'{count} new objects')
spots = dict(newton=(518, -1040), mall=(452, -306), pkwy=(582, -292), knox=(811, -364), acadia=(937, -349), chancellor=(543, -740), torontoW=(965, 203), shops=(875, 0), kings=(1000, 128), regent=(733, 70), lelem=(1215, 63), swmarine=(752, 1877), w16=(1628, 1049))
for name, p in spots.items():
    m, low = skyline(p); print(f'{name:11s} {100*m:3.0f} % of the skyline missing, {100*low:3.0f} % things below 9 m')
for name, q in G.items():
    r = np.array([skyline(p) for p in q]).mean(0); print(f'{name}: {100*r[0]:.0f} % missing, {100*r[1]:.0f} % things below 9 m')
