"""HORT, greenhouses: the name on the wall, the railing of the ramp, of which the tool kept crumbs, and the glazing
bars."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
import numpy as np
from far5 import Building

b = Building()
s = b.far
b.drop(b.inside(s, [15.5, -.5, -12, 31, 4, 15], 1) & b.like(s, ['adaca8', '9ca0a2'], 6) & (np.ptp(s.corners, 1).max(1) < .4) & (np.ptp(s.corners, 1)[:, 1] < .28), 'crumbs of the railing')
b.letters('1b1f22', normal=[-.4723, 0, -.8814])
# the railing: two rows of posts, three rails from post to post
along, across, rows, rails = np.array([.4723, 0, .8814]), np.array([.8814, 0, -.4723]), {}, {}
for list_ in b.pieces('adaca8', [15.5, -1, -12, 31, 4, 15]):
    c = b.near.corners[list_].reshape(-1, 3)
    if len(list_) == 32:
        rows.setdefault(round(float(c.mean(0)@across)), []).append(((c@along).mean(), (c@across).mean(), c[:, 1].min(), c[:, 1].max()))
    if len(list_) == 448:
        rails.setdefault(round(float(c.mean(0)@across)), []).append(c)
for k, posts in rows.items():
    posts.sort()
    d = posts[0][1]
    at = lambda x, y: x*along+d*across+[0, y, 0]
    for x, _, y0, y1 in posts:
        b.quad([at(x-.024, y0), at(x+.024, y0), at(x+.024, y1), at(x-.024, y1)], 'plaster adaca8', across)
    for c in rails[k]:
        x, i = [p[0] for p in posts], 0
        y = [c[abs(c@along-q) < .1][:, 1].mean() for q in x]
        while i < len(x)-1:
            j = i+1
            while j+1 < len(x) and max(abs(np.interp(x[i:j+2], [x[i], x[j+1]], [y[i], y[j+1]])-y[i:j+2])) < .02:
                j += 1
            b.quad([at(x[i], y[i]-.022), at(x[j], y[j]-.022), at(x[j], y[j]+.022), at(x[i], y[i]+.022)], 'plaster adaca8', across)
            i = j
print('  ', {k: len(v) for k, v in rows.items()}, 'posts', {k: len(v) for k, v in rails.items()}, 'rails')
b.bars(170, colour='9da1a0', worth=.002)
# the windows of the brick house and the doors
b.bars(45, box=[-31, 0, -29, 14, 3, 1.5], worth=.001)
b.save()
