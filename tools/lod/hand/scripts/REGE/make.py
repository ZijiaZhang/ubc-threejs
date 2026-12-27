"""REGE, glass tower: the frames of the curtain wall are small boxes in the finish of glass, sixteen thousand
triangles. Here they are lines over the whole front, and so are the mullions; what stands dark behind the panes gets
the colour of the mullions, so that no black slits stay."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.drop(b.slim(.2, '4e616e', 'glass'), 'frames')
b.drop(b.slim(.16, None, 'metal'), 'mullions')
s = b.far
b.paint((s.hex.sum(1) < 140) & (s.kind == 0), 'metal 505c62')
b.bars(850, worth=.004, pick=lambda r, c: r['ink'].sum() > 200)
# the outlines of the balcony rails
b.bars(300, worth=.002, colour='9ca09f', kind=['metal'], wide=.08)
b.save()
