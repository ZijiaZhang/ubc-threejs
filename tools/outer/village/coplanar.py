"""Faces that lie in one plane and overlap (they flicker): python coplanar.py [id ...]"""
import sys, glob, os, numpy as np
import build; from kit import oc
from shapely.geometry import Polygon; from shapely import STRtree, area, intersection, polygons
P = build.OUT + '/'; which = 0 if '--far' not in sys.argv else 1; tol = .008 if not which else .04
ids = [a for a in sys.argv[1:] if a[0] != '-'] or sorted(os.path.basename(f)[:-4] for f in glob.glob(P + '*.npz'))
for id in ids:
    o = oc.read_object(P + id + '.npz')[which]; p = o['xyz'][o['tri']].astype(float); f = o['finish'][o['tri'][:, 0]].astype(int); n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); L = np.linalg.norm(n, axis=1); k = L > 1e-3; p, f, n = p[k], f[k], n[k] / L[k, None]
    s = np.sign(n[np.arange(len(n)), np.abs(n).argmax(1)]); m = n * s[:, None]; d = (m * p.mean(1)).sum(1); key = np.round(m * 60).astype(int); out = []; ref = p.reshape(-1, 3).mean(0); d = d - (m * ref).sum(1)
    from collections import defaultdict
    g = defaultdict(list)
    for i, q in enumerate(map(tuple, key)): g[q].append(i)
    for q, I in g.items():
        I = np.array(I)
        if len(I) < 2: continue
        N = m[I[0]]; u = np.cross(N, [0, 1, 0]) if abs(N[1]) < .9 else np.array([1., 0, 0]); u /= np.linalg.norm(u); v = np.cross(N, u); T = p[I] - ref; xy = np.stack([T @ u, T @ v], -1); poly = polygons(np.concatenate([xy, xy[:, :1]], 1)); a, b = STRtree(poly).query(poly, 'intersects'); w = (a < b) & (np.abs(d[I[a]] - d[I[b]]) < tol) & ((f[I[a]] != f[I[b]]).any(1)); a, b = a[w], b[w]
        if not len(a): continue
        A = area(intersection(poly[a], poly[b])); c = A > .015
        for i, j, r in zip(I[a[c]], I[b[c]], A[c]): out.append((round(float(r), 3), tuple(np.round(p[i].mean(0), 1).tolist()), f[i].tolist(), f[j].tolist(), np.round(m[i], 2).tolist()))
    out.sort(reverse=True, key=lambda q: q[0]); print(id, len(out), 'pairs', round(sum(q[0] for q in out), 2), 'm2')
    if '-v' in sys.argv:
        B = build.maker(id); kinds = defaultdict(list)
        if id == 'bfTower': B = build.maker(id, x=1335.5, z=199.5, turn=45.5)
        for r, w, f0, f1, nn in out: X, Z = w[0] - B.x, w[2] - B.z; kinds[tuple(f0[:3])[0] // 12, tuple(f1[:3])[0] // 12, f0[3], f1[3]].append((r, (round(X * B.c + Z * B.s, 1), round(w[1] - B.base, 1), round(-X * B.s + Z * B.c, 1)), f0, f1))
        for k, v in sorted(kinds.items(), key=lambda q: -sum(e[0] for e in q[1]))[:7]: print('   ', len(v), round(sum(e[0] for e in v), 2), *v[0], *(e[1] for e in v[1:4]))
