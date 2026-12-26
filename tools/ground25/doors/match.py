"""Which door of the model is which entrance of the register.  WORK/doors0.json: one row per door with place, direction,
width and sill, and how it was found:
  leaf    a leaf with its pull                        panel   a panel as large as a leaf, no pull (nearest to the register)
  pulls   a pair of pulls on a wide field of glass
  wall    only the wall behind the register's point   none    no wall there: building, wing or door not in the model"""
from base import *
from concurrent.futures import ProcessPoolExecutor
from scipy.optimize import linear_sum_assignment
from codec import Tile, load

X, Z, LOW, TOP, ANG, L, W, N, KIND = range(9)


def panel(p, r, g):
    """Nearest panel of the size of a door, facing the way the register says if there is one"""
    h = p[:, TOP]-p[:, LOW]
    dx, dz = p[:, X]-r['x'], p[:, Z]-r['z']
    d = np.hypot(dx, dz)
    a = np.radians(p[:, ANG])
    c = -np.sin(a)*r['nx']+np.cos(a)*r['nz']
    out = dx*r['nx']+dz*r['nz']
    ok = (h > 1.85) & (h < 3.7) & (p[:, L] > .33) & (p[:, L] < 1.7) & (p[:, W] < .22) & (d < 2.6) & (p[:, LOW]-g > -1.6) & (p[:, LOW]-g < 2.6)
    if not ok.any():
        return None
    cost = d+np.where(np.abs(c) > .9, 0, 1.2)+np.where((h < 2.75) & (p[:, L] < 1.1), 0, .35)+.1*np.abs(out)+.5*np.abs(p[:, LOW]-g)
    k = np.flatnonzero(ok)[np.argmin(cost[ok])]
    s = np.sign(c[k]) or 1
    if abs(c[k]) < .3:                 # seen from the side: the way out is where the ground lies nearer to the sill, see measure.py
        s = 1
    # Frame, leaf and pane in each other: the lowest of those close to the best one
    same = ok & (np.abs(dx-dx[k]) < .3) & (np.abs(dz-dz[k]) < .3) & (np.abs(p[:, LOW]-p[k, LOW]) < .15) & (np.abs(p[:, ANG]-p[k, ANG]) < 5)
    return dict(x=float(p[k, X]), z=float(p[k, Z]), nx=float(-np.sin(a[k])*s), nz=float(np.cos(a[k])*s), width=float(2*p[k, L]),
                sill=float(p[same, LOW].min()), sill_spread=float(np.ptp(p[same, LOW])), top=float(p[k, TOP]), aside=bool(abs(c[k]) < .3))


def wall(tri, r, g):
    """First upright face behind the register's point, seen from outside at breast height"""
    n = np.array([r['nx'], r['nz']])
    c = np.array([r['x'], 0, r['z']])
    B = Below(tri, c)
    hit = []
    for side in (-.35, 0, .35):
        for up in (.8, 1.3, 1.8):
            o = np.array([[n[0]*3-n[1]*side, g+up, n[1]*3+n[0]*side]], 'f4')
            d = np.array([[-n[0], 0, -n[1]]], 'f4')
            t = float(B.scene.run(o, d, query='DISTANCE')[0])
            hit.append(3-t if t < 7 else np.nan)
    hit = np.array(hit)
    if np.isfinite(hit).sum() < 3:
        return None
    m = float(np.nanmedian(hit))
    return dict(x=r['x']+n[0]*m, z=r['z']+n[1]*m, nx=r['nx'], nz=r['nz'], width=1.2, sill=None, moved=m)


def rest(job):
    """Entrances of one building that have no leaf with a pull"""
    uid, rows = job
    out = []
    p = np.load(WORK/'pieces.npz')
    p = p[uid].astype('f8') if uid in p.files else None
    tri = None
    for r, g in rows:
        q = panel(p, r, g) if p is not None else None
        how = 'panel'
        if q is None and p is not None:
            if tri is None:
                o = next(b['origin'] for b in json.loads((PUBLIC/'buildings/index.json').read_text()) if b['uid'] == uid)
                t = Tile(load(f'buildings/{uid}.bin', PUBLIC).raw)
                tri = (t.xyz+np.array(o))[t.index]
                tri = tri[np.linalg.norm(np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]), axis=1) > 1e-8]
            q, how = wall(tri, r, g), 'wall'
        out.append((r['door'], how, q))
    return out


