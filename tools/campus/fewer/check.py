"""Reads the packed files again, without any of the numbers pack.py kept: everything that is not planting must be
there as before, with the same place, colour, shading, paving mark, joints and baked light, in the same order; the tables must
fit the files."""
from concurrent.futures import ProcessPoolExecutor
import json

from street import *           # noqa: F401,F403
from find import Plants
from light import Light
from pack import original, spread
import numpy as np

_kept = {}


def _full(S, light, f, paving):
    p, c, n, i = S.tile(f['path'])
    more = S.joints(f['path'])
    light.of(f['id'], more)
    L = light.tile(f['id'])
    uv = np.full((len(p), 2), -1)
    if L:
        o = original(S, f['path'], len(p))
        assert len(o) == len(p), f['id']+': thinned.bin does not fit'
        uv = L[0][o]
    m = np.zeros(len(p), bool)
    if f['id'] in paving:
        assert paving[f['id']][0] == len(p), f['id']+': paving.bin does not fit'
        m = spread(paving[f['id']][1:], len(p))
    far = np.zeros((len(p), 4), 'i8')                                        # distances to the joints of the paving
    if more:
        far[more[0]:more[0]+len(more[1])] = more[1]
    rows = np.concatenate([p, n, c, uv, m[:, None], far], 1).astype('i8')
    h = np.zeros(len(p), 'u8')
    with np.errstate(over='ignore'):
        for a in range(rows.shape[1]):
            h = (h ^ rows[:, a].view('u8'))*np.uint64(0x100000001b3) + np.uint64(a*7+1)
            h ^= h >> np.uint64(29)
        t = h[i]
        t = (t[:, 0]*np.uint64(3) ^ t[:, 1])*np.uint64(5) ^ t[:, 2]*np.uint64(0x9E3779B97F4A7C15)
    return p, c, n, i, uv, t, more[2:] if more else None


def _run(q):
    before, after, light, work, ks = q
    if not _kept:
        full_speed()
        a, b = Site(before), Site(after)
        _kept.update(a=a, b=b, light=Light(light), P=Plants(work), pa=a.json('props/paving.bin'), pb=b.json('props/paving.bin'), rows=b.json('props/index.json'), cells=b.json('props/cells/index.json'))
    A, B, light, P = (_kept[k] for k in ('a', 'b', 'light', 'P'))
    out = []
    ta, tb = A.tiles(), B.tiles()
    for k in ks:
        f, g = ta[k], tb[k]
        assert f['path'] == g['path']
        if A.file(f['path']) == B.file(f['path']):
            continue
        p, c, n, i, uv, t, la = _full(A, light, f, _kept['pa'])
        q, d, m, j, uw, s, lb = _full(B, light, g, _kept['pb'])
        ours = P.ask(p[i], c[i]) >= 0
        keep = t[~ours]
        w = np.isin(s, keep)
        same = np.array_equal(s[w], keep) and la == lb
        # light of new triangles: as many texels to a metre as those of the file before, or none
        lit = (uw[j] >= 0).all((1, 2))
        half = (uw[j] >= 0).all(2).any(1) & ~lit
        x = q[j]/8192.
        e = np.linalg.norm(uw[j]-np.roll(uw[j], 1, 1), axis=2).max(1)/4
        r = np.linalg.norm(x-np.roll(x, 1, 1), axis=2).max(1)
        new = lit & ~np.isin(s, t)
        b, lo, hi = g['box'], q.min(0)/8192, q.max(0)/8192
        fits = b[0] <= lo[0]+1e-3 and b[1] <= lo[2]+1e-3 and b[2] >= hi[0]-1e-3 and b[3] >= hi[2]-1e-3
        size = _kept['cells'][g['key']][g['part']][4] if g['part'] is not None else _kept['rows'][g['row']][8]
        out.append((f['id'], same, fits, size == B.file(g['path']).stat().st_size, len(i), len(j), int(half.sum()), int(new.sum()), int((new & (e > 3+r*400)).sum()), g['row']))
    return out


if __name__ == '__main__':
    import argparse
    import time
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('before')
    a.add_argument('after')
    a.add_argument('light')
    a.add_argument('work')
    a = a.parse_args()
    t = time.time()
    n = len(Site(a.before).tiles())
    with ProcessPoolExecutor(4) as e:
        R = [r for x in e.map(_run, [(a.before, a.after, a.light, a.work, range(k, min(k+40, n))) for k in range(0, n, 40)]) for r in x]
    for i, what in ((1, 'something that is not planting changed'), (2, 'box too small'), (3, 'size in the table is wrong')):
        bad = [r[0] for r in R if not r[i]]
        print(what, len(bad), bad[:6])
    print('%d files, %d -> %d triangles; %d new ones with baked light, %d of them across two pictures; half lit %d' % (len(R), sum(r[4] for r in R), sum(r[5] for r in R), sum(r[7] for r in R), sum(r[8] for r in R), sum(r[6] for r in R)))
    A, B = Site(a.before), Site(a.after)
    ra, rb = A.json('props/index.json'), B.json('props/index.json')
    less = {}
    for r in R:
        less[r[9]] = less.get(r[9], 0)+r[4]-r[5]
    print('rows of the table that are wrong', sum(x[7]-less.get(k, 0) != y[7] or x[:3] != y[:3] for k, (x, y) in enumerate(zip(ra, rb))), 'heights', len(B.json('props/cells/heights.json')) == len(A.json('props/cells/heights.json')), round(time.time()-t), 's')
