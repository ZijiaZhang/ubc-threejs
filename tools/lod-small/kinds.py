"""Step 6: joins the forms that cover each other to kinds and lays every unit on the example of its kind.

<work>/kinds.npz: per unit kind (number of the example unit), turn, shift, scale, covers, mean difference of colour; units
that do not lie within 1 cm keep a kind of their own."""
from concurrent.futures import ProcessPoolExecutor
import time
from live import *
import numpy as np
import fit
import merge
from merge import GOOD, Units


def colours(U, i):
    rgba = np.memmap(WORK/'small.u8', 'u1', 'r').reshape(-1, 4)
    return np.asarray(rgba[U.tris(i)])


def lay(job):
    e, units = job
    U = merge.U
    E = U.thing(e, colour=colours(U, e))
    out = []
    for i in units:
        T = U.thing(i, colour=colours(U, i))
        r = fit.lay(E, T, give_up=.02)
        if 0 < min(r['cover']) < .985:
            q = fit.lay(E, T, scale=True)
            if np.abs(q['scale']-1).max() <= .1 and min(q['cover']) > min(r['cover'])+.01:
                r = q
        d = 0.
        if 'on' in r:
            m, j = r['on']
            d = np.abs(T.colour[T.k[m], :3].astype(int)-E.colour[j, :3]).max(1)
            tags = float((T.colour[T.k[m], 3] != E.colour[j, 3]).mean())
            d = float((d > 24).mean())
        else:
            tags = 1.
        out.append((i, r['a'], r['s'], r['scale'], r['cover'], r['off'], d, tags))
    return e, out


def main():
    t0 = time.time()
    U = Units()
    n = len(U.form)
    z = np.load(WORK/'laid.npz')
    head, order = z['head'], z['order']
    of = {int(h): j for j, h in enumerate(head)}
    cross = dict(np.load(WORK/'cross.npy', allow_pickle=True))
    root = np.arange(len(head))
    for j in order:
        best = max(cross.get(int(head[j]), []), key=lambda q: min(q[4]), default=None)
        if best is not None and min(best[4]) >= GOOD:
            root[j] = root[of[int(best[0])]]
    exact = np.load(WORK/'forms.npz')
    kind = head[root[U.form]]
    a, s, k, c, off, d, tags = exact['a'].copy(), exact['s'].copy(), exact['scale'].copy(), exact['cover'].copy(), exact['off'].copy(), np.zeros(n), np.zeros(n)
    lost, turn_ = np.flatnonzero(kind != np.arange(n)), 0
    with ProcessPoolExecutor(3, initializer=merge.start, initargs=('units.npz',)) as e:
        while len(lost) and turn_ < 5:
            jobs = [(int(g), q.tolist()) for g in np.unique(kind[lost]) for q in np.array_split(lost[kind[lost] == g], 1+(kind[lost] == g).sum()//30)]
            bad = []
            for g, r in e.map(lay, jobs, chunksize=2):
                for i, *q in r:
                    a[i], s[i], k[i], c[i], off[i], d[i], tags[i] = q
                    if c[i].min() < .95:
                        bad.append(i)
            print('round', turn_, len(lost), 'laid', len(bad), 'do not fit', round(time.time()-t0), 's', flush=True)
            # what does not fit: those of one kind that failed try the first of them
            lost = []
            for g in np.unique(kind[bad]) if bad else []:
                q = [i for i in bad if kind[i] == g]
                kind[q] = q[0]
                a[q[0]], s[q[0]], k[q[0]], c[q[0]], off[q[0]], d[q[0]], tags[q[0]] = 0, 0, 1, 1, 0, 0, 0
                lost += q[1:]
            lost = np.array(lost, int)
            turn_ += 1
    kind[lost] = lost
    np.savez(WORK/'kinds.npz', kind=kind, a=a, s=s, scale=k, cover=c, off=off, colour=d, finish=tags)
    u, m = np.unique(kind, return_counts=True)
    print(len(u), 'kinds', int((m > 1).sum()), 'of them more than once, units in those', int(m[m > 1].sum()))


if __name__ == '__main__':
    main()
