"""ICCS: the coloured star before the stair tower, the bands between its panes that had become black, transoms."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
s, out = b.near, [-.8836, 0, .4682]
b.take(b.like(s, '678488', 3) & (s.kind == 2) & b.inside(s, [-36, 0, 5, -31, 16, 12.5], 0) & (s.face@out > .5) & (s.area > .1))
for ink in '216281', '127d83', '923d56', '4c4665':
    b.tubes(ink, [-36.2, 6.9, 7.4, -33.8, 9.5, 10], normal=out)
b.bars(290, worth=.003)
b.save()
