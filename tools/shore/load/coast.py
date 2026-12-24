"""public/shore/coast.json: outlines of sea, sand and wood for the map, at most 40 kB.

    python coast.py <height.npy> <inside.npy> <chm.npz> [out.json]

height and inside are the 1 m nodes of package a (row z+1536, column x+1280), chm.npz holds
the canopy heights of the 2016 survey at 2 m. Every outline is [x0, z0, dx, dz, dx, dz, ...]
in whole metres; the map fills them with the even-odd rule, so holes need no mark.
"""
import json, os, sys
import numpy as np
from scipy import ndimage as nd
from shapely.geometry import Polygon

X, Z, STEP, RIM = (-1280, 2304), (-1536, 2300), 4, 12

def rings(field, tolerance, smallest):
    """Closed outlines of field > 0 by marching squares, linear between the nodes."""
    # Carried on past the survey, for the rim of the map window
    f = np.pad(np.pad(field.astype(float), RIM, mode='edge'), 1, constant_values=-1.)
    inside = f > 0
    nxt = {}
    rows, cols = np.nonzero((lambda n: (n > 0) & (n < 4))(sum(q.astype(int) for q in (inside[:-1, :-1], inside[1:, 1:], inside[:-1, 1:], inside[1:, :-1]))))
    # Edge ids: (0, r, c) along the row, (1, r, c) down the column. Left hand keeps the inside.
    for r, c in zip(rows.tolist(), cols.tolist()):
        a, b, d, e = inside[r, c], inside[r, c + 1], inside[r + 1, c + 1], inside[r + 1, c]
        top, right, bottom, left = (0, r, c), (1, r, c + 1), (0, r + 1, c), (1, r, c)
        ring = [(a, left, top), (b, top, right), (d, right, bottom), (e, bottom, left)]
        mask = [q[0] for q in ring]
        for k in range(4):
            # a run of inside corners starts at k: enter before it, leave after it
            if mask[k] and not mask[k - 1]:
                m = k
                while mask[(m + 1) % 4]:
                    m += 1
                nxt[ring[k][1]] = ring[m % 4][2]
    def point(edge):
        kind, r, c = edge
        r2, c2 = (r, c + 1) if kind == 0 else (r + 1, c)
        a, b = f[r, c], f[r2, c2]
        t = a / (a - b)
        return (X[0] + STEP * (c - 1 - RIM + (t if kind == 0 else 0)), Z[0] + STEP * (r - 1 - RIM + (t if kind else 0)))
    out = []
    while nxt:
        start, edge = nxt.popitem()
        line = [point(start)]
        while edge != start:
            line.append(point(edge))
            edge = nxt.pop(edge)
        if len(line) < 4:
            continue
        shape = Polygon(line)
        if shape.area < smallest:
            continue
        p = np.round(np.array(shape.exterior.simplify(tolerance).coords)[:-1]).astype(int)
        # What ends at the rim goes on far beyond the window of a wide screen.
        for k, (low, high) in enumerate((X, Z)):
            p[p[:, k] < low - STEP * (RIM - 2), k] -= 1500
            p[p[:, k] > high + STEP * (RIM - 2), k] += 1500
        if len(p) > 2:
            out.append(p)
    out.sort(key=lambda p: -len(p))
    return out

def pack(p):
    d = np.diff(p, axis=0)
    return [int(v) for v in np.concatenate([p[:1], d]).reshape(-1)]

height, inside, chm = np.load(sys.argv[1], mmap_mode='r'), np.load(sys.argv[2], mmap_mode='r'), np.load(sys.argv[3])['chm']
rows = slice(Z[0] + 1536, Z[1] + 1536 + 1, STEP)
h, strip = np.array(height[rows, ::STEP], float), np.array(inside[rows, ::STEP])
# 2 m canopy to the same nodes, as the share of ground under crowns over 5 m within 20 m
cover = nd.uniform_filter((chm > 5).astype(float), 11)[(Z[0] + 1536) // 2:, :][::2, ::2]
cover = np.pad(cover, ((0, max(0, h.shape[0] - cover.shape[0])), (0, max(0, h.shape[1] - cover.shape[1]))), mode='edge')[:h.shape[0], :h.shape[1]]
sea = np.clip(-nd.gaussian_filter(np.clip(h, -3, 3), .6), -2, 2)
# Keep to the open water, not the ponds
label, count = nd.label(sea > 0)
size = nd.sum(sea > 0, label, range(1, count + 1))
sea = np.where((sea > 0) & ~np.isin(label, 1 + np.flatnonzero(size * STEP * STEP > 20000)), -.1, sea)
# and forget specks of land at the end of the survey
label, count = nd.label(sea <= 0)
size = nd.sum(sea <= 0, label, range(1, count + 1))
sea = np.where((sea <= 0) & np.isin(label, 1 + np.flatnonzero(size * STEP * STEP < 20000)), .5, sea)
near = nd.distance_transform_edt(sea <= 0) * STEP
low = nd.gaussian_filter(np.clip(h, -3, 8), 1)
sand = np.minimum(3.7 - low, np.where(strip & (near < 160), 1., -1.)) - np.clip(cover - .35, 0, 1) * 6
sand = np.where(sea > 0, .4, sand)          # runs under the sea, so no gap shows between them
sand = np.minimum(sand, np.where(near < 160, 1, -1))
wood = nd.gaussian_filter(cover, 2.5) - .5
wood = np.where(sea > 0, -.3, wood)
data = {'sea': [pack(p) for p in rings(sea, 2.2, 4000)], 'sand': [pack(p) for p in rings(sand, 3, 1500)], 'wood': [pack(p) for p in rings(wood, 5, 20000)]}
out = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../public/shore/coast.json')
text = json.dumps(data, separators=(',', ':'))
if len(text) > 40000:
    raise SystemExit('too large: %d bytes' % len(text))
with open(out, 'w', newline='\n') as f:
    f.write(text)
print(os.path.basename(out), len(text), 'bytes', {k: (len(v), sum(len(p) // 2 for p in v)) for k, v in data.items()})
