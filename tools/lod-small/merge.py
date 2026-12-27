"""Step 5: lays every unit over the first of its form, and the forms over each other: what covers within 1 cm is one kind.

<work>/laid.npz: per unit kind, turn, shift (so that kind = unit turned + shift, in the frames of the middles), scale,
both covers; per kind the unit that is its example."""
from concurrent.futures import ProcessPoolExecutor
import time
from live import *
import numpy as np
from joins import corners
import fit

GOOD = .97


class Units:
    def __init__(self, name='units.npz'):
        self.z = dict(np.load(WORK/'pieces.npz'))
        u = np.load(WORK/name)
        self.unit, self.form = u['unit'], u['form']
        o = np.argsort(self.unit, kind='stable')
        self.o = o[self.unit[o] >= 0]
        self.f = np.searchsorted(self.unit[self.o], np.arange(len(self.form)+1))
        self.V = corners()
        f = WORK/name.replace('units', 'floor').replace('.npz', '.npy')
        self.floor = np.load(f) if f.is_file() else np.full(len(self.form), -1e9)

    def pieces(self, i):
        return self.o[self.f[i]:self.f[i+1]]

    def tris(self, i):
        z = self.z
        return np.concatenate([z['order'][z['first'][k]:z['first'][k]+z['count'][k]] for k in self.pieces(i)])

    def thing(self, i, **k):
        return fit.Thing(self.V[self.tris(i)], floor=self.floor[i]-.01, **k)

    def box(self, i):
        q = self.pieces(i)
        return self.z['lo'][q].min(0), self.z['hi'][q].max(0)


def floors(U):
    """height of the ground below the feet of every unit"""
    sys.path[:0] = [str(HERE.parent/'things25')]
    import site25
    x, z, n = [], [], []
    for i in range(len(U.form)):
        v = np.asarray(U.V[U.tris(i)]).reshape(-1, 3)
        q = v[v[:, 1] < v[:, 1].min()+.15]
        q = q[np.linspace(0, len(q)-1, min(len(q), 12)).astype(int)]
        x.append(q[:, 0]), z.append(q[:, 2]), n.append(len(q))
    x, z = np.concatenate(x), np.concatenate(z)
    g = np.load(LOCAL['ground'])['t']
    keep = np.zeros((1200, 1200), bool)
    keep[((x+1200)//2).astype(int) % 1200, ((z+1200)//2).astype(int) % 1200] = True
    near = keep.copy()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            near |= np.roll(keep, (a, b), (0, 1))
    lo, hi = g.min(1), g.max(1)
    c = lambda q: ((q+1200)//2).astype(int) % 1200
    m = near[c(lo[:, 0]), c(lo[:, 2])] | near[c(hi[:, 0]), c(hi[:, 2])] | near[c(lo[:, 0]), c(hi[:, 2])] | near[c(hi[:, 0]), c(lo[:, 2])] | ((hi-lo)[:, [0, 2]].max(1) > 2)
    y = site25.Rays(g[m]).down(x, z, 400.)[1]
    k = np.repeat(np.arange(len(n)), n)
    out = np.full(len(n), -1e9)
    for i, q in enumerate(np.split(y, np.cumsum(n)[:-1])):
        if np.isfinite(q).any():
            out[i] = np.nanmedian(q)
    return out


def start(name):
    global U
    U = Units(name)


def same(job):
    """one form: all its units on its first"""
    E = U.thing(job[0])
    return [(i, *pack(fit.lay(E, U.thing(i)))) for i in job[1:]]


def pack(r):
    return r['a'], r['s'], r['scale'], r['cover'], r['off']


def cross(job):
    """form j against examples: first good one"""
    j, E = job
    T = U.thing(j)
    out = []
    for e in E:
        X = cache(e)
        r = fit.lay(X, T, give_up=.02)
        if 0 < min(r['cover']) < GOOD:
            r2 = fit.lay(X, T, scale=True)
            if np.abs(r2['scale']-1).max() <= .08 and min(r2['cover']) > min(r['cover'])+.01:
                r = r2
        out.append((e, *pack(r)))
        if min(r['cover']) >= .995:
            break
    return j, out


_cache = {}


def cache(e):
    if e not in _cache:
        if len(_cache) > 400:
            _cache.clear()
        _cache[e] = U.thing(e)
    return _cache[e]


def main():
    t0 = time.time()
    U = Units()
    if not (WORK/'floor.npy').is_file() or len(np.load(WORK/'floor.npy')) != len(U.form) or '--new' in sys.argv:
        np.save(WORK/'floor.npy', floors(U))
        print('ground', round(time.time()-t0), 's', flush=True)
    n = len(U.form)
    by = np.argsort(U.form, kind='stable')
    groups = np.split(by, np.flatnonzero(np.diff(U.form[by]))+1)
    head = np.array([g[0] for g in groups])
    kind, a, s, k, c, off = U.form.copy(), np.zeros(n), np.zeros((n, 3)), np.ones((n, 3)), np.ones((n, 2)), np.zeros((n, 2))
    jobs = [g[q] if q[0] == 0 else np.r_[g[0], g[q]] for g in groups if len(g) > 1 for q in np.array_split(np.arange(len(g)), max(1, len(g)//40))]
    M = np.zeros((len(head), 5))
    with ProcessPoolExecutor(3, initializer=start, initargs=('units.npz',)) as e:
        if '--forms' in sys.argv:
            z = np.load(WORK/'forms.npz')
            a, s, k, c, off = (z[q] for q in ('a', 's', 'scale', 'cover', 'off'))
        else:
            for r in e.map(same, jobs, chunksize=2):
                for i, *q in r:
                    a[i], s[i], k[i], c[i], off[i] = q
            np.savez(WORK/'forms.npz', a=a, s=s, scale=k, cover=c, off=off)
        print('forms laid', round(time.time()-t0), 's', 'units that do not lie on their form', int((c.min(1) < GOOD).sum()), flush=True)
        for j, h in enumerate(head):
            T = U.thing(h, many=10)
            M[j] = T.high, np.sqrt(T.long+T.short), T.area, np.sqrt(T.long), np.sqrt(T.up)
        M = np.log(np.maximum(M, 1e-3))
        many = np.array([len(g) for g in groups])
        order = np.lexsort((-np.array([len(U.tris(h)) for h in head]), -many))
        place = np.empty(len(order), int)
        place[order] = np.arange(len(order))
        tol = np.array([.12, .1, .3, .12, .12])
        jobs = []
        for j in order:
            q = np.flatnonzero((np.abs(M-M[j]) < tol).all(1) & (place < place[j]))
            q = q[np.argsort(np.abs((M[q]-M[j])/tol).sum(1))][:14]
            if len(q):
                jobs.append((head[j], head[q].tolist()))
        print(len(jobs), 'forms to compare', sum(len(q) for _, q in jobs), 'pairs', flush=True)
        R = dict(e.map(cross, jobs, chunksize=4))
    np.save(WORK/'cross.npy', np.array(list(R.items()), object), allow_pickle=True)
    np.savez(WORK/'laid.npz', kind=kind, a=a, s=s, scale=k, cover=c, off=off, head=head, order=order)
    good = {j: max((min(q[4]) for q in v), default=0) for j, v in R.items()}
    print('forms that lie on another', sum(v >= GOOD for v in good.values()), 'nearly (.9)', sum(.9 <= v < GOOD for v in good.values()), round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
