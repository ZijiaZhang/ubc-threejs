"""Step 11: sets the example of a kind down at every place, as the page will do it, and measures both surfaces against each
other. <work>/proof.npz: per thing of placed.npz the share within 1 cm (example on thing, thing on example), the distance of
the worst twentieth and the difference of the outer size."""
from concurrent.futures import ProcessPoolExecutor
import time
from live import *
import numpy as np
import fit
import merge
from merge import Units
from table import kinds

OPT = {k[0]: k[3] for k in kinds()}


def stand(x, at, yaw, up, scale):
    """points of a model on the map"""
    return (x*scale)@frame(yaw, up).T+at


def frame(yaw, up):
    """the three axes of a model as columns, as src/small-codec.js has them: the turn first, then the shortest way to the slope"""
    a = np.radians(yaw)
    c, s = np.cos(a), np.sin(a)
    ux, uy, uz = up

    def tip(x, z):
        d = ux*x+uz*z
        return [x-ux*d/(1+uy), -d, z-uz*d/(1+uy)]
    return np.array([tip(c, -s), up, tip(s, c)]).T


def job(q):
    U = merge.U
    P = merge.P
    ex, rows = q
    i = P['unit'][ex]
    E = np.asarray(U.V[U.tris(i)], 'f8')
    M = frame(P['yaw'][ex], P['up'][ex])
    X = (E-P['at'][ex])@M                                         # in the frame of the model
    flat = OPT[str(P['kind'][ex])].get('flat')
    if flat:
        X = X[X[:, :, 1].max(1) > -flat*1.5]
    out = []
    for r in rows:
        k = P['unit'][r]
        W = stand(X.reshape(-1, 3), P['at'][r], P['yaw'][r], P['up'][r], P['scale'][r]).reshape(X.shape)
        T = np.asarray(U.V[U.tris(k)], 'f8')
        fl = U.floor[k]-.01
        if flat:
            t = (T-P['at'][r])@frame(0, P['up'][r])
            T, fl = T[t[:, :, 1].max(1) > -flat*1.5], -1e9
            if not len(T):
                out.append((r, 0, 0, 1, 1, 0, 1, 1))
                continue
        a, b = fit.Thing(W, floor=fl), fit.Thing(T, floor=fl)
        qa = a.p+a.mid
        qb = b.p+b.mid
        if a.over.sum() > 20 and b.over.sum() > 20:
            qa, qb = qa[a.over], qb[b.over]
        if flat:                                                  # what lies deeper is not seen
            h = P['up'][r]
            qa, qb = (q[(q-P['at'][r])@h > -flat] for q in (qa, qb))
        d1, d2 = b.off(qa-b.mid)[0], a.off(qb-a.mid)[0]
        top = W[:, :, 1].max()-T[:, :, 1].max()
        out.append((r, (d1 <= .0101).mean(), (d2 <= .0101).mean(), np.quantile(d1, .95), np.quantile(d2, .95), top, d1.max(), d2.max()))
    return out


def start(name):
    merge.start(name)
    merge.P = dict(np.load(WORK/'placed.npz', allow_pickle=True))


def main():
    t0 = time.time()
    P = dict(np.load(WORK/'placed.npz', allow_pickle=True))
    mats = json.loads((WORK/'materials.json').read_text(encoding='utf8'))
    jobs = []
    for k in np.unique(P['kind']):
        r = np.flatnonzero(P['kind'] == k)
        ex = r[P['unit'][r] == mats[k]['example']][0]
        jobs += [(ex, q.tolist()) for q in np.array_split(r, 1+len(r)//30)]
    out = np.zeros((len(P['kind']), 7))
    with ProcessPoolExecutor(3, initializer=start, initargs=('units2.npz',)) as e:
        for q in e.map(job, jobs):
            for r, *v in q:
                out[r] = v
    np.savez(WORK/'proof.npz', kind=P['kind'], unit=P['unit'], cover=out[:, :2], off=out[:, 2:4], top=out[:, 4], most=out[:, 5:])
    print(len(out), 'proved', round(time.time()-t0), 's')
    for k in np.unique(P['kind']):
        r = P['kind'] == k
        c = out[r][:, :2].min(1)
        print(f'{k:22s} {r.sum():4d}  cover least {c.min():.2f} middle {np.median(c):.2f}  under .95 {(c < .95).sum():3d}  worst twentieth {out[r][:, 2:4].max():.3f}  top {np.abs(out[r][:, 4]).max():.3f}')


if __name__ == '__main__':
    main()