if __name__ == '__main__':
    R = register()
    D = json.loads((WORK/'found.json').read_text())
    live = Below(np.fromfile(WORK/'live.f32', '<f4').reshape(-1, 3, 3), (400, 0, 900))
    rx, rz, rn = (np.array([[r[k] for k in q] for r in R], 'f8') for q in (('x',), ('z',), ('nx', 'nz')))
    g = np.stack([live.y(rx[:, 0]+rn[:, 0]*t, rz[:, 0]+rn[:, 1]*t)[0] for t in (1, 2, 3, 0)], 1)
    g = np.array([next((v for v in q if np.isfinite(v)), 85.) for q in g])
    near = np.array([min([abs(v-d['sill']) for v in d['ground'] if v is not None] or [99]) for d in D])
    # What looks like a door but has neither ground nor floor in front of it at its sill: a sign over the entrance, glass
    # with ornaments, a balcony
    floors = Below(np.fromfile(WORK/'floors.f32', '<f4').reshape(-1, 3, 3), (400, 0, 900))
    fx, fz, fn, fs = (np.array([[d[k] for k in q] for d in D], 'f8') for q in (('x',), ('z',), ('nx', 'nz'), ('sill',)))
    low = np.full(len(D), 9.)
    for t in (.3, .6, .9):
        for up in (.4, 1.2):
            y = floors.y(fx[:, 0]+fn[:, 0]*t, fz[:, 0]+fn[:, 1]*t, fs[:, 0]+up)[0]
            low = np.fmin(low, np.abs(y-fs[:, 0]))
    stands = (near < .6) | (low < .5)
    print((~stands).sum(), 'of', len(D), 'have nothing to stand on')
    rows, taken, todo, later = {}, set(), {}, []
    for uid in sorted({r['uid'] or '' for r in R}):
        a = [r for r in R if (r['uid'] or '') == uid]
        b = [k for k, d in enumerate(D) if d['uid'] == uid and near[k] < 3.5 and stands[k] and d['panels']]
        got = set()
        if b:
            d = np.array([[np.hypot(D[k]['x']-r['x'], D[k]['z']-r['z']) for k in b] for r in a])
            c = np.array([[D[k]['nx']*r['nx']+D[k]['nz']*r['nz'] for k in b] for r in a])
            ok = (d < 1.3) | ((d < 3.5) & (c > .7)) | ((d < 9) & (c > .9))
            # A good match first; one far away only for entrances that are left over
            cost = np.where(ok, d+1.5*(1-c)*(d > .4)+np.where(d > 3.5, 40, 0), 1e4)
            i, j = linear_sum_assignment(cost)
            for m, n in zip(i, j):
                if cost[m, n] < 1e3:
                    k = b[n]
                    got.add(a[m]['door'])
                    taken.add(k)
                    rows[a[m]['door']] = dict(D[k], how='leaf', away=round(float(d[m, n]), 2), turn=round(float(c[m, n]), 2))
        left = [r for r in a if r['door'] not in got]
        # Two entrances of the register at one door of the model (single leaves of a wide front)
        for r in left:
            q = [(np.hypot(D[k]['x']-r['x'], D[k]['z']-r['z']), k) for k in b]
            q = [(v, k) for v, k in q if v < max(1., D[k]['width']/2+.4) and D[k]['nx']*r['nx']+D[k]['nz']*r['nz'] > .7]
            if q:
                v, k = min(q)
                rows[r['door']] = dict(D[k], how='leaf', away=round(float(v), 2), turn=1, shared=True)
            else:
                later.append(r)
    # The register sometimes names another building than the one whose shell has the door, and some doors are only a pair of
    # pulls on a wide field of glass (their direction: the side on which the ground lies nearer to the sill, or the register's)
    c = [k for k, d in enumerate(D) if k not in taken and near[k] < (3.5 if d['panels'] else .6) and stands[k]]
    d = np.array([[np.hypot(D[k]['x']-r['x'], D[k]['z']-r['z']) for k in c] for r in later])
    s = np.array([[D[k]['nx']*r['nx']+D[k]['nz']*r['nz'] for k in c] for r in later])
    pair = np.array([not D[k]['panels'] for k in c])
    s = np.where(pair, np.abs(s), s)
    same = np.array([[D[k]['uid'] == r['uid'] for k in c] for r in later])
    ok = (d < 1.3) | ((d < 3.5) & (s > .7)) | (same & pair & (d < 9) & (s > .8))
    cost = np.where(ok, d+1.5*(1-s)*(d > .4)+.3*~same, 1e4)
    for m, n in zip(*linear_sum_assignment(cost)):
        if cost[m, n] < 1e3:
            r, q, f = later[m], D[c[n]], 1
            if not q['panels']:
                e = [min([abs(v-q['sill']) for v in w if v is not None] or [9]) for w in (q['ground'][:2], q['ground'][2:])]
                f = np.sign(q['nx']*r['nx']+q['nz']*r['nz']) or 1
                if abs(e[0]-e[1]) > .3:
                    f = 1 if e[0] < e[1] else -1
            taken.add(c[n])
            rows[r['door']] = dict(q, nx=q['nx']*f, nz=q['nz']*f, how='leaf' if q['panels'] else 'pulls', away=round(float(d[m, n]), 2), turn=round(float(s[m, n]), 2), other=not bool(same[m, n]))
    print(len(later), 'left after the own building,', sum(r['door'] in rows for r in later), 'of them found in another shell or by a pair of pulls')
    for r in later:
        if r['door'] not in rows:
            todo.setdefault(r['uid'] or '', []).append((r, float(g[r['door']])))
    with ProcessPoolExecutor(JOBS) as pool:
        for res in pool.map(rest, todo.items(), chunksize=4):
            for i, how, q in res:
                rows[i] = dict(q, how=how) if q else dict(how='none', x=R[i]['x'], z=R[i]['z'], nx=R[i]['nx'], nz=R[i]['nz'], width=1.2, sill=None)
                rows[i]['away'] = round(float(np.hypot(rows[i]['x']-R[i]['x'], rows[i]['z']-R[i]['z'])), 2)
    out = []
    for r in R:
        q = rows[r['door']]
        out.append(dict(door=str(r['door']), building=r['code'], uid=r['uid'], type=r['type'], status=r['status'], leaves=r['leaves'], register=[r['x'], r['z']],
                        **{k: q.get(k) for k in ('x', 'z', 'nx', 'nz', 'width', 'sill', 'sill_spread', 'top', 'how', 'away', 'turn', 'aside', 'shared', 'moved', 'other')}))
    code = {b: q['code'] for b, q in buildings().items()}
    n = 0
    for k, d in enumerate(D):
        if k in taken or not d['panels'] or near[k] > 2.5 or not stands[k] or any(np.hypot(d['x']-q['x'], d['z']-q['z']) < .5 for q in rows.values() if q['how'] == 'leaf'):
            continue
        n += 1
        out.append(dict(door=f'm{n}', building=code.get(d['uid'], ''), uid=d['uid'], type='', status='model only', leaves=None, register=None,
                        **{k: d.get(k) for k in ('x', 'z', 'nx', 'nz', 'width', 'sill', 'sill_spread', 'top')}, how='leaf', away=None, turn=None, aside=None, shared=None, moved=None))
    for q in out:
        for k in ('x', 'z', 'nx', 'nz', 'width', 'sill', 'sill_spread', 'top', 'moved'):
            if q[k] is not None:
                q[k] = round(q[k], 4)
    (WORK/'doors0.json').write_text(json.dumps(out))
    from collections import Counter
    print(Counter((q['how'], q['register'] is not None) for q in out), 'register within 1 m', sum(q['how'] == 'leaf' and (q['away'] or 9) < 1 for q in out), 'over 3.5 m', sum((q['away'] or 0) > 3.5 for q in out))
