"""Step 7: within a family, shapes that cover each other with a small scale along their own axes (and a lean for what lies
flat on a slope) come together under the most frequent one.

<work>/near.json: {head: [(example, cover, off, scale), ...]}"""
from concurrent.futures import ProcessPoolExecutor
import time
from live import *
import numpy as np
import fit
import merge
from merge import Units
from table import FAMILY, FLAT

WIDE = .16                                                        # largest change of size along one axis


def upright(t):
    """a flat thing turned level: triangles, matrix (level = t@R.T)"""
    t = np.asarray(t, 'f8')
    x = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    n = np.zeros(3)
    y = x[:, 1]/np.maximum(np.linalg.norm(x, axis=1), 1e-12)
    n = x[y > .9].sum(0)
    if not n.any():
        return t, np.eye(3)
    n /= np.linalg.norm(n)
    v, c = np.array([-n[2], 0, n[0]]), n[1]                       # n x up
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    R = np.eye(3)+K+K@K/(1+c)
    return t@R.T, R


def thing(U, i, flat, **k):
    if not flat:
        return U.thing(i, **k)
    return fit.Thing(upright(U.V[U.tris(i)])[0], **k)


def compare(job):
    j, E, flat = job
    U = merge.U
    T = thing(U, j, flat)
    out = []
    for e in E:
        X = thing(U, e, flat)
        r = fit.lay(X, T)
        if min(r['cover']) < .985:
            q = fit.lay(X, T, scale=True)
            if min(q['cover']) > min(r['cover'])+.01:
                r = q
        out.append((e, *(float(v) for v in r['cover']), *(float(v) for v in r['off']), *(float(v) for v in r['scale'])))
        if min(r['cover']) > .99:
            break
    return j, out


def main():
    t0 = time.time()
    U = Units()
    kind = np.load(WORK/'kinds.npz')['kind']
    n = np.bincount(kind, minlength=len(kind))
    jobs = []
    for f, H in FAMILY.items():
        H = [h for h in dict.fromkeys(H) if n[h]]
        flat = f in FLAT
        t = np.array([len(U.tris(h)) for h in H])
        H = [H[i] for i in np.lexsort((-t, -n[H]))]
        S = []
        for h in H:
            T = thing(U, h, flat, many=10)
            S.append([T.high, np.sqrt(T.long), np.sqrt(T.short), T.area])
        S = np.log(np.maximum(S, 1e-3))
        for i in range(1, len(H)):
            d = np.abs(S[:i]-S[i])
            q = np.flatnonzero((d < [.2+.3*flat, .22, .3, .5]).all(1))
            q = q[np.argsort((d[q]/[.2, .2, .25, .5]).sum(1))][:8]
            if len(q):
                jobs.append((H[i], [H[k] for k in q], flat))
    print(len(jobs), 'shapes', sum(len(j[1]) for j in jobs), 'pairs', flush=True)
    R = {}
    with ProcessPoolExecutor(3, initializer=merge.start, initargs=('units.npz',)) as e:
        for j, r in e.map(compare, jobs, chunksize=3):
            R[j] = r
            if len(R) % 60 == 0:
                print(len(R), round(time.time()-t0), 's', flush=True)
    json.dump({str(k): v for k, v in R.items()}, open(WORK/'near.json', 'w'))
    print('done', round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
