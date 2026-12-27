"""The timber planters: boards with rounded edges become boards of at most 44 triangles, screws a cap of 22.
Every new triangle uses corners the board has already, in one and the same tile and in one and the same baked light
picture, so its light stays. A board for which that is not possible stays as it was."""
import numpy as np
from scipy.spatial import ConvexHull


def axes(f, a):
    """directions of the flat faces, the largest first"""
    _, i = np.unique(np.rint(f*50), axis=0, return_inverse=True)
    i = i.ravel()
    w = np.bincount(i, a)
    u = np.stack([np.bincount(i, f[:, k]*a) for k in range(3)], 1)/np.maximum(w, 1e-12)[:, None]
    u /= np.maximum(np.linalg.norm(u, axis=1), 1e-9)[:, None]
    ax = []
    for j in np.argsort(-w):
        if all(abs(u[j]@x) < .08 for x in ax):
            ax.append(u[j])
        if len(ax) == 3:
            return np.array(ax)
    return None


def hull(q):
    try:
        h = ConvexHull(q-q.mean(0), qhull_options='QJ')
    except Exception:
        return None
    f = h.simplices.copy()
    x = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])
    w = (x*h.equations[:, :3]).sum(1) < 0
    f[w] = f[w][:, ::-1]
    return f


def board(t, n):
    """t (m,3,3) triangles in metres, n their corner normals. Places (k,3,3) and normals of the new triangles, face (0-5, -1: edge)"""
    p, N = t.reshape(-1, 3), n.reshape(-1, 3)
    f = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    a = np.linalg.norm(f, axis=1)
    f = f/np.maximum(a, 1e-12)[:, None]
    ax = axes(f, a)
    if ax is None:
        return None
    L, M, pick = (p-(p.min(0)+p.max(0))/2)@ax.T, N@ax.T, []
    along, corner = f@ax.T, np.repeat(np.arange(len(t)), 3)
    for k in range(3):
        for s in (-1, 1):
            # the large triangles of this face; the soil in a bed may lie a little askew
            flat = (along[:, k]*s > .985)
            if not flat.any():
                return None
            flat &= a > .15*a[flat].max()
            z = np.flatnonzero(flat[corner])
            b, d = [x for x in range(3) if x != k]
            four = [z[(L[z, b]*sb+L[z, d]*sd).argmax()] for sb in (-1, 1) for sd in (-1, 1)]
            if min(np.linalg.norm(p[four[x]]-p[four[y]]) for x in range(4) for y in range(x)) < 1e-4:
                return None
            pick += four
    q = p[np.array(pick)]
    f = hull(q)
    if f is None:
        return None
    x = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])
    a = np.linalg.norm(x, axis=1)
    f, x = f[a > 1e-9], x[a > 1e-9]/a[a > 1e-9][:, None]
    face = np.full(len(f), -1)
    for k in range(3):
        for j, s in enumerate((-1, 1)):
            z = np.flatnonzero((x@ax[k])*s > .985)
            own = np.arange(4)+4*(2*k+j)
            if len(z):
                f[z] = own[np.linalg.norm(q[f[z]][:, :, None]-q[own], axis=3).argmin(2)]
                face[z] = 2*k+j
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])
    normal = np.repeat([ax[k]*s for k in range(3) for s in (-1, 1)], 4, 0)
    # the same body as before?
    new, mid = q[f[ok]], (p.min(0)+p.max(0))/2
    size = lambda t: (np.einsum('ij,ij->i', t[:, 0]-mid, np.cross(t[:, 1]-mid, t[:, 2]-mid)).sum()/6, np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1).sum()/2)
    (v0, a0), (v1, a1) = size(t), size(new)
    if abs(v1-v0) > .02*abs(v0)+2e-6 or abs(a1-a0) > .03*a0:
        return None
    return new, normal[f[ok]], face[ok]


