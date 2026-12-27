import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
s, near = b.far, b.near
# The ball fence: near.mjs keeps every second wire, here every fourth, four times as wide and flat. As much
# black in all, and no line thinner than a pixel of a phone at 40 m.
NET = 'metal 393d40'
lo, hi, look = b.boxes(near.m == NET)
d = hi-lo
up = np.flatnonzero((d[:, 1] > 5) & (d[:, 1] < 6.1) & (d[:, 0] < .05) & (d[:, 2] < .05))
up = up[np.argsort(lo[up, 0])]
c = (lo+hi)[up]/2
u = c[-1]-c[0]
u = np.array([u[0], 0, u[2]])/np.hypot(u[0], u[2])
n, half = np.array([-u[2], 0, u[0]]), .018
q = s.corners
gone = (s.m == NET) & (abs((q-c[0])@n) < .06).all(1) & (np.ptp(q[:, :, 1], 1) > .5) & (np.hypot(np.ptp(q[:, :, 0], 1), np.ptp(q[:, :, 2], 1)) < .05)
b.drop(gone, 'wires')
for k in range(0, len(up), 4):
    i, m = up[k], c[k]*[1, 0, 1]
    b.quad([m+half*x*u+[0, y, 0] for x, y in ((-1, lo[i, 1]), (1, lo[i, 1]), (1, hi[i, 1]), (-1, hi[i, 1]))], NET, n)
posts = list(range(0, len(up), 48))+[len(up)-1]
for f in np.linspace(0, 1, 7):
    for a, e in zip(posts[:-1], posts[1:]):
        p = [c[k]*[1, 0, 1]+[0, lo[up[k], 1]+f*(hi[up[k], 1]-lo[up[k], 1]), 0] for k in (a, e)]
        h = np.array([0, half, 0])
        b.quad([p[0]-h, p[1]-h, p[1]+h, p[0]+h], NET, n)
# letters: their fronts as they are
sign = (near.m == 'plaster 697c8f')
box = near.corners[sign].reshape(-1, 3)
ink = s.hex.astype(int)
bar = ((s.kind == 0) & (abs(ink-[0x34, 0x4e, 0x6c]).sum(1) < 60) & (abs(ink-[0x1e, 0x42, 0x5a]).sum(1) > 8) & (s.corners[:, :, 0].max(1) < -29) & (s.corners[:, :, 1].max(1) < 2))
b.paint(bar, 'plaster 1e425a')           # a bar stood in place of the letters
f = near.face[sign]
side = f[np.argmax(near.area[sign]*(abs(f[:, 1]) < .1))]
fronts = sign & (near.face@side > .95)
out = near.corners[fronts].reshape(-1, 3)@side
b.take(sign & (near.face@side > .95) & ((near.corners@side).min(1) > np.median(out)-.03), up=.01)
RAIL = near.m == 'metal 7a7c7e'
b.rails(RAIL, every=1, apart=2.6, wide=.14, top=0)
# the rails of the stairs, round ones, as flat strips
at = np.flatnonzero(RAIL)
k = pieces(near.corners[at], near.m[at])
slopes = 0
for i in range(k.max()+1):
    c = near.corners[at[k == i]].reshape(-1, 3)
    if min(np.ptp(c[:, 1]), np.hypot(*np.ptp(c, 0)[[0, 2]])) < .5:
        continue
    m = c.mean(0)
    u = np.linalg.svd(c-m, full_matrices=False)[2][0]
    x = (c-m)@u
    p, q, h = m+x.min()*u, m+x.max()*u, np.array([0, .028, 0])
    b.quad([p-h, q-h, q+h, p+h], 'metal 7a7c7e', np.cross(u, [0, 1, 0]))
    slopes += 1
print('  ', slopes, 'sloping rails')
b.bars(50, colour=['7a7c7e', '919697'], wide=.2, long=.8)
b.save()
