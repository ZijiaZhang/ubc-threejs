"""Measures the finished homes against the survey: check.py <work> <parts>.
Plan within .5 m, eave and ridge within .3 m, windows above the ground, at
most 3,500 triangles each, and how many stand on one tile of 64 m."""
import json, math, os, sys
from collections import Counter
import numpy as np, shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'load')]
import outer_codec as oc
from homes import grid

work, parts = sys.argv[1:3]; lots = {b['id']: b for b in json.load(open(work + '/lots.json'))}; ground = json.load(open(work + '/ground.json')); info = json.load(open(parts + '/homes/homes.json')); bad = Counter(); tiles = Counter(); worst = []
for i in info:
    b = lots[i['id']]; near, far = oc.read_object(f"{parts}/homes/{i['id']:03d}.npz"); y = grid(ground[str(i['id'])]); plan = unary_union([Polygon(p['corners']) for p in b['parts']]); p = max(b['parts'], key=lambda q: q['length'] * q['width'])
    v, f, t = near['xyz'], near['finish'], near['tri']; tri = v[t]; g = np.array([y(x, z) for x, _, z in v]); up = near['n'][:, 1]
    roof = np.isin(f[:, 3], (3, 13, 14)) & (up > .3); xz = shapely.points(v[roof][:, [0, 2]]); hull = shapely.MultiPoint(v[roof][:, [0, 2]]).convex_hull
    out = float(max(0, (shapely.distance(shapely.points(v[(v[:, 1] > g + 2.2)][:, [0, 2]]), plan)).max())); inner = float(shapely.hausdorff_distance(unary_union([Polygon(q['corners']) for q in b['parts']]).convex_hull, shapely.MultiPoint(v[:, [0, 2]]).convex_hull))
    near_main = shapely.distance(shapely.points(v[:, [0, 2]]), Polygon(p['corners'])) < .05; ridge = float(v[roof][:, 1].max()) if roof.any() else float('nan'); top = max(q['ridge'] for q in b['parts']); eave = i['eave'] + i['lift']
    d = dict(plan=max(0, out - .5), ridge=max(0, abs(ridge - top) - .3), eave=max(0, i['lift'] - .3), triangles=max(0, len(t) - 3500)); pane = (f[:, 3] % 16 == 1) & (near['n'][:, 1] < .3); k0 = np.where(pane)[0]; k0 = k0[np.argmin(v[k0, 1] - g[k0])] if len(k0) else None; low = float(v[k0, 1] - g[k0]) if k0 is not None else 9; at = v[k0].round(1).tolist() if k0 is not None else None
    if low < .3: d['window'] = .3 - low
    for k, q in d.items():
        if q > .03: bad[k] += 1; worst.append((k, round(q, 2), i['id'], i['type'], p['form'], 'survey', p['eave'], p['ridge'], 'built', round(ridge, 2), 'lift', i['lift']))
    c = tri.mean(1); [tiles.update({(int(a // 64), int(e // 64)): 1}) for a, e in c[:, [0, 2]]]
print(len(info), 'homes;', dict(bad)); [print(' ', *w) for w in sorted(worst, key=lambda w: (w[0], -w[1]))[:int(os.environ.get('N', 60))]]
q = sorted(tiles.values()); print('triangles on a tile of 64 m: median', q[len(q) // 2], 'largest', q[-3:], [k for k, _ in tiles.most_common(3)])
