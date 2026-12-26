"""What lies in front of every door today and in 2025: WORK/doors1.json.
Profile along the way out (three lines, 0.45 m apart): the terrain, the highest thing on it, and the level a visitor
who comes out of the door stands on (0.36 m up, 0.54 m down, as in src/walk.js), with what it belongs to."""
from base import *
from concurrent.futures import ProcessPoolExecutor

AT = [.1, .2, .3, .5, .75, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8]
UP, DOWN = .36, .54


def lift(x, z):
    """What brings the survey to the level of the model: the field of the map part, or one value until it is there"""
    m = Map()
    if m.g is None:
        return np.full(np.shape(x), .11), '11 cm everywhere'
    v = m.at('lift', x, z)
    return np.where(np.isfinite(v), v, m.g['level_offset_2025']), 'map/lift.npy'


def cells(tri, size=4.):
    """Triangles by square of the plan, for quick picking"""
    lo, hi = tri.min(1), tri.max(1)
    a, b = np.floor(lo[:, [0, 2]]/size).astype(int), np.floor(hi[:, [0, 2]]/size).astype(int)
    k = (b-a+1).prod(1)
    i = np.repeat(np.arange(len(tri)), k)
    o = np.arange(len(i))-np.repeat(np.cumsum(k)-k, k)
    w = (b-a+1)[i, 0]
    key = (a[i, 0]+o % w+10000)*100000+(a[i, 1]+o//w+10000)
    s = np.argsort(key, kind='stable')
    return key[s], i[s], size


def pick(index, x, z, r):
    key, i, size = index
    out = []
    for u in range(int(np.floor((x-r)/size)), int(np.floor((x+r)/size))+1):
        a = (u+10000)*100000+int(np.floor((z-r)/size))+10000
        b = (u+10000)*100000+int(np.floor((z+r)/size))+10000
        out.append(i[np.searchsorted(key, a):np.searchsorted(key, b, 'right')])
    return np.unique(np.concatenate(out))


def start():
    global live, floors, src, li, fi, names
    live = np.memmap(WORK/'live.f32', '<f4', 'r').reshape(-1, 3, 3)
    floors = np.memmap(WORK/'floors.f32', '<f4', 'r').reshape(-1, 3, 3)
    src = np.fromfile(WORK/'floors.u4', '<u4')
    names = np.array([n.startswith('buildings') for n in json.loads((WORK/'floors.json').read_text())])
    q = np.load(WORK/'cells.npz')
    li, fi = (q['a'], q['b'], 4.), (q['c'], q['d'], 4.)


def walk(sill, lines):
    """The way out: level per distance, and what one stands on (g terrain, p paving close to it, f fixed or other floor, b shell)"""
    y, out, stop = sill, [], None
    for d, (ground, layer) in lines:
        c = [(v, k) for v, k in layer if v <= y+UP]
        if ground is not None and ground <= y+UP:
            c.append((ground, 'g'))
        if not c or (ground is not None and ground > y+UP and not any(v > ground-.02 for v, _ in c)):
            stop = stop or ['up', d, round((ground if ground is not None else y)-y, 3)]
            out.append((None, 'x'))
            break
        v, k = max(c)
        if k != 'g' and ground is not None and v-ground < .06:
            k = 'p'
        if y-v > DOWN and stop is None:
            stop = ['down', d, round(v-y, 3)]
        out.append((round(float(v), 3), k))
        y = v
    return out, stop


def one(q):
    x, z, nx, nz = (q[k] for k in ('x', 'z', 'nx', 'nz'))
    a = np.array(live[pick(li, x+3*nx, z+3*nz, 7)], 'f8')
    j = pick(fi, x+3*nx, z+3*nz, 7)
    b, own = np.array(floors[j], 'f8'), names[src[j]]
    side = min(.45, max(.25, (q['width'] or 1)/2-.15))
    lines = []
    for t in (0, -side, side):
        rows = []
        for d in AT:
            u, v = x+nx*d-nz*t, z+nz*d+nx*t
            g, _ = layers(a, u, v)
            f, i = layers(b, u, v)
            rows.append((d, (round(float(g.max()), 3) if len(g) else None, [(round(float(w), 3), 'b' if own[k] else 'f') for w, k in zip(f, i)])))
        lines.append(rows)
    ground = [r[1][0] for r in lines[0]]
    sill, how = q['sill'], q['how']
    if how == 'panel':
        # A pane without ground or floor at its foot is a window
        c = [w for d, (g, f) in lines[0][1:5] for w in ([g] if g is not None else [])+[w for w, _ in f] if abs(w-sill) < UP]
        if not c:
            sill, how = None, 'wall'
    if how == 'pulls':
        sill = None                          # known to 10 cm only from the height of the pulls
    if sill is None:
        # No door in the model: the level one stands on at the wall, not a ledge or a window sill
        near = next((g for g in ground if g is not None), None)
        if near is not None:
            c = [v for d, (g, f) in lines[0][1:4] for v in ([g] if g is not None else [])+[w for w, _ in f if g is not None and 0 < w-g < UP]]
        else:
            c = [w for d, (g, f) in lines[0][1:4] for w, _ in f if abs(w-q['guess']) < 1.6]
            c = [min(c, key=lambda w: abs(w-q['guess']))] if c else []
        sill = float(np.median(c)) if c else None
    out = dict(ground=ground, how=how)
    if sill is not None:
        W = [walk(sill+.02, r) for r in lines]
        out.update(stand=[w[0] for w, _ in [(p, None) for p in W[0][0]]], on=''.join(p[1] for p in W[0][0]), stop=W[0][1],
                   side_stand=[[p[0] for p in w[0]] for w in W[1:]], side_stop=[w[1] for w in W[1:]], level=round(float(sill), 3))
        # Terrain across the width right at the door: how much of the leaf is buried
        out['ground_sides'] = [[r[1][0] for r in rows[:6]] for rows in lines[1:]]
        out['over'] = [round(float(min([w for w, _ in f if w > sill+1.7] or [0])), 2) or None for _, (g, f) in lines[0]]
    return out


def prepare():
    a, b, _ = cells(np.fromfile(WORK/'live.f32', '<f4').reshape(-1, 3, 3))
    c, d, _ = cells(np.fromfile(WORK/'floors.f32', '<f4').reshape(-1, 3, 3))
    np.savez(WORK/'cells.npz', a=a, b=b, c=c, d=d)


def everything(D):
    """Adds the profile, the heights of 2025 and the distance to the walls to rows with x z nx nz width sill"""
    # Heights of 2025; holes of the survey take the nearest known cell within 4 m
    S = Survey()
    X, Z, NX, NZ = (np.array([q[k] for q in D]) for k in ('x', 'z', 'nx', 'nz'))
    t = np.array(AT)
    px, pz = X[:, None]+NX[:, None]*t, Z[:, None]+NZ[:, None]*t
    up, how = lift(px, pz)
    raw, top = S.at(S.ground, px, pz)+up, S.at(S.surface, px, pz)+up
    for q, r in zip(D, raw):
        v = r[np.isfinite(r)]
        q['guess'] = float(v[0]) if len(v) else 85.
    with ProcessPoolExecutor(JOBS, initializer=start) as pool:
        for q, m in zip(D, pool.map(one, D, chunksize=20)):
            q.update(m)
    import shapely
    P = [shapely.Polygon(r).buffer(0) for q in buildings().values() for r in q['polygons'] if len(r) > 3]
    tree = shapely.STRtree(P)
    pts = shapely.points(px.ravel(), pz.ravel())
    k = tree.query_nearest(pts, all_matches=False)
    wall = np.full(px.size, np.nan)
    wall[k[0]] = shapely.distance(np.array(P, object)[k[1]], pts[k[0]])
    wall = wall.reshape(px.shape)
    M = Map()
    want, move, code = (M.at(k, px, pz) for k in ('change_wanted', 'change', 'reason'))
    num = lambda v: None if not np.isfinite(v) else round(float(v), 3)
    for i, q in enumerate(D):
        q['y25'], q['roof25'], q['clear'] = [num(v) for v in raw[i]], [num(v) for v in top[i]], [num(v) for v in wall[i]]
        q['want'], q['move'], q['code'] = [num(v) for v in want[i]], [num(v) for v in move[i]], [num(v) for v in code[i]]
        q['area'] = area_of(q['x'], q['z'])
        q['lift'] = num(up[i][7])
        q.pop('guess')
    return how


if __name__ == '__main__':
    prepare()
    D = json.loads((WORK/'doors0.json').read_text())
    how = everything(D)
    (WORK/'doors1.json').write_text(json.dumps(D))
    print(len(D), 'doors measured, level of the survey:', how)
