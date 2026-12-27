"""Step 9: small things whose name the first step passed over (in MORE of gather.py the blanks do not count, so names of two
words are not found there). They are put behind everything else, so that the numbers in table.py stay as they are.

Adds to small.*, pieces.npz, units2.npz, kinds2.npz and floor2.npy; run it after cut.py."""
from concurrent.futures import ProcessPoolExecutor
import collections
import re
import time
from live import *
import numpy as np
from gather import names, one, start
from joins import STEP, cover, parts, touching
from merge import Units
from shapes import classes, measures

LATE = re.compile(r'^(BUCH \| Wheel stops|Fairview One \| Service court planters|Field \| (Brockhouse Park drinking|Hawthorn lantern|Village Square 0|Walter Gage|Wesbrook Park)'
                  r'|Learners \| Sloped precast|MUSC \| Flowering|Marine walk \| Granite, iron|Old Barn \| Furniture|PARC \| Circular|PARH \| Parking lines|PHRM \| Plaza'
                  r'|SHED \| Curbs|Scarfe lane \| Low walls|TRFH \| Paver|Theology \| Granite returns|Vanier edge \| Concrete table|West crossing \| Walk lamps'
                  r'|West walk \| Battered|WestGate \| Planters)')


def go(first):
    start(first, None)


