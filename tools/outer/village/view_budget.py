"""Most near triangles in one view of the packed tiles: python view_budget.py <outer folder> [near distance] [hfov degrees]. Tiles by the distance to their box, like the page."""
import json, sys, math, numpy as np
o = sys.argv[1]; D = float(sys.argv[2]) if len(sys.argv) > 2 else 140.; F = math.radians(float(sys.argv[3]) if len(sys.argv) > 3 else 90)
J = json.load(open(o + '/index.json')); print({k: (type(v).__name__, len(v) if hasattr(v, '__len__') else v) for k, v in J.items()}); t = J.get('near') or J.get('tiles')
print(str(t)[:400])
n = np.array(J['near'], float).reshape(-1, 9)      # i j triangles y0 y1 x0 z0 x1 z1
print(len(n), 'tiles', int(n[:, 2].sum()), 'triangles; heaviest', [tuple(int(v) for v in q[:3]) for q in n[np.argsort(-n[:, 2])[:6]]])
best = []
for x in np.arange(n[:, 5].min() - 60, n[:, 7].max() + 60, 16):
    for z in np.arange(n[:, 6].min() - 60, n[:, 8].max() + 60, 16):
        dx = np.maximum(np.maximum(n[:, 5] - x, x - n[:, 7]), 0); dz = np.maximum(np.maximum(n[:, 6] - z, z - n[:, 8]), 0); q = n[np.hypot(dx, dz) < D]
        if q[:, 2].sum() < (best[0][0] if best else 0): continue
        c = np.stack([np.stack([q[:, a], q[:, b]], 1) for a in (5, 7) for b in (6, 8)], 1) - (x, z)
        for y in np.arange(0, 2 * math.pi, math.pi / 12):
            d = np.array([-math.sin(y), -math.cos(y)]); ang = np.arctan2(c @ np.array([d[1], -d[0]]) * -1, c @ d); vis = (np.abs(ang) < F / 2).any(1) | ((ang.min(1) < -F / 2) & (ang.max(1) > F / 2) & (ang.max(1) - ang.min(1) < math.pi)) | ((dx[np.hypot(dx, dz) < D] == 0) & (dz[np.hypot(dx, dz) < D] == 0)); s = q[vis, 2].sum()
            best = sorted(best + [(s, int(x), int(z), round(y, 2), int(q[:, 2].sum()))], reverse=True)[:40]
seen = []
for b in best:
    if all(abs(b[1] - s[1]) + abs(b[2] - s[2]) > 60 for s in seen): seen.append(b)
print('most in view (triangles, x, z, yaw, all around):', [tuple(float(v) for v in s) for s in seen[:4]])
