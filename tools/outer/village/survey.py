"""My buildings against the survey: python survey.py <chm.npz> [id ...]
Per building: median and 90 % height of the survey and of the model over the 2 m cells that both cover, the median difference,
and how many surveyed cells (> 2 m high, inside the outline) the model leaves empty or fills beyond it."""
import sys, numpy as np
import build
from kit import oc
from shapely import contains_xy
from shapely.geometry import Polygon
c = np.load(sys.argv[1]); chm, dem = c['chm'], c['dem']; ids = sys.argv[2:] or list(build.MAKERS)
for id in ids:
    o = oc.read_object(f'{build.OUT}/{id}.npz')[0]; p = o['xyz'][o['tri']].astype(float); f = o['finish'][o['tri'][:, 0], 3]; p = p[f != 9]
    t = np.linspace(.02, .96, 9); U, V = np.meshgrid(t, t); k = U + V < .99; u, v = U[k], V[k]          # points on every triangle
    q = (p[:, None, 0] + (p[:, None, 1] - p[:, None, 0]) * u[None, :, None] + (p[:, None, 2] - p[:, None, 0]) * v[None, :, None]).reshape(-1, 3)
    i, j = ((q[:, 2] + 1536) / 2).astype(int), ((q[:, 0] + 1280) / 2).astype(int); H = np.full(chm.shape, -99.); np.maximum.at(H, (i, j), q[:, 1])
    a, b = slice(i.min() - 3, i.max() + 4), slice(j.min() - 3, j.max() + 4); mine = H[a, b]; real = (chm + dem)[a, b]; tall = chm[a, b]
    zz, xx = np.mgrid[a, b]; X, Z = xx * 2 - 1279., zz * 2 - 1535.; B = build.maker(id); inside = contains_xy(Polygon(build.V[id]['outline']).buffer(-.8), X, Z)
    m = mine - dem[a, b] > 2; r = inside & (tall > 2); both = m & r; d = (mine - real)[both]
    print(f"{id:12s} survey {np.median(tall[r]) if r.any() else 0:5.1f} {np.percentile(tall[r], 90) if r.any() else 0:5.1f}  model {np.median((mine - dem[a, b])[both]) if both.any() else 0:5.1f} {np.percentile((mine - dem[a, b])[both], 90) if both.any() else 0:5.1f}  difference {np.median(d) if both.any() else 0:+5.2f} (half between {np.percentile(d, 25) if both.any() else 0:+.1f} and {np.percentile(d, 75) if both.any() else 0:+.1f})  cells {int(r.sum())}, empty {int((r & ~m).sum())}, outside the outline {int((m & ~contains_xy(Polygon(build.V[id]['outline']).buffer(1.5), X, Z)).sum())}")
