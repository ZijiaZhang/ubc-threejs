"""Where the ground meets a floor under a roof that stays where it is (arcades, porches, passages, loading docks): how
far the ground may go up or down there without a new ledge.  In the trial the soil was lowered beside such a floor.
floors-edge.json: one row per piece of edge, ready as an entry of 'hold' (polygon, reach, value)."""
from collections import Counter
from base import *

PITCH, TREAD, SINK = .2, .2, .02       # cells of covered.bin; a step that is easy to walk; paving may rise over a floor by that


def close_to(tri, x, z, r=2):
    """Numbers of the triangles whose box comes within r metres of one of the places"""
    from scipy import ndimage as nd
    x0, z0 = np.floor(x.min())-r-1, np.floor(z.min())-r-1
    m = np.zeros((int(z.max()-z0)+r+3, int(x.max()-x0)+r+3), bool)
    m[(z-z0).astype(int), (x-x0).astype(int)] = True
    m = np.pad(nd.binary_dilation(m, np.ones((2*r+1, 2*r+1), bool)).astype('i4'), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    a, b = tri[:, :, [0, 2]].min(1), tri[:, :, [0, 2]].max(1)
    i0, i1 = (np.clip(np.floor(v[:, 0]-x0).astype(int)+k, 0, m.shape[1]-1) for v, k in ((a, 0), (b, 1)))
    j0, j1 = (np.clip(np.floor(v[:, 1]-z0).astype(int)+k, 0, m.shape[0]-1) for v, k in ((a, 0), (b, 1)))
    return np.flatnonzero(m[j1, i1]-m[j0, i1]-m[j1, i0]+m[j0, i0] > 0)


def main():
    import shapely
    c = np.fromfile(WORK/'covered.f32', '<f4').reshape(-1, 3).astype('f8')
    ci, cj, cy = c[:, 0].astype(int), c[:, 1].astype(int), c[:, 2]
    x, z = (ci+.5)*PITCH, (cj+.5)*PITCH
    O = (400, 0, 900)
    live = np.fromfile(WORK/'live.f32', '<f4').reshape(-1, 3, 3)
    live = Below(live[close_to(live, x, z)], O)
    t = live.y(x, z)[0]
    floors = np.fromfile(WORK/'floors.f32', '<f4').reshape(-1, 3, 3)
    src = np.fromfile(WORK/'floors.u4', '<u4')
    near = close_to(floors, x, z)
    floors, src = floors[near], src[near]
    shell = np.array([n.startswith('buildings') for n in json.loads((WORK/'floors.json').read_text())])[src]
    F = Below(floors, O)
    f, k = F.y(x, z, cy+.16)               # covered.bin counts in steps of 0.1 m
    fixed = np.isfinite(f) & (np.abs(f-cy) < .2) & ~(np.isfinite(t) & (f-t < .06))
    own = np.where(fixed, shell[np.maximum(k, 0)], False)
    print(len(c), 'cells under a roof,', int(fixed.sum()), 'of them on a floor that is not ground,', int((fixed & own).sum()), 'of these part of a shell')
    # Ground cells next to a fixed floor
    key = lambda i, j: (i+20000).astype('i8')*100000+j+20000
    order = np.argsort(key(ci[fixed], cj[fixed]), kind='stable')
    K, H = key(ci[fixed], cj[fixed])[order], f[fixed][order]
    ground = set(key(ci[~fixed & np.isfinite(t)], cj[~fixed & np.isfinite(t)]).tolist())
    rows = {}
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
        i, j = ci[fixed]+di, cj[fixed]+dj
        q = key(i, j)
        s = np.searchsorted(K, q)
        free = (s >= len(K)) | (K[np.minimum(s, len(K)-1)] != q)
        for a, b, y, d in zip(i[free].tolist(), j[free].tolist(), f[fixed][free].tolist(), [max(abs(di), abs(dj))]*int(free.sum())):
            if (a, b) not in rows or d < rows[a, b][1] or (d == rows[a, b][1] and y < rows[a, b][0]):
                rows[a, b] = (y, d)
    gi, gj = np.array(list(rows)).T
    fy = np.array([v[0] for v in rows.values()])
    gx, gz = (gi+.5)*PITCH, (gj+.5)*PITCH
    gy = live.y(gx, gz)[0]
    # Top of thin paving on it; anything higher is a kerb, a wall or the floor itself
    p = F.y(gx, gz, gy+.06)[0]
    top = np.where(np.isfinite(p) & (p > gy) & (p-gy < .06), p, gy)
    higher = F.y(gx, gz, fy+.3)[0]
    ok = np.isfinite(top) & (np.abs(fy-top) < 1.2) & ~(higher > top+.06)
    gi, gj, gx, gz, fy, top = (v[ok] for v in (gi, gj, gx, gz, fy, top))
    M = Map()
    want, move, code = (M.at(n, gx, gz) for n in ('change_wanted', 'change', 'reason'))
    want, move = np.nan_to_num(want), np.nan_to_num(move)
    step = fy-top
    # Limits: a floor that is level or one step up today stays so; a higher one may not grow by more than 2 cm
    down = np.where(step > TREAD, SINK, np.maximum(TREAD-step, 0))
    down = np.where(np.abs(step) <= .05, .04, down)                    # flush today: stays flush
    up = np.where(step >= 0, step+SINK, SINK)
    down = np.where(step < -.05, .3, down)
    bad = np.where(move > up, move-up, np.where(-move > down, -move-down, 0))
    print(len(gx), 'edge cells =', round(len(gx)*PITCH), 'm;  level', int((np.abs(step) <= .05).sum()), ' one step', int(((step > .05) & (step <= .36)).sum()), ' higher', int((step > .36).sum()), ' ground over the floor', int((step < -.05).sum()))
    print('change of the map outside the limits on', int((bad > 0).sum()), 'cells, more than 5 cm on', int((bad > .05).sum()), ', more than 20 cm on', int((bad > .2).sum()))
    # Pieces of edge: joined cells of one level, cut every 8 m
    names, uid = buildings(), []
    P, U = [], []
    for u, q in names.items():
        for r in q['polygons']:
            if len(r) > 3:
                P.append(shapely.Polygon(r).buffer(0))
                U.append(u)
    tree = shapely.STRtree(P)
    lab = {}
    for n, (a, b) in enumerate(zip(gi.tolist(), gj.tolist())):
        lab[a, b] = n
    group = np.full(len(gi), -1)
    g = 0
    for n in range(len(gi)):
        if group[n] >= 0:
            continue
        group[n], todo = g, [n]
        x0, z0 = gx[n], gz[n]
        while todo:
            m = todo.pop()
            for a in range(-2, 3):
                for b in range(-2, 3):
                    o = lab.get((gi[m]+a, gj[m]+b))
                    if o is not None and group[o] < 0 and abs(step[o]-step[m]) < .12 and np.hypot(gx[o]-x0, gz[o]-z0) < 8:
                        group[o] = g
                        todo.append(o)
        g += 1
    order = np.argsort(group, kind='stable')
    out = []
    for m in np.split(order, np.flatnonzero(np.diff(group[order]))+1):
        if len(m) < 4:
            continue
        shape = shapely.union_all(shapely.box(gx[m]-.5, gz[m]-.5, gx[m]+.5, gz[m]+.5)).simplify(.15)
        if shape.geom_type != 'Polygon':
            shape = max(shape.geoms, key=lambda s: s.area)
        cx, cz = float(gx[m].mean()), float(gz[m].mean())
        u = U[int(tree.nearest(shapely.Point(cx, cz)))]
        lo, hi = -float(np.percentile(down[m], 20)), float(np.percentile(up[m], 20))
        w = float(np.median(move[m]))
        v = float(np.clip(w, lo, hi))
        out.append(dict(name=f'floor edge {len(out)+1}', area=area_of(cx, cz), building=names[u]['code'], uid=u, x=round(cx, 2), z=round(cz, 2), length=round(len(m)*PITCH/1.6, 1),
                        floor=round(float(np.median(fy[m])), 3), step=round(float(np.median(step[m])), 3), wanted=round(float(np.median(want[m])), 3), change=round(w, 3),
                        low=round(lo, 3), high=round(hi, 3), value=round(v, 3), breach=round(float(np.percentile(bad[m], 90)), 3),
                        action='stay' if bad[m].max() > .02 and abs(v) < .02 else 'value' if bad[m].max() > .02 else 'free',
                        polygon=[[round(float(a), 2), round(float(b), 2)] for a, b in shape.exterior.coords[:-1]],
                        reach=round(float(np.clip(1+abs(w-v)/.06, 2.2, 8)), 1), why='ground beside a floor under a roof that stays'))
    out.sort(key=lambda q: -q['breach'])
    (OUT/'floors-edge.json').write_text(json.dumps(out, ensure_ascii=False, allow_nan=False).replace('}, {', '},\n {'), encoding='utf8')
    print(len(out), 'pieces;', Counter(q['action'] for q in out), '; largest breaches:')
    for q in out[:25]:
        print('  ', q['area'], q['building'], q['x'], q['z'], 'length', q['length'], 'step', q['step'], 'wanted', q['wanted'], 'change', q['change'], 'limits', q['low'], q['high'], 'breach', q['breach'])


if __name__ == '__main__':
    main()
