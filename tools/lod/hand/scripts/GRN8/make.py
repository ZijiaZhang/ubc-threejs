import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# A band of stones at the foot: plain faces with the stones of the page's scan.
b.drop(b.ink('granite'), 'stones')
b.band(np.char.startswith(b.near.m, 'granite'), 'masonry 827d79')
# The chimney has bricks.
b.paint(b.inside(b.far, [-9.6, 1, .3, -7.4, 5.45, 2.1]) & b.ink('plaster 7') | b.ink('brick') | b.ink('plaster 8a4') | b.ink('plaster 83'), 'brick')
b.bars(90, kind=['plaster', 'timber', 'metal'], wide=.3, long=.3, box=[-11, -2.4, -7, 11, 3.6, 7])
# the sign beside the door, a torn face in the start
sign = b.near.corners[b.near.m == 'plaster 933b27'].reshape(-1, 3)
b.drop(b.inside(b.far, np.r_[sign.min(0)-.06, sign.max(0)+.06]) & (b.far.hex[:, 0] > 0x80) & (b.far.hex[:, 2] < 0x60), 'torn sign')
b.bars(1, colour='933b27', wide=.6, long=.3, box=np.r_[sign.min(0)-.1, sign.max(0)+.1])
b.save()
