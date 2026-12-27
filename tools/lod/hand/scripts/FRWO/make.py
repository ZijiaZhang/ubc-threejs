import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# The screen before the upper glass: a block at every crossing, one flat face each, and the level rods.
s = b.far
size = np.ptp(s.corners, 1).max(1)
b.drop((b.ink('timber') | b.ink('plaster')) & np.isin(s.m, ['timber 4a4746', 'plaster 4a4746']) & (size < 1), 'torn blocks')
b.paint(b.inside(s, [11.9, 1.9, -19.9, 13, 4.9, -19.2]) & (s.area > .8) & (s.kind == 0), 'glass 2c4556')
s = b.far
lo, hi, look = b.boxes(np.isin([m.split()[1] for m in b.near.m], ['565457', '4a4746']))
d = hi-lo
rod = np.flatnonzero(d[:, 1] > 3)
block = np.flatnonzero((d[:, 1] > .15) & (d[:, 1] < .26) & (d[:, 0] < .4) & (d[:, 2] < .4))
c = (lo+hi)/2
for i in block:
    r = rod[np.argmin(np.hypot(*(c[rod]-c[i])[:, [0, 2]].T))]
    n = np.array([.8829, 0, -.4695]) if d[r, 0] < d[r, 2] else np.array([-.4695, 0, -.8829])
    u = np.array([-n[2], 0, n[0]])
    m = c[i]+n*.09
    b.quad([m-u*.12-[0, .135, 0], m+u*.12-[0, .135, 0], m+u*.12+[0, .135, 0], m-u*.12+[0, .135, 0]], look[i], n)
print('  ', len(block), 'blocks', len(rod), 'rods')
b.bars(140, colour=['373a3e', '4a4746'], wide=.12, long=.5, box=[9, 4.5, -23, 29, 8.8, 2])
b.bars(60, colour=['808181', '97989a', '9a9790', '7e7b78', 'a8aaa9'], wide=.4, long=.5, box=[9, 1.8, -29, 34, 3.2, 6])
b.bars(40, colour=['9ca0a2', '929a9f', '75624d', '9c7a57'], wide=.2, long=.5, box=[9, 1.8, -29, 34, 5, 6])
b.save()
