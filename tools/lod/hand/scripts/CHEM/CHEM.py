# CHEM: the grilles at the foot of the long front are dark with bright slats again
# instead of pale plates, and the panels of the walls have one colour.
# Starts from the automatic far mesh with the settings of the table.
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import strips
from mathutils import Vector
near_file, far_file, out = strips.arguments()
near, far = strips.load(near_file), strips.load(far_file)
print('near', len(near.area), 'far', len(far.area))
strips.repaint(near, far, only=far.area > .5)

# A plate is what has the dark skin of a grille behind it at the same place in the near version.
DARK, SLAT, N = np.array([50, 57, 57]), np.array([153, 157, 162]), int(os.environ.get('SLATS', 8))
skin = near.tree(abs(near.ink - DARK).sum(1) < 9)
slat = near.tree(abs(near.ink - SLAT).sum(1) < 9)
flat = np.nonzero((far.kind != 1) & (abs(far.face[:, 1]) < .1) & (far.area > .3))[0]
plates, dark = {}, np.zeros(len(far.area), bool)
for t in flat:
    n, p = far.face[t], far.p[t]
    hit = [skin.ray_cast(Vector(w @ p + n * .02), Vector(-n), .04)[0] is not None for w in np.array([[.6, .2, .2], [.2, .6, .2], [.2, .2, .6]])]
    if not all(hit):
        continue
    # Slats before it all the way up.
    if slat.ray_cast(Vector(p.mean(0) + n * .3), Vector((-n + np.array([0, -.5, 0])) / 1.118), .6)[0] is None:
        continue
    plates.setdefault((*np.round(p.min(0), 1), *np.round(p.max(0), 1)), []).append(t)
new = []
for list_ in plates.values():
    p, n = far.p[list_].reshape(-1, 3), far.face[list_[0]] * [1, 0, 1]
    n /= np.linalg.norm(n)
    right = np.array([n[2], 0, -n[0]])
    u, y, d = p @ right, p[:, 1], (p @ n).max()
    # How much of it the slats cover, seen from straight ahead.
    ys, us = np.arange(y.min() + .005, y.max(), .01), np.linspace(u.min(), u.max(), 7)[1:-1]
    on = np.array([[slat.ray_cast(Vector(right * a + n * (d + .3) + np.array([0, b, 0])), Vector(-n), .29)[0] is not None for a in us] for b in ys]).mean()
    if on < .1 or on > .9:
        continue
    dark[list_] = True
    count = max(2, round(N * (y.max() - y.min()) / 1.44))
    step = (y.max() - y.min()) / count
    for k in range(count):
        a = y.min() + step * (k + .5 - on / 2)
        new.append(([right * x + n * (d + .08) + np.array([0, h, 0]) for x, h in ((u.min(), a), (u.max(), a), (u.max(), a + step * on), (u.min(), a + step * on))], n, 'metal %02x%02x%02x' % tuple(SLAT)))
far.paint(dark, DARK)
far.add(new)
print('repaint of', len(plates), 'plates', dark.sum(), 'triangles, strips', len(new))
strips.save(far, out, 'CHEM')
