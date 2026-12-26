"""What happens at every flight of the lists when the ground takes the heights of 2025.
Present ground and present walking surface against the ground after the change, along
the mapped line and beside it. Writes w/judge.json.  python judge.py [part parts]"""
import warnings
from concurrent.futures import ProcessPoolExecutor
from scipy import ndimage as nd
import shapely as sh
from lib import *

STEP = .5
warnings.filterwarnings('ignore', category=RuntimeWarning)
SIDE = np.array([-1., -.5, 0, .5, 1.])


def line_of(f, r):
    """mapped line with 4 m of its neighbours before and after, as points every 0.1 m"""
    pre, mid, post = ([list(map(float, p)) for p in f[k]] for k in ('pre', 'line', 'post'))
    ln = sh.LineString(pre+mid+post)
    a = sh.LineString(pre+[mid[0]]).length if pre else 0.
    L = sh.LineString(mid).length
    s = np.arange(-min(a, 4.), L+min(ln.length-a-L, 4.)+1e-6, .1)
    g = lambda q: sh.get_coordinates(sh.line_interpolate_point(ln, np.clip(q+a, 0, ln.length)))
    p, d = g(s), g(s+.6)-g(s-.6)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    return s, p, np.c_[-d[:, 1], d[:, 0]], L


class Change:
    """the change of the ground around a place: from the map if there is one, else survey + level - present ground"""

    def __init__(self, box, M, B=()):
        self.x0, self.z0 = np.floor(box[0])-6, np.floor(box[1])-6
        w, h = int((box[2]-self.x0+6)/STEP), int((box[3]-self.z0+6)/STEP)
        X, Z = np.meshgrid(self.x0+(np.arange(w)+.5)*STEP, self.z0+(np.arange(h)+.5)*STEP)
        y = M.hit(X, Z)[1]
        self.known = np.isfinite(y)
        self.c = field('change_wanted', X, Z, 0.)
        if self.c is not None:
            return
        c = survey(X, Z)+LEVEL-y
        for g in B:                            # under a roof the survey does not see the ground
            c[sh.intersects_xy(g, X, Z)] = np.nan
        ok = np.isfinite(c)
        self.known = ok
        if not ok.any():
            c[:] = 0
        elif not ok.all():
            j, i = nd.distance_transform_edt(~ok, return_indices=True)[1]
            c = c[j, i]
        self.c = nd.gaussian_filter(c, .75/STEP, truncate=3)

    def __call__(self, x, z):
        u, v = (np.asarray(x)-self.x0)/STEP-.5, (np.asarray(z)-self.z0)/STEP-.5
        return nd.map_coordinates(self.c, [np.ravel(v), np.ravel(u)], order=1, mode='nearest').reshape(np.shape(x))


def slope(s, y, win=1.):
    k = int(round(win/2/.1))
    o = np.full(y.shape, np.nan)
    o[k:-k] = (y[2*k:]-y[:-2*k])/(2*k*.1)
    return o


def back(y):
    """largest movement against the main direction, after taking out bumps under 30 cm"""
    y = y[np.isfinite(y)]
    if len(y) < 5:
        return 0.
    y = nd.uniform_filter1d(y, 3)
    if y[-1] < y[0]:
        y = -y
    return float((np.maximum.accumulate(y)-y).max())


