"""THSP: the orange panel that had become white, ribs of the siding, railing of the stairs, muntins."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
s = b.near
b.take(b.like(s, '9f7247', 3) & b.inside(s, [7, 2, 10.5, 8.2, 3.3, 11.5]) & (s.area > .1), up=.02)
b.bars(150, box=[-10, -1, -14, 13, 4.25, 14], worth=.002)
# the seams of the roof, all of them, or it looks striped in one half only
b.bars(110, box=[-10, 4.25, -14, 13, 8.2, 14], colour='a6a8a9', worth=.0004)
# the posts of the railings, whose rails would float
b.tubes('636a6d', box=[-3, .2, -13, 7.2, 2.2, -.5], normal=[1.35, 0, .41], long=.8, slim=.1)
b.save()
