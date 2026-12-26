"""Door leaves of the building shells, found by their shape: an upright panel as large as a leaf with a pull,
lever or push plate at hand height on it.  Leaves side by side are one door.  Writes WORK/found.json."""
from base import *
from concurrent.futures import ProcessPoolExecutor

X, Z, LOW, TOP, ANG, L, W, N, KIND = range(9)


def leaves(p):
    """rows: x z sill top angle width, side of the pull (+1/-1), number of pulls, kind"""
    h = p[:, TOP]-p[:, LOW]
    wide = np.maximum(p[:, L], p[:, W])
    pull = np.flatnonzero((h > .1) & (h < 1.75) & (wide < .11) & (p[:, N] >= 8))
    panel = np.flatnonzero((h > 1.7) & (h < 3.6) & (p[:, L] > .28) & (p[:, L] < 2.2) & (p[:, W] < .22))
    if not len(pull) or not len(panel):
        return np.empty((0, 9))
    from scipy.spatial import cKDTree
    tree = cKDTree(p[panel][:, [X, Z]])
    out = []
    for i, near in zip(pull, tree.query_ball_point(p[pull][:, [X, Z]], 2.3)):
        q = panel[near]
        if not len(q):
            continue
        a = np.radians(p[q, ANG])
        dx, dz = p[i, X]-p[q, X], p[i, Z]-p[q, Z]
        along, off = dx*np.cos(a)+dz*np.sin(a), -dx*np.sin(a)+dz*np.cos(a)
        rise = p[i, LOW]-p[q, LOW]
        mid = (p[i, LOW]+p[i, TOP])/2-p[q, LOW]
        ok = (np.abs(along) < p[q, L]+.03) & (np.abs(off) < p[q, W]+.24) & (rise > .28) & (mid > .75) & (mid < 1.5) & (p[i, TOP] < p[q, TOP]-.3)
        # A pull sits at the edge of its leaf, not in the middle of a wide field, unless two leaves meet there
        ok &= (np.abs(along) > .3*p[q, L]) | (p[q, L] < .75) | (np.abs(along) < .3)
        for j, u, v in zip(q[ok], along[ok], off[ok]):
            out.append((j, i, u, v))
    if not out:
        return np.empty((0, 9))
    rows = {}
    for j, i, u, v in out:
        rows.setdefault(j, []).append((i, v))
    R = []
    # A wide field of glass counts only where no panel of the size of a leaf carries the same pull
    small = {i for j, m in rows.items() if p[j, L] < 1.35 for i, _ in m}
    for j, m in rows.items():
        if p[j, L] >= 1.35 and all(i in small for i, _ in m):
            continue
        s = np.sign(np.median([v for _, v in m])) or 1
        R.append((p[j, X], p[j, Z], p[j, LOW], p[j, TOP], p[j, ANG], 2*p[j, L], s, len(m), p[j, KIND]))
    return np.array(R)


def merge(R):
    """Frame, leaf and pane of one leaf lie in each other; leaves side by side make one door"""
    n = len(R)
    a = np.radians(R[:, 4])
    link = np.zeros((n, n), bool)
    for i in range(n):
        dx, dz = R[:, 0]-R[i, 0], R[:, 1]-R[i, 1]
        along, off = np.abs(dx*np.cos(a[i])+dz*np.sin(a[i])), np.abs(-dx*np.sin(a[i])+dz*np.cos(a[i]))
        turn = np.abs((R[:, 4]-R[i, 4]+90) % 180-90)
        link[i] = (turn < 4) & (off < .22) & (np.abs(R[:, 2]-R[i, 2]) < .28) & (along < (R[:, 5]+R[i, 5])/2+.22)
    from scipy.sparse.csgraph import connected_components
    k, lab = connected_components(link | link.T, directed=False)
    out = []
    for g in range(k):
        r = R[lab == g]
        t = np.radians(r[0, 4])
        u, v = np.cos(t), np.sin(t)
        s = (r[:, 0]-r[0, 0])*u+(r[:, 1]-r[0, 1])*v
        lo, hi = (s-r[:, 5]/2).min(), (s+r[:, 5]/2).max()
        off = -(r[:, 0]-r[0, 0])*v+(r[:, 1]-r[0, 1])*u
        side = np.sign((r[:, 6]*np.where(np.abs((r[:, 4]-r[0, 4]+90) % 360-90) < 90, 1, -1)).sum()) or 1
        m, o = (lo+hi)/2, np.median(off)
        out.append(dict(x=float(r[0, 0]+m*u-o*v), z=float(r[0, 1]+m*v+o*u), nx=float(-v*side), nz=float(u*side), width=float(hi-lo),
                        sill=float(r[:, 2].min()), sill_spread=float(np.ptp(r[:, 2])), top=float(r[:, 3].max()), panels=len(r), pulls=int(r[:, 7].max())))
    return out


