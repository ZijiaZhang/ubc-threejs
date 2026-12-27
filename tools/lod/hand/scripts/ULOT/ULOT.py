"""The fences of the lot: 3400 wires of 17 mm.

    blender -b --factory-startup -P hand/ULOT/ULOT.py -- <near.glb> <out.glb>

Every second upright wire becomes a strip twice as wide in the plane of the fence, and the one beside it a
strip on edge: together they cover what two wires cover, from the front as well as along the fence. The level
wires run through behind the posts, one strip for two of them. The rest stays as it is near by; what of it goes
into the far version is chosen face by face afterwards.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1]))
import kit2

near, out = sys.argv[sys.argv.index('--')+1:][:2]
P, N, M, names = kit2.load(near)
wire = names.index('metal 394047')
number = kit2.pieces(P, M)
order = np.argsort(number, kind='stable')
uprights, levels, gone = [], [], np.zeros(len(P), bool)
for t in np.split(order, np.flatnonzero(np.diff(number[order]))+1):
    if len(t) != 12 or M[t[0]] != wire:
        continue
    p = P[t].reshape(-1, 3)
    lo, hi = p.min(0), p.max(0)
    q = p[:, [0, 2]]-p[:, [0, 2]].mean(0)
    if hi[1]-lo[1] > 1:
        uprights.append((*(lo+hi)[[0, 2]]/2, lo[1], hi[1]))
    elif np.ptp(q, 0).max() > .5 and hi[1]-lo[1] < .03:
        d = np.linalg.svd(q, full_matrices=False)[2][0]
        u = q@d
        c = p[:, [0, 2]].mean(0)
        levels.append((*(c+d*u.min()), *(c+d*u.max()), lo[1], hi[1]))
    else:
        continue
    gone[t] = True
print(len(uprights), 'upright and', len(levels), 'level wires,', gone.sum(), 'triangles')

faces, look, middle = [], 'metal 394047', (P.reshape(-1, 3).min(0)+P.reshape(-1, 3).max(0))[[0, 2]]/2


def strip(a, b, y0, y1, n):
    """an upright strip from a to b in the plan"""
    c = [np.array([a[0], y0, a[1]]), np.array([b[0], y0, b[1]]), np.array([b[0], y1, b[1]]), np.array([a[0], y1, a[1]])]
    n = np.array([n[0], 0, n[1]])
    if np.cross(c[1]-c[0], c[2]-c[0])@n < 0:
        c.reverse()
    faces.append((c, n, look))


# Uprights that follow each other at the same distance stand in one bay.
W = .036
rows = []
for u in np.array(uprights):
    for r in rows[::-1]:
        if np.hypot(*(u[:2]-r[-1][:2])) < .3 and abs(u[2]-r[-1][2]) < .3 and abs(u[3]-r[-1][3]) < .3:
            r.append(u)
            break
    else:
        rows.append([u])
for r in rows:
    if len(r) < 2:
        d = np.array([1., 0])
    else:
        d = r[-1][:2]-r[0][:2]
        d /= np.hypot(*d)
    n = np.array([-d[1], d[0]])
    n *= np.sign(n@(r[0][:2]-middle)) or 1
    for k, u in enumerate(r):
        e = n if k % 2 else d
        strip(u[:2]-e*W/2, u[:2]+e*W/2, u[2], u[3], d if k % 2 else n)
print(len(rows), 'bays')

# Level wires: one line through all bays that follow each other at the same height.
lines = []
for l in sorted(levels, key=lambda l: (round((l[4]+l[5]), 2), l[0])):
    a, b, y = np.array(l[:2]), np.array(l[2:4]), (l[4]+l[5])/2
    d = (b-a)/np.hypot(*(b-a))
    for m in lines:
        if abs(m['y']-y) > .012 or abs(m['d']@d) < .9999:
            continue
        t = [(q-m['a'])@m['d'] for q in (a, b)]
        side = abs((a-m['a'])@[-m['d'][1], m['d'][0]])
        if side < .02 and min(t) < m['t'][1]+.45 and max(t) > m['t'][0]-.45:
            m['t'] = [min(*t, m['t'][0]), max(*t, m['t'][1])]
            break
    else:
        lines.append(dict(a=a, d=d, y=y, t=[0, np.hypot(*(b-a))]))
print(len(lines), 'lines')
groups = {}
for m in lines:
    s = m['d']*np.sign(m['d'][0] or 1)
    at = m['a']@[-s[1], s[0]]
    ends = sorted([m['a']@s+m['t'][0]*(m['d']@s), m['a']@s+m['t'][1]*(m['d']@s)])
    groups.setdefault((*np.round(s, 2), round(at, 1), *np.round(ends, 0)), []).append((m, s, at, ends))
for g in groups.values():
    g.sort(key=lambda x: x[0]['y'])
    for k in range(0, len(g), 2):
        two = g[k:k+2]
        m, s, at, ends = two[0]
        y, n = np.mean([x[0]['y'] for x in two]), np.array([-s[1], s[0]])
        a, b = s*ends[0]+n*at, s*ends[1]+n*at
        out_ = n*(np.sign(n@(a-middle)) or 1)
        h = .008*len(two)+.001
        strip(a, b, y-h, y+h, out_)
kit2.save(out, P[~gone], N[~gone], M[~gone], names, faces, 'ULOT')
