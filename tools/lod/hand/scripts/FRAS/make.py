import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
s = b.far
wall = (abs(s.face[:, 1]) < .3) & (s.hex[:, 0].astype(int)-s.hex[:, 2] > 20) & (s.hex[:, 0] > 80) & (s.hex[:, 0] < 150)
print('  ', dict(zip(*np.unique(s.m[wall], return_counts=True))))
# The walls have bricks near by: the scan of the page has them too.
b.paint(wall & (s.kind != 1), 'brick')
b.tint(wall & (s.kind != 1), (.985, .97, .955))
b.bars(330, kind=['plaster', 'metal'], colour=['aeaca7', 'aca89f', '9ca09f', '999a98', '9b9b8e'], wide=.3, narrow=.03, long=.3)
b.save()
