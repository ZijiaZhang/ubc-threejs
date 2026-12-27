"""ORCH: near by a wall of the north tower stands in the plane of the window panes and covers half of them. Here it
covered four rows more, and the panes there were gone: now it stands behind the panes where they are to be seen and
before them where not. The name of Vantage College."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
import numpy as np
from far5 import Building

b = Building()
s, n = b.far, np.array([-.8829, 0, .4695])
at = (s.corners-[-5.98, 0, -11.90])@n
along = (s.corners-[-5.98, 0, -11.90])@[.4695, 0, .8829]
b.drop((abs(at).max(1) < .03) & (s.kind == 0) & b.like(s, '484b4f', 4) & (along.min(1) > -.1) & (along.max(1) < 47.7) & (s.corners[:, :, 1].min(1) > 5.9), 'pieces of the wall')
b.box((0, 6.01, -.05), (34.3, 54.73, -.04), 'plaster 484b4f', (.4695, 0, .8829), 'Z', (-5.98, 0, -11.90))
b.box((34.3, 6.01, .02), (47.55, 54.73, .03), 'plaster 484b4f', (.4695, 0, .8829), 'Z', (-5.98, 0, -11.90))
f = b.near
l = (f.corners-[-5.98, 0, -11.90])@[.4695, 0, .8829]
d = (f.corners-[-5.98, 0, -11.90])@n
b.panes((f.kind == 1) & (abs(d).max(1) < .05) & (l.min(1) > 0) & (l.max(1) < 34.3), up=.0)
b.letters('adaeab', [-15.5, 7.3, 63, -8, 8.3, 69])
b.bars(40, colour='adaeab', facing=[-.8829, 0, .4695], worth=.004)
b.save()