def rod(t, n):
    """a straight round wire or post: six sides up to 15 mm, else twelve"""
    p, N = t.reshape(-1, 3), n.reshape(-1, 3)
    c = (p.min(0)+p.max(0))/2
    x = np.linalg.svd(p-p.mean(0), full_matrices=False)[2][0]
    h = (p-c)@x
    R = p-c-h[:, None]*x
    r = np.linalg.norm(R, axis=1)
    half, wide = h.max(), np.quantile(r, .9)
    if half < 4*wide:
        return None
    side = np.abs(N@x) < .3
    if side.sum() < 12:
        return None
    # round, straight, and all its corners on one cylinder or cone
    q = np.polyfit(h[side], r[side], 1)
    if np.abs(r[side]-np.polyval(q, h[side])).max() > .12*wide+.0006:
        return None
    k = 6 if wide < .0075 else 12
    e = np.cross(x, [0, 1, 0] if abs(x[1]) < .9 else [1, 0, 0])
    e /= np.linalg.norm(e)
    A = np.arange(k)*2*np.pi/k
    D = np.cos(A)[:, None]*e+np.sin(A)[:, None]*np.cross(x, e)
    ring = []
    for s in (-1, 1):
        z = np.flatnonzero(side & (h*s > half-.2*wide-.001))
        if len(z) < k:
            return None
        q = z[(R[z]@D.T).argmax(0)]
        if len(np.unique(np.rint(p[q]*1e5), axis=0)) < k:
            return None
        ring.append(p[q])
    a, b = ring
    j = np.roll(np.arange(k), -1)
    new = np.concatenate([np.stack([a, b, b[j]], 1), np.stack([a, b[j], a[j]], 1),
                          np.stack([np.repeat(a[:1], k-2, 0), a[1:-1], a[2:]], 1), np.stack([np.repeat(b[:1], k-2, 0), b[1:-1], b[2:]], 1)])
    m = np.cross(new[:, 1]-new[:, 0], new[:, 2]-new[:, 0])
    out = np.concatenate([(D+D[j])/2]*2+[np.repeat(-x[None], k-2, 0), np.repeat(x[None], k-2, 0)])
    w = (m*out).sum(1) < 0
    new[w] = new[w][:, ::-1]
    round_ = np.concatenate([np.stack([D, D, D[j]], 1), np.stack([D, D[j], D[j]], 1), np.repeat(out[2*k:][:, None], 3, 1)])
    round_[w] = round_[w][:, ::-1]
    return new, round_, np.full(len(new), -1)


def screw(t, n, sides=8):
    """caps of a screw: list of (places, normals, middle of the cap, direction)"""
    p, N = t.reshape(-1, 3), n.reshape(-1, 3)
    f = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    a = np.linalg.norm(f, axis=1)
    f = f/np.maximum(a, 1e-12)[:, None]
    u, i = np.unique(np.rint(f*40), axis=0, return_inverse=True)
    x = u[np.bincount(i.ravel(), a).argmax()]
    x = x/np.linalg.norm(x)
    c = (p.min(0)+p.max(0))/2
    h = (p-c)@x
    R = p-c-h[:, None]*x
    e = np.cross(x, [0, 1, 0] if abs(x[1]) < .9 else [1, 0, 0])
    e /= np.linalg.norm(e)
    g, nr, out = np.cross(x, e), N@x, []
    A = np.arange(sides)*2*np.pi/sides
    D = np.cos(A)[:, None]*e+np.sin(A)[:, None]*g
    for s in (-1, 1):
        cap = np.flatnonzero((h*s > (h*s).max()-.0004) & (nr*s > .8))
        side = np.flatnonzero((np.abs(nr) < .35) & (h*s > 0))
        if len(cap) < 3 or len(side) < 3:
            continue
        ci = cap[(R[cap]@D.T).argmax(0)]
        sm = side[h[side]*s >= (h[side]*s).max()-.0006]
        si = sm[(R[sm]@D.T).argmax(0)]
        T = np.array([(ci[0], ci[i], ci[i+1]) for i in range(1, sides-1)] +
                     [z for i in range(sides) for z in ((si[i], si[(i+1) % sides], ci[(i+1) % sides]), (si[i], ci[(i+1) % sides], ci[i]))])
        m = np.cross(p[T[:, 1]]-p[T[:, 0]], p[T[:, 2]]-p[T[:, 0]])
        ok = np.linalg.norm(m, axis=1) > 1e-10
        T, m = T[ok], m[ok]
        w = (m*(p[T].mean(1)-(c+x*s*(h*s).max()*.3))).sum(1) < 0
        T[w] = T[w][:, ::-1]
        out.append((p[T], N[T], c+x*s*(h*s).max(), x*s))
    return out


