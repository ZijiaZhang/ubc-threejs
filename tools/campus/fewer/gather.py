"""One pass over the tiles as they are now: all planting with its place in the files, cut into single leaves and
stems, sorted by squares of 24 m; and everything else that stands in the way of a look."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from street import *           # noqa: F401,F403
from find import Plants
from light import thinned
from solids import store
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

BLOCK = 24.
_kept = {}


def _tile(a):
    layers, work, k, path = a
    if not _kept:
        full_speed()
        _kept.update(site=Site(layers), plants=Plants(work))
    p, c, n, i = _kept['site'].tile(path)
    x = _kept['site'].joints(path)
    own = [int(x[2]), int(x[3])] if x and x[2] else None
    if not len(i):
        return k, None, np.zeros((0, 3, 3), 'f4'), own
    q, w = p[i], c[i]
    o = _kept['plants'].ask(q, w)
    m = np.flatnonzero(o >= 0)
    return k, (q[m], n[i[m]], ink(w[m]), o[m].astype('u2'), m.astype('u4'), i[m].astype('u4')), (q[o < 0]/8192).astype('f4'), own


def pieces(p):
    """number of the leaf or stem of every triangle: triangles hang together where exactly two share an edge.
    Leaves that only meet at the stalk, and three or more blades along one line, are single"""
    q = p.reshape(-1, 3).astype('i8')
    q = q-q.min(0)
    key = (q[:, 0] << 42)+(q[:, 1] << 21)+q[:, 2]
    if (q.max(0) >= 1 << 21).any():             # an object of more than 256 m
        _, key = np.unique(q, axis=0, return_inverse=True)
        key = key.ravel()
    _, w = np.unique(key, return_inverse=True)
    g = w.reshape(-1, 3).astype('i8')
    n = len(g)
    a = np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]])
    k = np.minimum(a[:, 0], a[:, 1]) << 32 | np.maximum(a[:, 0], a[:, 1])
    f = np.tile(np.arange(n), 3)
    o = np.argsort(k, kind='stable')
    k, f = k[o], f[o]
    s = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    c = np.diff(np.r_[s, len(k)])
    s = s[c == 2]
    m, l = connected_components(coo_matrix((np.ones(len(s), 'i1'), (f[s], f[s+1])), shape=(n, n)), directed=False)
    return l, m


def _cut(a):
    file, spans = a
    full_speed()
    p, out = np.load(file, mmap_mode='r'), []
    for x, y in spans:
        t = np.asarray(p[x:y])
        l, m = pieces(t)
        lo, hi = np.full((m, 3), 2**30), np.full((m, 3), -2**30)
        for k in range(3):
            for j in range(3):
                np.minimum.at(lo[:, k], l, t[:, j, k])
                np.maximum.at(hi[:, k], l, t[:, j, k])
        mid = (lo+hi)/2/8192
        out.append((l, m, (np.floor(mid[:, 0]/BLOCK).astype('i4')+512)*1024+np.floor(mid[:, 2]/BLOCK).astype('i4')+512))
    return out


def make(layers, work, jobs=4):
    work, S = Path(work), Site(layers)
    tl = S.tiles()
    P, rest, own = [], [], {}
    with ProcessPoolExecutor(jobs) as e:
        for k, a, r, x in e.map(_tile, [(layers, str(work), k, f['path']) for k, f in enumerate(tl)], chunksize=16):
            rest.append(r)
            if x:
                own[tl[k]['id']] = x
            if a:
                P.append((*a, np.full(len(a[0]), k, 'u2')))
        rest = np.concatenate(rest)
        store(rest, str(work/'street'))
        many = len(rest)
        del rest
        p, n, w, o, f, v, t = (np.concatenate(x) for x in zip(*P))
        del P
        s = np.argsort(o, kind='stable')
        p, n, w, o, f, v, t = p[s], n[s], w[s], o[s], f[s], v[s], t[s]
        np.save(work/'raw.npy', p)
        at = np.flatnonzero(np.r_[True, o[1:] != o[:-1], True])
        spans = list(zip(at[:-1], at[1:]))
        spans.sort(key=lambda q: q[0]-q[1])
        jobs_ = [spans[i::16*jobs] for i in range(16*jobs)]
        got = {x: r for job, rr in zip(jobs_, e.map(_cut, [(str(work/'raw.npy'), j) for j in jobs_ if j])) for (x, _), r in zip(job, rr)}
    piece, block, first = np.empty(len(p), 'u4'), np.empty(len(p), 'i4'), 0
    for x, y in zip(at[:-1], at[1:]):
        l, m, b = got[x]
        piece[x:y], block[x:y] = l+first, b[l]
        first += m
    s = np.lexsort((piece, o, block))
    (work/'raw.npy').unlink()
    piece = piece[s]
    new = np.cumsum(np.r_[True, piece[1:] != piece[:-1]], dtype='u4')-1          # numbered in order
    np.save(work/'p.npy', p[s])
    np.save(work/'n.npy', n[s])
    np.save(work/'c.npy', w[s])
    np.save(work/'v.npy', v[s])
    np.savez(work/'t.npz', object=o[s], face=f[s], tile=t[s], piece=new)
    u, a = np.unique(block[s], return_index=True)
    np.savez(work/'blocks.npz', block=u, first=np.r_[a, len(p)])
    (work/'thin.json').write_text(json.dumps(thinned(S)))
    (work/'own.json').write_text(json.dumps(own))
    (work/'tiles.json').write_text(json.dumps([f['path'] for f in tl]))
    return len(p), int(new[-1])+1, len(u), many


if __name__ == '__main__':
    import argparse
    import time
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('layers')
    a.add_argument('work')
    a = a.parse_args()
    t = time.time()
    print('%d triangles of plants, %d leaves and stems, %d squares; %d other triangles' % make(a.layers, a.work), round(time.time()-t), 's')
