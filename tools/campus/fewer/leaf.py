"""Leaves with fewer triangles and the same outline. A leaf is cut anew between corners that it has already, so
place, colour (dark at the stalk, light at the tip) and shading of every corner stay what they are. Of all cuts the
one is taken whose light is nearest to the old leaf, which is the cut along its fold; where even that is too far
off for the size of the leaf, the leaf stays as it was."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from see import SUNS

STEP = 8192.


def unique_rows(*cols):
    """rows of whole numbers -> number of each row among the different ones, place of the first of each"""
    k = np.lexsort(cols[::-1])
    new = np.zeros(len(k), bool)
    if len(k):
        new[0] = True
        for c in cols:
            s = c[k]
            new[1:] |= s[1:] != s[:-1]
    i = np.empty(len(k), 'i8')
    i[k] = np.cumsum(new)-1
    return i, k[new]


class Pieces:
    """the leaves and stems of one square. p steps (n,3,3), nn normals i1, c colours u4 (n,3), l piece of every triangle, sorted"""

    def __init__(self, p, nn, c, l):
        self.p, self.nn, self.c, self.l = p, nn, c, l
        self.n = int(l[-1])+1 if len(l) else 0
        self.cnt = np.bincount(l, minlength=self.n)
        self.first = np.r_[0, np.cumsum(self.cnt)]
        L, q = np.repeat(l, 3), p.reshape(-1, 3)
        N = nn.reshape(-1, 3).astype('i4')
        code = (N[:, 0]+128 << 16)+(N[:, 1]+128 << 8)+N[:, 2]+128
        g, at = unique_rows(L, q[:, 0], q[:, 1], q[:, 2])                     # places
        self.g, self.gat = g.reshape(-1, 3), at
        self.x = q[at]/STEP
        r, ra = unique_rows(g, code, c.reshape(-1).astype('i8'))              # corners: place, normal, colour
        self.r, self.rat = r.reshape(-1, 3), ra
        self.rg = g[ra]
        v = N[ra].astype('f4')
        self.rn = v/np.maximum(np.linalg.norm(v, axis=1), 1e-6)[:, None]
        w = c.reshape(-1)[ra]
        self.rc = np.stack([w >> 24, w >> 16 & 255, w >> 8 & 255], 1).astype('f4')/255
        self.rfirst = np.searchsorted(self.rg, np.arange(len(at)+1))
        t = self.x[self.g]
        f = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        self.area = np.linalg.norm(f, axis=1)/2
        self.face = f/np.maximum(2*self.area, 1e-15)[:, None]
        self.mid = t.mean(1)
        m = self.rn[self.r].mean(1)
        self.fn = m/np.maximum(np.linalg.norm(m, axis=1), 1e-6)[:, None]
        self.fc = self.rc[self.r].mean(1)
        self.whole = np.bincount(l, self.area, self.n)
        self.places = np.bincount(l[self.gat//3], minlength=self.n)
        # border: edges that not exactly two triangles of the piece share
        a = np.concatenate([self.g[:, [0, 1]], self.g[:, [1, 2]], self.g[:, [2, 0]]])
        k = np.minimum(a[:, 0], a[:, 1]) << 32 | np.maximum(a[:, 0], a[:, 1])
        _, i, m = np.unique(k, return_inverse=True, return_counts=True)
        self.edge, self.border = a, m[i] != 2
        self.open = np.bincount(np.tile(l, 3), self.border, self.n).astype(int)

    def outlines(self, on):
        """pieces with one closed border of 3 to 16 corners: {corners: (pieces, places in order)}"""
        L = np.tile(self.l, 3)
        b = self.border & on[L]
        a, la = self.edge[b], L[b]
        o = np.argsort(la, kind='stable')
        a, la = a[o], la[o]
        out = {}
        if not len(la):
            return out
        s = np.flatnonzero(np.r_[True, la[1:] != la[:-1]])
        m = np.diff(np.r_[s, len(la)])
        for q in np.unique(m):
            if q < 3 or q > 16:
                continue
            r = s[m == q][:, None]+np.arange(q)
            A, B = a[r][:, :, 0], a[r][:, :, 1]
            cur, order, ok, i = np.zeros(len(r), int), [], np.ones(len(r), bool), np.arange(len(r))
            for _ in range(q):
                order.append(cur)
                nxt = A == B[i, cur][:, None]
                ok &= nxt.sum(1) == 1
                cur = nxt.argmax(1)
            order = np.stack(order, 1)
            ok &= (np.sort(order, 1) == np.arange(q)).all(1) & (cur == 0)
            if ok.any():
                out[int(q)] = la[r[ok, 0]], A[i[:, None], order][ok]
        return out


@lru_cache(None)
def cuts(i, j):
    """all ways to cut the outline i..j into triangles"""
    if j-i < 2:
        return [()]
    return [((i, k, j),)+x+y for k in range(i+1, j) for x in cuts(i, k) for y in cuts(k, j)]


def ends(X):
    """the two corners farthest from one another; X (m,k,3)"""
    m, k = X.shape[:2]
    d = np.linalg.norm(X[:, :, None]-X[:, None], axis=3).reshape(m, -1)
    a = d.argmax(1)
    return a//k, a % k, d.max(1)


def drop(P, num, V, tol, most):
    """outline corners that lie nearer than tol to the line between their neighbours go, the least important first, the two
    ends stay; no more than the share `most` of the area may go. {corners left: (index into num, V)}"""
    X = P.x[V]
    m, k = V.shape
    a, b, long = ends(X)
    r = np.arange(m)
    turn = (a[:, None]+np.arange(k)) % k                                    # begins at one end
    V, X = V[r[:, None], turn], X[r[:, None], turn]
    end = np.zeros((m, k), bool)
    end[:, 0] = True
    end[r, (b-a) % k] = True
    lost, live, out = np.zeros(m), r, {}
    while len(live):
        n = V.shape[1]
        if n <= 3:
            out[n] = live, V
            break
        u, v = np.roll(X, 1, 1), np.roll(X, -1, 1)
        w = np.linalg.norm(np.cross(X-u, v-u), axis=2)
        h = w/np.maximum(np.linalg.norm(v-u, axis=2), 1e-9)
        h[end] = 9
        z = h.argmin(1)
        i = np.arange(len(live))
        go = (h[i, z] < tol[live]) & (lost[live]+w[i, z]/2 < most[live]*P.whole[num[live]])
        if (~go).any():
            out[n] = live[~go], V[~go]
        lost[live] += w[i, z]/2
        keep = np.ones((len(live), n), bool)
        keep[i, z] = False
        keep, live = keep[go], live[go]
        V, X, end = V[go][keep].reshape(-1, n-1), X[go][keep].reshape(-1, n-1, 3), end[go][keep].reshape(-1, n-1)
    return out, long


def strip(X):
    """one cut of a long outline from end to end, always over the shorter way: (m, k-2, 3) corner numbers"""
    m, k = X.shape[:2]
    e = np.linalg.norm(X-X[:, :1], axis=2).argmax(1)
    out = np.zeros((m, k-2, 3), int)
    i, j = np.full(m, 1), np.full(m, k-1)                                   # next corner on each side
    lo, hi = np.zeros(m, int), np.zeros(m, int)                             # corners reached (0 is k as well)
    r = np.arange(m)
    for t in range(k-2):
        left = i < e
        right = j > e
        d1 = np.linalg.norm(X[r, np.minimum(i, k-1)]-X[r, np.where(hi == 0, 0, hi)], axis=1)
        d2 = np.linalg.norm(X[r, np.maximum(j, 0)]-X[r, lo], axis=1)
        if t == 0:                                                          # the first triangle: the end and its two neighbours
            tri = np.stack([np.zeros(m, int), i, j], 1)
            lo, hi, i, j = i.copy(), j.copy(), i+1, j-1
            out[:, t] = tri
            continue
        a = np.where(left & right, d1 <= d2, left | ~right)
        a &= i <= e
        a |= j < e
        tri = np.where(a[:, None], np.stack([lo, i, hi], 1), np.stack([lo, j, hi], 1))
        out[:, t] = tri
        lo, i = np.where(a, i, lo), np.where(a, i+1, i)
        hi, j = np.where(a, hi, j), np.where(a, j, j-1)
    return out


def shade(x):
    """how light a leaf is in the picture when x is the cosine to the sun; as in compare.py"""
    c = .15*(.14+2.6*np.maximum(x, 0))
    return (c/(c+.6)*1.35)**(1/2.2)


def judge(P, num, V, tri):
    """how far a cut is from the old leaf. num pieces, V (m,k) places of the outline, tri (m,t,3) into it.
    Gives error (m), the corner records (m,t,3), the largest new triangle, the old triangle that each new one covers most, how far the surface moves (m), the share of the leaf that gets another light, and how much its surface turns (radians)"""
    m, T = len(num), tri.shape[1]
    F = int(P.cnt[num].max())
    f = P.first[num][:, None]+np.arange(F)
    on = np.arange(F) < P.cnt[num][:, None]
    f = np.where(on, f, P.first[num][:, None])
    w = np.where(on, P.area[f], 0)
    # plane of the leaf
    N = (P.face[f]*w[:, :, None]).sum(1)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    e = np.where(np.abs(N[:, :1]) < .7, [[1., 0, 0]], [[0, 1., 0]])
    U = np.cross(N, e)
    U /= np.linalg.norm(U, axis=1)[:, None]
    W = np.cross(N, U)
    o = P.x[V[:, 0]]
    flat = lambda x: np.stack([((x-o[:, None])*U[:, None]).sum(2), ((x-o[:, None])*W[:, None]).sum(2)], 2)
    g = np.take_along_axis(V, tri.reshape(m, -1), 1)                         # places of the new triangles
    c = flat(P.x[g]).reshape(m, T, 3, 2)
    q = flat(P.mid[f])                                                      # (m,F,2)
    a, b, d = c[:, :, 0], c[:, :, 1], c[:, :, 2]
    ab, ad = b-a, d-a
    det = ab[..., 0]*ad[..., 1]-ab[..., 1]*ad[..., 0]
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    s = q[:, :, None]-a[:, None]
    u = (s[..., 0]*ad[:, None, :, 1]-s[..., 1]*ad[:, None, :, 0])/det[:, None]
    v = (s[..., 1]*ab[:, None, :, 0]-s[..., 0]*ab[:, None, :, 1])/det[:, None]
    bar = np.stack([1-u-v, u, v], 3)                                        # (m,F,T,3)
    of = bar.min(3).argmax(2)                                               # new triangle under every old one
    r = np.arange(m)[:, None]
    bar = np.clip(bar[r, np.arange(F)[None], of], 0, 1)
    bar /= bar.sum(2, keepdims=True)
    # normal of what every new triangle covers
    cov = (of[:, :, None] == np.arange(T)) * w[:, :, None]
    want = np.einsum('mft,mfk->mtk', cov, P.fn[f])
    none = np.linalg.norm(want, axis=2) < 1e-9
    own = np.cross(P.x[g.reshape(m, T, 3)][:, :, 1]-P.x[g.reshape(m, T, 3)][:, :, 0], P.x[g.reshape(m, T, 3)][:, :, 2]-P.x[g.reshape(m, T, 3)][:, :, 0])
    side = np.sign((np.einsum('mfk,mf->mk', P.fn[f], w)*N).sum(1))[:, None, None]
    size = np.linalg.norm(own, axis=2)/2
    want = np.where(none[:, :, None], own*np.where(side == 0, 1, side), want)
    want /= np.maximum(np.linalg.norm(want, axis=2), 1e-12)[:, :, None]
    # the record of each corner that fits best
    R = int((P.rfirst[g+1]-P.rfirst[g]).max())
    rec = P.rfirst[g][:, :, None]+np.arange(R)
    good = rec < P.rfirst[g+1][:, :, None]
    rec = np.where(good, rec, P.rfirst[g][:, :, None])                       # (m,3T,R)
    fit = np.where(good, (P.rn[rec]*np.repeat(want, 3, 1)[:, :, None]).sum(3), -9)
    rec = np.take_along_axis(rec, fit.argmax(2)[:, :, None], 2)[:, :, 0].reshape(m, T, 3)
    x, y = rec[r, of], bar[:, :, :, None]
    n = (P.rn[x]*y).sum(2)
    n /= np.maximum(np.linalg.norm(n, axis=2), 1e-6)[:, :, None]
    col = (P.rc[x]*y).sum(2)
    A = np.maximum(w.sum(1), 1e-12)
    turn = np.linalg.norm(n-P.fn[f], axis=2)
    E = (turn*w).sum(1)/A
    # share of the leaf that gets clearly lighter or darker, for the sun and the side where that is most
    bent = np.zeros(m)
    for s_ in SUNS:
        x, y = (n*s_).sum(2), (P.fn[f]*s_).sum(2)
        for t_ in (1, -1):
            bent = np.maximum(bent, ((np.abs(shade(t_*x)-shade(t_*y)) > .08)*w).sum(1)/A)
    K = (np.abs(col-P.fc[f]).mean(2)*w).sum(1)/A
    # how far the leaf sinks or rises in the middle of an old triangle
    pn = own/np.maximum(np.linalg.norm(own, axis=2), 1e-12)[:, :, None]
    base = P.x[g.reshape(m, T, 3)[:, :, 0]]
    sink = (np.abs(((P.mid[f]-base[r, of])*pn[r, of]).sum(2))*(w > 0)).max(1)
    # and how much its surface turns: seen along the leaves of a hedge this decides between the light upper and the dark lower side
    old = P.face[f]
    tilt = (np.minimum(np.linalg.norm(pn[r, of]-old, axis=2), np.linalg.norm(pn[r, of]+old, axis=2))*w).sum(1)/A
    # triangles turned over or folded back
    turned = ((own*N[:, None]).sum(2) < -.02*2*size).any(1) | (size < 1e-10).any(1)
    # a leaf must not get larger than it was
    more = size.sum(1)/A-1
    return np.where(turned, 9, E+2*K+np.maximum(np.abs(more)-.04, 0)), rec, size.max(1), f[r, cov.argmax(1)], sink, bent, tilt


def allowed(long, fold=1.):
    """how much the light on a leaf may change (mean turn of its normal, radians) by its length: a leaf of 8 cm fills fifty
    dots of a phone at 1.5 m, there one sees its fold"""
    return fold*np.interp(long, [.02, .04, .08, .16], [.45, .30, .15, .10])


def fewer(P, on, edge=.0012, fold=1., area=.06, sink=.003, bend=.05, tilt=.1, big=None, coarse=None):
    """leaves of the pieces `on` cut anew. edge: how far the outline may move (m), sink: the surface, bend: which share of a leaf of 8 cm
    and more may get visibly lighter or darker, tilt: how much its surface may turn (radians); big: pieces whose new triangles must stay
    below 74 cm2 (the page takes larger ones in the colour of a hedge for its body); coarse: pieces nobody sees that only
    give shade. Gives (piece numbers, triangles of each, corner records (n,3), old triangle covered most) and why the others stayed"""
    per = lambda v, num: v[num] if isinstance(v, np.ndarray) else np.full(len(num), v)
    I, C, Rr, Src, why = [], [], [], [], {}
    for k, (num, V) in P.outlines(on).items():
        for a in range(0, len(num), 60000):
            nu, v = num[a:a+60000], V[a:a+60000]
            e, fo = per(edge, nu), per(fold, nu)
            ar, si, be, ti = per(area, nu), per(sink, nu), per(bend, nu), per(tilt, nu)
            long = ends(P.x[v])[2]
            if coarse is not None:
                e, fo, ar = np.where(coarse[nu], .1*long, e), np.where(coarse[nu], 9, fo), np.where(coarse[nu], .4, ar)
            e = np.minimum(e, .06*long) if coarse is None else np.where(coarse[nu], e, np.minimum(e, .06*long))
            loose = coarse[nu] if coarse is not None else np.zeros(len(nu), bool)
            left, long = drop(P, nu, v, e, ar)
            for q, (i, w) in left.items():
                gain = P.cnt[nu[i]] > q-2
                i, w = i[gain], w[gain]
                if not len(i):
                    continue
                m = nu[i]
                best, rec, top, src = np.full(len(i), np.inf), np.zeros((len(i), q-2, 3), 'i8'), np.zeros(len(i)), np.zeros((len(i), q-2), int)
                ways = [np.broadcast_to(np.array(f), (len(i), q-2, 3)) for f in cuts(0, q-1)] if q <= 7 else [strip(P.x[w])]
                for tri in ways:
                    E, r, s, o, h, t, g = judge(P, m, w, tri)
                    E = np.where(((h > si[i]) | (t > np.interp(long[i], [.03, .08], [1, 0])+be[i]) | (g > np.interp(long[i], [.03, .08], [.4, 0])+ti[i])) & (E < 9) & ~loose[i], 8, E)
                    z = E < best
                    best[z], rec[z], top[z], src[z] = E[z], r[z], s[z], o[z]
                ok = best < allowed(long[i], fo[i])
                if big is not None:
                    ok &= ~(big[m] & (top > .0074))
                why[k, q] = why.get((k, q), np.zeros(2, int))+[ok.sum(), (~ok).sum()]
                I.append(m[ok])
                C.append(np.full(int(ok.sum()), q-2))
                Rr.append(rec[ok].reshape(-1, 3))
                Src.append(src[ok].reshape(-1))
    if not I:
        return np.zeros(0, int), np.zeros(0, int), np.zeros((0, 3), 'i8'), np.zeros(0, int), why
    return np.concatenate(I), np.concatenate(C), np.concatenate(Rr), np.concatenate(Src), why
