import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
wall = abs(b.far.face[:, 1]) < .3
print('  brick', b.mean([-14, .1, -30, 14, 3.3, 46], (.95, 0, -.32), looks=['masonry']), b.mean([-14, .1, -30, 14, 3.3, 46], (.32, 0, .95), looks=['masonry']))
# The brick of the ground floor has one colour, not bands.
b.paint(b.ink('masonry') & wall, 'masonry 8a4d3e')
b.rails(np.char.startswith(b.near.m, 'plaster 9e9d9c'))
b.bars(300, colour=['9e9d9c'], wide=.12, narrow=.025, long=.4, level=True)
b.bars(110, colour=['9e9d9c'], wide=.12, narrow=.025, long=.4, level=False)
b.bars(120, colour=['9e9d9c'], wide=.4, narrow=.12, long=.4)
b.save()
