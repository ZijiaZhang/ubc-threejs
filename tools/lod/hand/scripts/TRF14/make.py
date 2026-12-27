import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
s, near = b.far, b.near
size = np.ptp(s.corners, 1)
# The ribs of the walls lie flat on them in the start and are not seen: every second one stands out instead,
# twice as wide and half as deep again, so that a wall looked along is dark and light as near by.
flat = (s.m == 'metal 81919d') & (size[:, 1] > 7) & (np.hypot(size[:, 0], size[:, 2]) < .2)
strip, turn = s.corners[flat].mean(1), s.face[flat]
b.drop(flat, 'flat ribs')
lo, hi, look = b.boxes(near.m == 'metal 81919d')
at = np.flatnonzero(near.m == 'metal 81919d')
part = pieces(near.corners[at], near.m[at])
d = hi-lo
rib = np.flatnonzero((d[:, 0] < .2) & (d[:, 2] < .2) & (d[:, 1] > 7))
groups = {}
for i in rib:
    p = (lo[i]+hi[i])/2
    t = at[part == i]
    t = t[abs(near.face[t, 1]) < .1]
    n = near.face[t[np.argmin(near.area[t])]]       # the front of a rib is narrower than its sides
    j = np.argmin(np.hypot(strip[:, 0]-p[0], strip[:, 2]-p[2])+(abs(turn@n) < .9)*9)
    n = n*np.sign(turn[j]@n)
    for key, g in groups.items():
        if g[0][1]@n > .99 and abs((g[0][0]-p)@n) < .06 and abs(g[0][3]-hi[i, 1]) < .5:
            break
    else:
        g = groups[len(groups)] = []
    g.append((p, n, lo[i, 1], hi[i, 1]))
count = 0
for g in groups.values():
    n = g[0][1]
    u = np.array([n[2], 0, -n[0]])
    g.sort(key=lambda r: r[0]@u)
    k = 0
    while k < len(g):
        pair = g[k:k+2]
        if len(pair) == 2 and (pair[1][0]-pair[0][0])@u > .35:
            pair = pair[:1]
        k += len(pair)
        p = sum(r[0] for r in pair)/len(pair)
        w, back, front = .03*len(pair), -.05, .032
        # Two sides and no front: the wall behind has its colour. Both are seen from either side (the page draws
        # the backs of faces too), which gives as much shade as two ribs.
        q = [p*[1, 0, 1]+u*a+n*f for a, f in ((-w, back), (-w, front), (w, front), (w, back))]
        y0, y1 = pair[0][2], pair[0][3]
        for (e, f), m in zip(((0, 1), (2, 3)), (-u, u)):
            b.quad([q[e]+[0, y0, 0], q[f]+[0, y0, 0], q[f]+[0, y1, 0], q[e]+[0, y1, 0]], 'metal 81919d', m)
        count += 1
print('  ', len(rib), 'ribs', len(groups), 'walls', count, 'kept')
b.save()
