import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# Behind the panes lies the frame, not a dark hole. It moves back a little, or panes and frame would flicker.
hole = b.ink('plaster 181d1f') & ~b.gone
s = b.far
own = np.setdiff1d(np.unique(s.t[hole]), np.unique(s.t[~hole & ~b.gone]))
s.p[own] -= .012*s.n[own]/np.linalg.norm(s.n[own], axis=1)[:, None]
b.paint(hole, 'metal 566c78')
b.save()
