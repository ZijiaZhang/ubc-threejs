"""FSC, Forest Sciences: the stone piers of the west front, the green window frames there, the purple name on the
canopy."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
u, o = (-.4704, 0, -.8825), (-59.12, 0, 53.86)
for k in range(9):
    s = 3.96+4.3465*k
    at = lambda x, y: [o[0]+x*u[0], y, o[2]+x*u[2]]
    ink = b.ink([at(s, -.2), at(s+.87, -.2), at(s+.87, 14.6), at(s, 14.6)], [-.8825, 0, .4704], deep=.7)
    print('   pier', ink)
    b.box((s, -.25, -.41), (s+.87, 14.61, 0), 'masonry '+ink, u, 'xXz', o)
b.letters('512d74')
b.bars(380, facing=[-.8825, 0, .4704], worth=.004)
b.bars(100, worth=.01)
b.save()
