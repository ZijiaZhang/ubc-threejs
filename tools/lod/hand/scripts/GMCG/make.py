import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# Twelve columns of black louvres between the windows: dark ground, every second slat twice as high.
lo, hi, look = b.boxes(b.near.m == 'plaster 242524')
slats = b.boxes(b.near.m == 'metal 9ca09f')
c = b.far.corners
for i in np.flatnonzero(hi[:, 1]-lo[:, 1] > 12):
    a, d = lo[i], hi[i]
    inside = ((c > a-.12) & (c < d+.12)).all(2).all(1) & (abs(b.far.face[:, 1]) < .2)
    size = np.ptp(c[:, :, 1], 1)
    b.drop(inside & (np.char.startswith(b.far.m, 'metal') | np.char.startswith(b.far.m, 'plaster')) & (size > 2), 'grey plate')
    s = (slats[0] > a-.25).all(1) & (slats[1] < d+.25).all(1)
    some = np.flatnonzero(s)
    some = some[np.argsort(slats[0][some, 1])]
    # the front of the slats: the long side that is further from the middle of the building
    P = b.near.corners[b.inside(b.near, np.r_[a-.25, d+.25]) & (b.near.m == 'metal 9ca09f') & (abs(b.near.face[:, 1]) < .1)]
    n = b.near.face[b.inside(b.near, np.r_[a-.25, d+.25]) & (b.near.m == 'metal 9ca09f') & (abs(b.near.face[:, 1]) < .1)]
    n = n[np.argmax((n*[a[0]+d[0], 0, a[2]+d[2]]).sum(1)*(abs(n[:, 0]) > .7))]
    u = np.array([-n[2], 0, n[0]])
    q = P.reshape(-1, 3)
    u0, u1, front = (q@u).min(), (q@u).max(), (q@n).max()
    at = lambda s, y, f: s*u+[0, y, 0]+f*n
    back = front-.085
    b.quad([at(u0, a[1], back), at(u1, a[1], back), at(u1, d[1], back), at(u0, d[1], back)], 'plaster 242524', n)
    for j in some[::2]:
        y = slats[0][j, 1]
        b.quad([at(u0, y, front), at(u1, y, front), at(u1, y+.125, front), at(u0, y+.125, front)], 'metal 9ca09f', n)
b.bars(110, colour=['9ca09f', 'a0a3a5', '9ca0a1'], wide=.2, long=.5, box=[-21, .1, -25, 22, 13.2, 26], level=True)
b.bars(110, colour=['9ca09f', 'a0a3a5', '9ca0a1'], wide=.2, long=.5, box=[-21, .1, -25, 22, 13.2, 26], level=False, hidden=False)
b.save()
