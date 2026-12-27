"""LAX, Law annex: the brick sills, the base of rubble stone as one band, the glazing bars."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
import numpy as np
from far5 import Building

b = Building()
b.trim()
s = b.far
y = s.corners[:, :, 1]
n = np.cross(s.corners[:, 1]-s.corners[:, 0], s.corners[:, 2]-s.corners[:, 0])
level = abs(n[:, 1]) > .7*np.linalg.norm(n, axis=1)
b.drop(~level & (y.max(1) < 1) & (y.min(1) > -.9) & ((s.kind == 4) | b.like(s, ['847a72', '8a8376', '8a8782'], 30)), 'patches of the base')
b.drop(b.like(s, '6a4130', 60) & (s.kind != 1), 'strips of the sills')
b.band((.70, 13.96), (11.16, 8.42), (-.06, .24), (.52, .52), .05)
b.band((11.16, 8.42), (3.4, -6.22), (.24, -.09), (.52, .48), .05)
b.band((3.4, -6.22), (-.70, -13.96), (-.09, -.05), (.48, .48), .05)
b.band((-.70, -13.96), (-11.16, -8.42), (-.05, .13), (.48, .50), .05)
b.band((-5.95, 1.4), (.70, 13.96), (-.78, -.06), (.44, .48), .05)
b.bars(60, kind=['brick', 'plaster', 'masonry'], colour='6a4130', wide=.4, worth=.002)
b.bars(170, kind=['metal', 'plaster', 'timber'], worth=.002)
# the small panes of the upright windows
for count, side in ((100, (.40, .92)), (90, (.88, -.47)), (30, (-.42, -.91)), (40, (-.88, .47))):
    b.bars(count, box=[-13, 1, -15, 13, 5.6, 15], kind=['metal', 'plaster', 'timber'], wide=.09, worth=.001, facing=[side[0], 0, side[1]])
b.save()
