import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from kit1 import Building

b = Building('GRN1', sys.argv[sys.argv.index('--')+1])
# The dormers with their pointed windows stay as the tool makes them.
m, dormers = (b.lo+b.hi)/2, np.zeros(len(b.lo), bool)
for i in b.pick('plaster 181d1f', (2.3, 1.4, 0), (2.5, 1.5, .2))+b.pick('plaster 181d1f', (1.9, 1, 0), (2, 1.05, .2)):
    dormers |= (np.hypot(*(m-m[i])[:, [0, 2]].T) < 1.7) & (m[:, 1] > b.lo[i][1]-.3) & (m[:, 1] < b.hi[i][1]+1.6)
b.used |= dormers
# White door frames and the barge boards.
b.blocks(b.pick('metal 919697', (.15, 2, .05), (.3, 2.4, .3))+b.pick('metal 919697', (1.1, .1, .05), (1.3, .2, .3)), note='door frames')
b.used &= ~dormers
b.blocks(b.pick('timber 7a5638', (1.2, .4, 0), (3.5, 2.5, .3)), note='barge boards')
b.used |= dormers
b.windows(thin=.03)
# Balusters and posts of the timber balconies.
b.rails('timber 7a5638', 'timber 7f593b', 'timber 704e33', least=.7)
b.used &= ~dormers
b.shingles('4a3d35', '43413f', '4a4846', '5b5856', '555250', '504e4c')
b.twigs(chosen=b.pick('metal 7a7c7e', (1.2, .3, 0), (9, 3, .12)), wide=1.2)
b.done()