class Boards:
    """gives the new triangles of one board their corners"""

    def __init__(self, light, tiles):
        self.light, self.ids = light, [t.rsplit('/', 1)[1][:-4] for t in tiles]

    def corners(self, want, normal, flat, p, n, tile, v, alone):
        """want (k,3,3) places and normal of the new triangles, flat (k): part of a flat face; the old board p, n (m,3,3), tile (m),
        v (m,3), alone (m,3): no other board uses this corner. Gives for every new triangle its file, corners and the old
        triangle it stands for, and the corners that move: file, corner, place, normal. None: not possible.

        A flat face takes corners that lie there already. A triangle of the rounded edge takes the place of an old one beside
        it, with its corners and therefore its light; only their places change."""
        uv, seam = np.full((*v.shape, 2), -1.), np.zeros(v.shape, bool)
        for q in np.unique(tile):
            L = self.light.tile(self.ids[q])
            if L:
                s = tile == q
                uv[s], seam[s] = L[0][v[s]], L[1][v[s]]
        lit = uv[:, :, 0] >= 0
        # an old triangle that runs across several light pictures is no good example
        e = np.linalg.norm(uv-np.roll(uv, 1, 1), axis=2).max(1)/4
        good = (lit.all(1) | ~lit.any(1)) & ~seam.any(1) & (~lit.all(1) | (e < 3+100*np.linalg.norm(p-np.roll(p, 1, 1), axis=2).max(1)))
        bright = lit.all(1).any()
        fn = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
        fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
        wn = np.cross(want[:, 1]-want[:, 0], want[:, 2]-want[:, 0])
        wn /= np.maximum(np.linalg.norm(wn, axis=1), 1e-12)[:, None]
        mid = p.mean(1)
        at, out, src, held, moved = np.full(len(want), -1), np.full((len(want), 3), -1), np.full(len(want), -1), {}, {}
        ft, fc = np.repeat(tile, 3), v.reshape(-1)
        fp, fnn, fuv = p.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2)/4.
        ok_ = (np.repeat(good, 3) & (np.repeat(lit.all(1), 3) | (not bright)))
        for k in np.argsort(~flat, kind='stable'):
            done = False
            if flat[k]:
                d = [np.flatnonzero(ok_ & (np.abs(fp-want[k, j]).max(1) < 2e-4) & ((fnn*normal[k, j]).sum(1) > .9)) for j in range(3)]
                d = [x[np.unique(ft[x]*2**32+fc[x], return_index=True)[1]] for x in d]
                best = None
                if all(len(x) for x in d):
                    A, B, C = (x.ravel() for x in np.meshgrid(*d, indexing='ij'))
                    s = (ft[A] == ft[B]) & (ft[A] == ft[C])
                    A, B, C = A[s], B[s], C[s]
                    if len(A):
                        l = np.stack([np.linalg.norm(fuv[x]-fuv[y], axis=1) for x, y in ((A, B), (B, C), (C, A))], 1)
                        r = np.linalg.norm(want[k]-np.roll(want[k], -1, 0), axis=1)
                        # as many texels to a metre along all three sides, or it would run across several pictures
                        e = np.abs(l-r*(l.sum(1)/r.sum())[:, None]).max(1)-.1*l.max(1) if bright else np.zeros(len(A))
                        z = np.flatnonzero(e < 1.5)
                        if len(z):
                            z = z[np.lexsort((-(fnn[A[z]]+fnn[B[z]]+fnn[C[z]])@wn[k], ft[A[z]]*0))[0]]
                            best = [A[z], B[z], C[z]]
                if best is not None and not any((ft[best[0]], fc[x]) in moved for x in best):
                    at[k], out[k], done = ft[best[0]], fc[best], True
                    same = np.flatnonzero((fn@wn[k] > .98) & good)
                    src[k] = same[np.linalg.norm(mid[same]-want[k].mean(0), axis=1).argmin()] if len(same) else best[0]//3
                    for x in best:
                        held[ft[x], fc[x]] = None
            if not done:
                c = np.linalg.norm(mid-want[k].mean(0), axis=1)+.03*(1-fn@wn[k])
                c[~good | (lit.all(1) != bright)] = 9e9
                for i in np.argsort(c)[:60]:
                    if c[i] > 1e9:
                        break
                    turn = [np.roll(want[k], -j, 0) for j in range(3)]
                    j = int(np.argmin([np.linalg.norm(p[i]-w, axis=1).sum() for w in turn]))
                    w, m = turn[j], np.roll(normal[k], -j, 0)
                    ks = [(tile[i], v[i, q]) for q in range(3)]
                    if len(set(ks)) < 3:
                        continue
                    fits = True
                    for q in range(3):
                        here = np.abs(p[i, q]-w[q]).max() < 2e-4 and n[i, q]@m[q] > .98
                        if here and ks[q] not in moved:
                            continue
                        if ks[q] in held or not alone[i, q]:
                            fits = False
                        elif ks[q] in moved and (np.abs(moved[ks[q]][0]-w[q]).max() > 2e-4 or moved[ks[q]][1]@m[q] < .98):
                            fits = False
                    if not fits:
                        continue
                    for q in range(3):
                        here = np.abs(p[i, q]-w[q]).max() < 2e-4 and n[i, q]@m[q] > .98
                        if here and ks[q] not in moved:
                            held[ks[q]] = None
                        else:
                            moved.setdefault(ks[q], (w[q], m[q]))
                    at[k], out[k], src[k], done = tile[i], v[i], i, True
                    break
            if not done:
                return None
        return at, out, src, moved