def pairs(p, D):
    """Two equal upright pulls side by side and nothing like them around: the middle of a double door whose glass is part
    of a larger field, so that no leaf was found"""
    from scipy.spatial import cKDTree
    h = p[:, TOP]-p[:, LOW]
    q = p[(h > .25) & (h < 1.4) & (np.maximum(p[:, L], p[:, W]) < .07) & (p[:, N] >= 8)]
    if len(q) < 2:
        return []
    hq = q[:, TOP]-q[:, LOW]
    out, done = [], set()
    for i, near in enumerate(cKDTree(q[:, [X, Z]]).query_ball_point(q[:, [X, Z]], .9)):
        k = [j for j in near if abs(q[j, LOW]-q[i, LOW]) < .03 and abs(hq[j]-hq[i]) < .03]
        k = [j for j in k if j == i or np.hypot(q[j, X]-q[i, X], q[j, Z]-q[i, Z]) > .06]
        if len(k) != 2 or i in done:
            continue
        a, b = q[k[0]], q[k[1]]
        d = np.array([b[X]-a[X], b[Z]-a[Z]])
        if not .08 < np.hypot(*d) < .5:
            continue
        done.update(k)
        d = d/np.hypot(*d)
        x, z = (a[X]+b[X])/2, (a[Z]+b[Z])/2
        if any(np.hypot(x-e['x'], z-e['z']) < 1.2 and abs(a[LOW]-e['sill']) < 2 for e in D):
            continue
        out.append(dict(x=float(x), z=float(z), nx=float(-d[1]), nz=float(d[0]), width=1.8, sill=float(a[LOW]-.75), sill_spread=0., top=float(a[LOW]+1.45), panels=0, pulls=2))
    return out


def one(uid):
    p = np.load(WORK/'pieces.npz')[uid].astype('f8')
    R = leaves(p)
    D = merge(R) if len(R) else []
    return [dict(uid=uid, **d) for d in D+pairs(p, D)]


if __name__ == '__main__':
    ids = list(np.load(WORK/'pieces.npz').files)
    with ProcessPoolExecutor(JOBS) as pool:
        D = [d for r in pool.map(one, ids, chunksize=8) for d in r]
    live = np.fromfile(WORK/'live.f32', '<f4').reshape(-1, 3, 3)
    B = Below(live, (400, 0, 900))
    x, z, nx, nz = (np.array([d[k] for d in D]) for k in ('x', 'z', 'nx', 'nz'))
    g = np.stack([B.y(x+s*nx*t, z+s*nz*t)[0] for s in (1, -1) for t in (.5, 1.5)], 1)
    for d, q in zip(D, g):
        d['ground'] = [None if np.isnan(v) else round(float(v), 3) for v in q]
    code = {b: r['code'] for b, r in buildings().items()}
    for d in D:
        d['code'] = code.get(d['uid'], '')
        for k in ('x', 'z', 'nx', 'nz', 'width', 'sill', 'sill_spread', 'top'):
            d[k] = round(d[k], 4)
    (WORK/'found.json').write_text(json.dumps(D))
    s = np.array([d['sill'] for d in D])
    n = np.nanmin(np.abs(g-s[:, None]), 1)
    print(len(D), 'doors by shape,', sum(not d['panels'] for d in D), 'of them only by a pair of pulls;', [(t, int((n < t).sum())) for t in (.05, .2, .5, 1, 2, 3)])