def main():
    t0 = time.time()
    n0 = json.loads((WORK/'late.json').read_text()) if (WORK/'late.json').is_file() else None
    s = dict(np.load(WORK/'small.npz'))
    z = dict(np.load(WORK/'pieces.npz'))
    if n0 is None:
        n0 = dict(rows=len(s['face']), pieces=len(z['id']))
        (WORK/'late.json').write_text(json.dumps(n0))
    s = {k: v[:n0['rows']] for k, v in s.items()}
    z = {k: v[:n0['rows'] if k == 'order' else n0['pieces']] for k, v in z.items()}
    for f, w in (('f32', 36), ('i8', 9), ('u8', 4)):
        with open(WORK/('small.'+f), 'r+b') as q:
            q.truncate(n0['rows']*w)
    N = names()
    c = np.load(INV/'w/pieces.npz')
    ok = np.array([bool(LATE.match(n)) for n in N])
    want = ok[c['object']]
    old = np.load(WORK/'want.npy')
    np.save(WORK/'want.npy', want)
    F = {f['path']: (f['first'], f['corners']) for f in json.loads((INV/'things.json').read_text(encoding='utf8'))['files']}
    out = []
    with ProcessPoolExecutor(3, initializer=go, initargs=(F,)) as e:
        for r in e.map(one, [(k, f) for k, f in enumerate(json.loads((WORK/'tiles.json').read_text())) if f['path'] in F], chunksize=16):
            if r is not None:
                out.append(r)
    np.save(WORK/'want.npy', old)
    tile = np.concatenate([np.full(len(r[2]), r[0], 'u2') for r in out])
    tier = np.concatenate([np.full(len(r[2]), r[1], 'u1') for r in out])
    face, piece, v, nn, rgba = (np.concatenate([r[i] for r in out]) for i in range(2, 7))
    m = ~np.isin(piece, z['id'])
    assert m.all()
    print(len(face), 'triangles', round(time.time()-t0), 's', flush=True)
    for f, a in (('f32', v), ('i8', nn), ('u8', rgba)):
        with open(WORK/('small.'+f), 'ab') as q:
            a.tofile(q)
    ob = c['object'][piece].astype('i2')
    np.savez(WORK/'small.npz', **{k: np.concatenate([s[k], q.astype(s[k].dtype)]) for k, q in dict(tile=tile, tier=tier, face=face, piece=piece, object=ob).items() if k in s})

    ids, k = np.unique(piece, return_inverse=True)
    k = k.ravel()
    n = len(ids)
    order = np.argsort(k, kind='stable')
    o = v[order[np.searchsorted(k[order], k)]][:, 0].astype('f8')
    cnt, area, mid, lo, hi, f, tag = measures(v.astype('f8')-o[:, None], k, n, rgba[:, 3])
    first = np.r_[0, np.cumsum(cnt)[:-1]]
    base = v[order[first]][:, 0].astype('f8')
    mid, lo, hi = mid+base, lo+base, hi+base
    A = np.linalg.norm(np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0]), axis=1)/2
    col = np.stack([np.bincount(k, A*(rgba[:, i]/255.)**2.2, n)/area for i in range(3)], 1)
    sunk = c['hi'][ids, 1]-hi[:, 1]
    sig = classes(cnt, f, tag)[0]
    new = dict(id=ids, first=first+n0['rows'], count=cnt, order=order+n0['rows'], object=ob[order[first]], area=area, lo=lo, hi=hi, mid=mid, f=f, tag=tag, colour=col, sig=sig+int(z['sig'].max())+1, sunk=sunk)
    np.savez(WORK/'pieces.npz', **{q: np.concatenate([z[q], np.asarray(new[q]).astype(z[q].dtype)]) for q in z})

    # heaps that touch, block by block
    pairs = []
    g = np.floor(v[:, 0][:, [0, 2]]/64).astype(int)
    for b in np.unique(g, axis=0):
        q = np.flatnonzero((np.abs(g-b) <= 1).all(1))
        p, i = cover(v[q].astype('f8')-np.r_[b[0]*64., 0, b[1]*64.], STEP)
        u, w = np.unique(k[q][i], return_inverse=True)
        if len(u) > 1:
            pairs.append(u[touching(p, w.ravel().astype('i8'))])
    c2 = parts(np.concatenate(pairs), n)
    free = sunk <= 4
    u2, k2, fl = dict(np.load(WORK/'units2.npz')), dict(np.load(WORK/'kinds2.npz')), np.load(WORK/'floor2.npy')
    U0 = len(np.load(WORK/'units2.npz')['form']) if 'late' not in u2 else int(u2['late'])
    u2['unit'], k2['kind'], fl = u2['unit'][:n0['pieces']], k2['kind'][:U0], fl[:U0]
    heap = np.full(n, -1)
    heap[free] = np.unique(c2[free], return_inverse=True)[1].ravel()
    m = heap.max()+1
    # blocks that touch each other are things of their own
    block = np.array(['Battered' in N[i] for i in new['object']])
    for h in np.unique(heap[block]):
        for q in np.flatnonzero(heap == h)[1:]:
            heap[q] = m
            m += 1
    form, label = {}, []
    for h in range(m):
        q = tuple(sorted(sig[heap == h]))
        label.append(form.setdefault(q, U0+h))
    np.savez(WORK/'units2.npz', unit=np.r_[u2['unit'], np.where(heap >= 0, heap+U0, -1)], form=np.arange(U0+m), late=U0)
    np.savez(WORK/'kinds2.npz', kind=np.r_[k2['kind'], label], names=k2['names'], firsts=k2['firsts'])
    # the ground below them: what the inventory says of the foot of the lowest piece; things and ground were moved together
    ground = np.where(np.isfinite(c['foot'][ids]), lo[:, 1]-c['foot'][ids], -1e9)
    g2 = np.array([ground[q[lo[q, 1].argmin()]] for q in (np.flatnonzero(heap == h) for h in range(m))])
    np.save(WORK/'floor2.npy', np.r_[fl, g2])
    U = Units('units2.npz')
    print(n, 'pieces', m, 'units', len(form), 'forms', 'let into the ground', int((~free).sum()), round(time.time()-t0), 's')
    for h, a in collections.Counter(label).most_common(400):
        q = U.pieces(h)
        print(h, f'{a}x', len(U.tris(h)), 't', '/'.join(dict.fromkeys(N[i] for i in U.z['object'][q])), (U.z['hi'][q].max(0)-U.z['lo'][q].min(0)).round(2), 'floor', round(float(U.floor[h]-U.z['lo'][q][:, 1].min()), 2), end='; ')


if __name__ == '__main__':
    main()