def one(a):
    k, f, r, G, kind, P, PI, box, B = a
    M = Mesh(G)
    s, p, n, L = line_of(f, r)
    C = Change(box, M, B)
    x, z = p[:, :1]+n[:, :1]*SIDE, p[:, 1:]+n[:, 1:]*SIDE
    t, y0 = M.hit(x, z)
    N = G.copy().astype('f8')
    N[:, :, 1] += C(G[:, :, 0], G[:, :, 2])
    y1 = Mesh(N).hit(x, z)[1]
    raw = survey(x, z)+level(x, z)
    # walking surface today: faces of objects and buildings a step above what was under the foot before
    top = np.full(x.shape, np.nan)
    who = np.full(x.shape, -1)
    if len(P):
        O = Mesh(P)
        for way in (1, -1):
            for q in range(len(SIDE)):
                y = np.nan
                for i in range(len(s))[::way]:
                    g = y0[i, q]
                    if not np.isfinite(g) and not np.isfinite(y):
                        continue
                    ref = np.nanmax([g, y]) if np.isfinite(y) else g
                    j, h = O.hit(x[i:i+1, q], z[i:i+1, q], ref+.31)
                    v, w = (h[0], j[0]) if np.isfinite(h[0]) and not h[0] < g else (g, -1)
                    y = v if np.isfinite(v) else y
                    if np.isfinite(v) and not v <= top[i, q]:
                        top[i, q], who[i, q] = v, w
    top = np.where(np.isfinite(top), top, y0)
    mid = (s > -1.5) & (s < L+1.5)
    q = [1, 2, 3]
    S0, S1 = np.abs(slope(s, y0)), np.abs(slope(s, y1))
    Sr = np.abs(slope(s, raw))
    med = lambda a: None if not np.isfinite(a).any() else round(float(np.nanmedian(a)), 3)
    mx = lambda A: med(np.nanmax(np.where(mid[:, None], A, np.nan)[:, q], axis=0)) if np.isfinite(A[mid][:, q]).any() else None
    # risers of the object that is there today
    d = np.diff(top[:, 2])
    ris = np.flatnonzero((np.abs(d) > .07) & (np.abs(d) < .4))
    obj = np.abs(top[:, 2]-y0[:, 2])
    out = dict(id=k, s=[round(float(s[0]), 2), .1, len(s)], L=round(L, 2), smax0=mx(S0), smax1=mx(S1), smaxr=mx(Sr),
               back0=round(np.median([back(y0[mid][:, i]) for i in q]).item(), 3), back1=round(np.median([back(y1[mid][:, i]) for i in q]).item(), 3), backr=round(np.median([back(raw[mid][:, i]) for i in q]).item(), 3),
               risers=len(ris), riser_s=[round(float(s[i]+.05), 2) for i in ris], over=med(obj[mid]),
               prof=dict(now=np.round(np.nanmedian(y0[:, q], 1), 3).tolist(), new=np.round(np.nanmedian(y1[:, q], 1), 3).tolist(), raw=np.round(np.nanmedian(raw[:, q], 1), 3).tolist(), top=np.round(top[:, 2], 3).tolist()),
               kinds=np.bincount(kind[t[t >= 0]], minlength=21).tolist() if (t >= 0).any() else [], known=round(float(C.known.mean()), 2),
               pts=np.round(p, 2).tolist(), who=[int(v) if v < 0 else int(PI[v, 0]) for v in who[:, 2]], ink=[int(v) if v < 0 else int(PI[v, 1]) for v in who[:, 2]])
    return out


def main():
    G, K = ground()
    P = np.fromfile(W/'things.f32', '<f4').reshape(-1, 3, 3)
    I = np.fromfile(W/'things.i32', '<i4').reshape(-1, 3)
    sg, sp = Squares(G), Squares(P)
    houses, codes = footprints()
    houses = sh.buffer(houses, .3)
    tree = sh.STRtree(houses)
    F, jobs = lines(), []
    for r in rows('flights.csv'):
        f = F[r['id']]
        s, p, n, L = line_of(f, r)
        box = [*(p.min(0)-3), *(p.max(0)+3)]
        a, b = sg.box(box, 8), sp.box(box)
        jobs.append((r['id'], f, r, G[a], K[a], P[b], I[b], box, list(houses[tree.query(sh.box(box[0]-8, box[1]-8, box[2]+8, box[3]+8))])))
    with ProcessPoolExecutor(2) as ex:
        R = list(ex.map(one, jobs, chunksize=8))
    (W/'judge.json').write_text(json.dumps(R).replace('NaN', 'null'))
    print(len(R), 'flights')


if __name__ == '__main__':
    main()
