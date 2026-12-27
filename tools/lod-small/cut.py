"""Step 8: takes apart what touches but is two things: banners on lamps, posts in chains, signs on lamps, grass round
bollards, tables end to end; and gathers the domes of a warning pad.

<work>/units2.npz: unit per piece; numbers up to those of units.npz are the same things as there (less what was cut off),
the new ones follow. <work>/kinds2.npz: kind per unit as in kinds.npz, for the new ones what they were cut out as."""
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from live import *
import numpy as np
from gather import names
from merge import Units

PADS = ('Agronomy east', 'Gage corner', 'East Mall', 'Wordsworth walk', 'Thunderbird court', 'Southern | Campus hardware', 'University west', 'Stadium Road')


def fields(U, name):
    """pieces of the domes of every pad"""
    z = U.z
    d = z['hi']-z['lo']
    ok = np.isin(z['count'], (20, 28)) & (d[:, 1] < .03) & (d[:, [0, 2]].max(1) < .06) & (np.abs(d[:, 0]-d[:, 2]) < .004)
    q = np.array([k for k in np.flatnonzero(ok) if name[z['object'][k]].startswith(PADS)])
    p = ((z['lo']+z['hi'])/2)[q]
    o = z['object'][q]
    a = cKDTree(p).query_pairs(.13, output_type='ndarray')
    a = a[o[a[:, 0]] == o[a[:, 1]]]
    c = connected_components(coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(len(q),)*2), directed=False)[1]
    out = []
    for i in np.flatnonzero(np.bincount(c) >= 80):
        k = np.flatnonzero(c == i)
        if len(k) == 378:                                         # two pads side by side
            e = p[k][:, [0, 2]]-p[k][:, [0, 2]].mean(0)
            s = e@np.linalg.eigh(e.T@e)[1][:, 1]
            out += [q[k[s < 0]], q[k[s >= 0]]]
        else:
            out.append(q[k])
    return out


def main():
    U = Units()
    name = names()+['2025']
    z = U.z
    kind = np.load(WORK/'kinds.npz')['kind']
    unit = U.unit.copy()
    label = kind.astype(int).tolist()
    count, first = {}, {}

    def new(pieces, k):
        pieces = np.asarray(pieces, int)
        if len(pieces):
            if isinstance(k, str):                                # a name for table.py: the first one gives the number
                k = first.setdefault(k, len(label))
            unit[pieces] = len(label)
            label.append(k if k is not None else len(label))
            count[k] = count.get(k, 0)+1

    def of(*heads):
        return [int(i) for h in heads for i in np.flatnonzero(kind == h)]

    for f in fields(U, name):
        new(f, f'pad-{len(f)}')
    low = lambda i, q: z['lo'][q][:, 1]-U.box(i)[0][1]
    text = lambda q: np.array([name[z['object'][k]] for k in q])
    # pennants on walk lights; one cloth lies apart
    for i in of(5162, 2415, 5175, 5167):
        q = U.pieces(i)
        q = q[low(i, q) > 2]
        b = (z['lo'][q].min(0)+z['hi'][q].max(0))/2
        far = [k for k in U.pieces(5177) if np.hypot(*((z['lo'][k]+z['hi'][k])/2-b)[[0, 2]]) < .6]
        q = np.r_[q, far].astype(int)
        # one has lost its cloth: it stays
        new(q, 'pennant-walk' if z['count'][q].sum() > 320 else None)
    # banners of the Southern lamps
    for i in of(2278):
        q = U.pieces(i)
        t = text(q)
        new(q[np.char.endswith(t, 'Cloth flags') | np.char.endswith(t, 'Wayfinding text') | (z['count'][q] == 36) & (low(i, q) > 2) & (low(i, q) < 4)], 2433)
    # signs and signals on road lamps, a seat beside a bus stop
    for h, a, b in ((5426, 2., 3.4), (5465, 2., 7.6), (5282, 7.6, 8.2)):
        for i in of(h):
            q = U.pieces(i)
            y = low(i, q)
            new(q[(y > a) & (y < b)], None)
    for i in of(5084):
        q = U.pieces(i)
        new(q[z['hi'][q][:, 1]-U.box(i)[0][1] < .7], None)
    for i in of(3275):
        q = U.pieces(i)
        new(q[np.char.endswith(text(q), 'Garden bench')], 'garden-bench')
    for i in range(len(kind)):
        q = U.pieces(i)
        t = text(q)
        for w in ('Grass around bollard sockets', 'Yellow safety sleeves'):
            m = np.char.find(t, w[:18]) >= 0
            if m.any() and not m.all():
                new(q[m], None)
    # posts of chains
    for i in of(4773, 4775):
        q = U.pieces(i)
        q = q[z['count'][q] == 44]
        g = np.unique(np.round(((z['lo']+z['hi'])/2)[q][:, 0]/.4), return_inverse=True)[1]
        for k in range(g.max()+1):
            new(q[g == k], 'post')
    for i in of(5291):
        q = U.pieces(i)
        m = ((z['lo']+z['hi'])/2)[q]
        posts = np.flatnonzero(z['count'][q] == 119)
        near = np.hypot(m[:, None, 0]-m[posts][None, :, 0], m[:, None, 2]-m[posts][None, :, 2])
        for k in range(len(posts)):
            new(q[(near.argmin(1) == k) & (near.min(1) < .2)], 'post-2025')
        for k in q[z['count'][q] == 90]:
            new([k], 'chain-2025')
    # a basket standard with its net
    for i in of(4088):
        q = U.pieces(i)
        m = np.isin(z['sig'][q], z['sig'][U.pieces(4089)])
        new(q[m], 4089)
    # three hoops, tables end to end
    for h, parts, k in ((5318, 3, 661), (5443, 2, 2717), (5440, 2, 2717), (5114, 2, 1386), (5264, 2, 1386)):
        for i in of(h):
            q = U.pieces(i)
            m = ((z['lo']+z['hi'])/2)[q][:, [0, 2]]
            e = m-m.mean(0)
            s = e@np.linalg.eigh(e.T@e)[1][:, 1]
            o = np.argsort(s)
            for r in np.array_split(o, parts):
                new(q[r], k)
    label = np.array(label)
    n = np.bincount(unit[unit >= 0], minlength=len(label))
    print(len(kind), 'units', len(label), 'after the cuts', int((n == 0).sum()), 'empty', count)
    np.savez(WORK/'units2.npz', unit=unit, form=np.arange(len(label)))
    np.savez(WORK/'kinds2.npz', kind=np.where(n > 0, label, -1), names=np.array(list(first)), firsts=np.array(list(first.values())))
    f = np.load(WORK/'floor.npy')
    old = np.full(len(label), -1e9)
    old[:len(f)] = f
    for k in range(len(f), len(label)):                           # the ground below the thing it was cut from
        old[k] = f[U.unit[np.flatnonzero(unit == k)[0]]]
    np.save(WORK/'floor2.npy', old)


if __name__ == '__main__':
    main()
