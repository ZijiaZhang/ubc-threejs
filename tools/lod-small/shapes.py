"""Step 3: measures of every piece that do not change with place and turn, and classes of equal pieces.

<work>/pieces.npz: id (sorted), first/count into order (triangles by piece), object, tris, area, lo, hi, mid (centre of the
surface), sig (class), sunk (metres the piece was let into the ground after the inventory was made)."""
import time
from live import *
import numpy as np
from joins import corners, table

# numbers: triangles, surface, height, reach around the vertical axis, spread up, edges, finish
TOL = np.array([.0, .012, .004, .003, .003, .008, 0.])


def measures(v, k, n, tag):
    """v (t,3,3) f8, k piece of the triangle, n pieces"""
    a, b, c = v[:, 0], v[:, 1], v[:, 2]
    x = np.cross(b-a, c-a)
    A = np.linalg.norm(x, axis=1)/2
    s = np.maximum(np.bincount(k, A, n), 1e-12)
    g = (a+b+c)/3
    mid = np.stack([np.bincount(k, A*g[:, i], n)/s for i in range(3)], 1)
    q = v-mid[k][:, None]
    # second moments of the triangles, exact: (sum of corners)^2 + sum of corners^2, over 12
    S = q.sum(1)
    m2 = (S*S+(q*q).sum(1))/12
    round_ = np.sqrt(np.bincount(k, A*(m2[:, 0]+m2[:, 2]), n)/s)
    up = np.sqrt(np.bincount(k, A*m2[:, 1], n)/s)
    e = sum(np.linalg.norm(v[:, i]-v[:, (i+1) % 3], axis=1) for i in range(3))
    lo, hi = np.full((n, 3), 1e9), np.full((n, 3), -1e9)
    for i in range(3):
        np.minimum.at(lo[:, i], k, v[:, :, i].min(1)), np.maximum.at(hi[:, i], k, v[:, :, i].max(1))
    t = np.zeros(n, int)
    t[k] = tag
    cnt = np.bincount(k, minlength=n)
    return cnt, s, mid, lo, hi, np.stack([np.log(s), hi[:, 1]-lo[:, 1], round_, up, np.log(np.maximum(np.bincount(k, e, n), 1e-9))], 1), t


def classes(cnt, f, tag):
    """equal pieces: same number of triangles and finish class, measures within TOL of the first of the class"""
    out, m = np.full(len(cnt), -1), 0
    key = cnt.astype('i8')*256+tag
    order = np.lexsort((f[:, 0], key))
    tol = TOL[1:6]
    cut = np.flatnonzero(np.diff(key[order]))+1
    for g in np.split(order, cut):
        left = g
        while len(left):
            d = np.abs(f[left]-f[left[len(left)//2]])
            near = (d <= tol).all(1)
            out[left[near]] = m
            m += 1
            left = left[~near]
    return out, m


def main():
    t0 = time.time()
    d, v = table(), corners()
    piece = np.load(WORK/'piece.npy')
    rgba = np.fromfile(WORK/'small.u8', 'u1').reshape(-1, 4)
    ids, k = np.unique(piece, return_inverse=True)
    k = k.ravel()
    n = len(ids)
    order = np.argsort(k, kind='stable')
    o = v[order[np.searchsorted(k[order], k)]][:, 0].astype('f8')           # first corner of the piece: small numbers
    cnt, area, mid, lo, hi, f, tag = measures(v.astype('f8')-o[:, None], k, n, rgba[:, 3])
    first = np.r_[0, np.cumsum(cnt)[:-1]]
    base = v[order[first]][:, 0].astype('f8')
    mid, lo, hi = mid+base, lo+base, hi+base
    obj = d['object'][order[first]]
    z = np.load(INV/'w/pieces.npz')
    old = ids < 10_000_000
    sunk = np.zeros(n)
    sunk[old] = z['hi'][ids[old], 1]-hi[old, 1]
    A = np.load(WORK/'area.npy')
    col = np.stack([np.bincount(k, A*(rgba[:, i]/255.)**2.2, n)/area for i in range(3)], 1)
    sig, m = classes(cnt, f, tag)
    np.savez(WORK/'pieces.npz', id=ids, first=first, count=cnt, order=order, object=obj, area=area, lo=lo, hi=hi, mid=mid, f=f, tag=tag, colour=col, sig=sig, sunk=sunk)
    print(n, 'pieces', m, 'classes', 'let into the ground', int((sunk > 4).sum()), round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
