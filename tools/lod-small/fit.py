"""Lays one thing over another: turn about the upright axis, shift, and if asked for a small scale along its own three
axes; tells how much of each surface lies within 1 cm of the other."""
import numpy as np
from scipy.spatial import cKDTree
from joins import cover

NEAR = .01


def turn(a):
    """matrix M so that p@M.T is p turned by a (radians, counter-clockwise seen from above; x east, z south)"""
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def closest(p, t):
    """distance of points p (n,3) to triangles t (n,3,3), one each"""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    ab, ac, ap = b-a, c-a, p-a
    dot = lambda u, v: (u*v).sum(1)
    d1, d2, d3, d4, d5 = dot(ab, ap), dot(ac, ap), dot(ab, ab), dot(ab, ac), dot(ac, ac)
    det = d3*d5-d4*d4
    ok = det > 1e-16
    v = np.where(ok, (d5*d1-d4*d2)/np.where(ok, det, 1), -1)
    w = np.where(ok, (d3*d2-d4*d1)/np.where(ok, det, 1), -1)
    inside = (v >= 0) & (w >= 0) & (v+w <= 1)
    q = a+v[:, None]*ab+w[:, None]*ac
    best = np.where(inside, np.linalg.norm(p-q, axis=1), np.inf)
    for u, e in ((a, ab), (a, ac), (b, c-b)):
        s = np.clip(dot(p-u, e)/np.maximum(dot(e, e), 1e-16), 0, 1)
        best = np.minimum(best, np.linalg.norm(p-u-s[:, None]*e, axis=1))
    return best


class Thing:
    """triangles of one thing, moved to the middle of its surface"""

    def __init__(self, t, colour=None, floor=-1e9, many=1500, seed=1):
        t = np.asarray(t, 'f8')
        self.box = t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)
        x = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        A = np.linalg.norm(x, axis=1)/2
        m = A > 1e-9
        t, x, A = t[m], x[m], A[m]
        self.colour = None if colour is None else np.asarray(colour)[m]
        self.area = A.sum()
        g = t.mean(1)
        self.mid = (g*A[:, None]).sum(0)/self.area
        self.t = t-self.mid
        q = self.t
        S = q.sum(1)
        w = A/12/self.area
        xx, zz, xz = ((w*(S[:, i]*S[:, j]+(q[:, :, i]*q[:, :, j]).sum(1))).sum() for i, j in ((0, 0), (2, 2), (0, 2)))
        self.angle = .5*np.arctan2(-2*xz, xx-zz)                  # of the long side, counter-clockwise
        self.axis = self.angle                                    # along which it may be made longer
        r = np.hypot(xx-zz, 2*xz)
        self.long, self.short = (xx+zz+r)/2, (xx+zz-r)/2
        self.up = (w*(S[:, 1]**2+(q[:, :, 1]**2).sum(1))).sum()
        self.high = self.box[1][1]-self.box[0][1]
        # samples: along the triangles by surface, the same ones every time
        c = np.cumsum(A)
        rng = np.random.default_rng(seed)
        k = np.minimum(np.searchsorted(c, (np.arange(many)+rng.random(many))/many*c[-1]), len(A)-1)
        u, v = rng.random(many), rng.random(many)
        f = u+v > 1
        u, v = np.where(f, 1-u, u), np.where(f, 1-v, v)
        self.p = q[k, 0]+u[:, None]*(q[k, 1]-q[k, 0])+v[:, None]*(q[k, 2]-q[k, 0])
        self.k = k
        self.floor = floor
        self.over = self.p[:, 1]+self.mid[1] > floor
        if self.over.mean() < .3:                                 # a cover in the ground
            self.floor, self.over = -1e9, np.ones(many, bool)
        self._tree = self._few = None

    def few(self):
        """some points only, for the first look"""
        if self._few is None:
            P, I = self.p, self.k
            self._few = cKDTree(P), I, x_normals(self.t)
        return self._few

    def tree(self):
        if self._tree is None:
            step = float(np.clip(np.sqrt(self.area/25000), .008, .05))
            P, I = cover(self.t, step)
            self._tree = cKDTree(P), I, x_normals(self.t)
        return self._tree

    def off(self, p, k=5):
        """distance of points to the surface, number of the nearest triangle"""
        tree, I, _ = self.tree()
        _, j = tree.query(p, k=k)
        i = I[j]
        d = np.stack([closest(p, self.t[i[:, q]]) for q in range(k)], 1)
        b = d.argmin(1)
        r = np.arange(len(p))
        return d[r, b], i[r, b]


def x_normals(t):
    x = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    return x/np.maximum(np.linalg.norm(x, axis=1), 1e-12)[:, None]


def icp(tree, p, a, s, rounds, keep=.8):
    """better turn and shift of points p (own frame) into the frame of the tree"""
    tree, I, N = tree
    for _ in range(rounds):
        q = p@turn(a).T+s
        d, j = tree.query(q, distance_upper_bound=.4)
        m = d <= np.partition(d, int(keep*len(d)))[int(keep*len(d))]
        m &= d < .4
        if m.sum() < 8:
            break
        n, c = N[I[j[m]]], tree.data[j[m]]
        q = q[m]
        r = ((c-q)*n).sum(1)
        # small turn da: dx = z da, dz = -x da
        J = np.c_[n[:, 0]*q[:, 2]-n[:, 2]*q[:, 0], n]
        H = J.T@J+np.diag([1e-6, 1e-4, 1e-4, 1e-4])*len(q)
        x = np.linalg.solve(H, J.T@r)
        x[0] = np.clip(x[0], -.3, .3)
        M = turn(x[0])
        a, s = a+x[0], s@M.T+x[1:]
        if np.abs(x).max() < 1e-5:
            break
    return a, s


def lay(E, U, scale=False, turns=(), give_up=None, wide=.15):
    """how U comes to lie on E: dict a, s (E = U turned by a, plus s, in the frames of the middles), scale (3), both covers"""
    base = E.angle-U.angle
    A = [base, base+np.pi]
    if E.short > .55*E.long or U.short > .55*U.long:
        A += [base+q*np.pi/4 for q in (1, 2, 3, 5, 6, 7)]
    A += list(turns)
    few = U.p[::7]
    best = None
    for a in A:
        a, s = icp(E.few(), few, a, np.zeros(3), 8)
        d, _ = E.few()[0].query(few@turn(a).T+s, distance_upper_bound=.1)
        c = np.minimum(d, .1).mean()
        if best is None or c < best[0]-1e-5:
            best = c, a, s
    c, a, s = best
    if give_up and c > give_up+.35*np.sqrt(E.area/len(E.p)):
        return dict(a=a, s=s, scale=np.ones(3), cover=(0., 0.), off=(c, c))
    a, s = icp(E.tree(), U.p[::2], a, s, 12, .85)
    k = np.ones(3)
    if scale:
        # own axes of E: the long side is x
        M, wide = turn(-E.axis), np.broadcast_to(wide, 3)
        q, e = (U.p@turn(a).T+s)[U.over]@M.T, E.p[E.over]@M.T
        for i in range(3):
            lo, hi = np.quantile(q[:, i], [.01, .99]), np.quantile(e[:, i], [.01, .99])
            if lo[1]-lo[0] > .03:
                k[i] = np.clip((lo[1]-lo[0])/(hi[1]-hi[0]), 1/(1+wide[i]), 1+wide[i])
    r = measure(E, U, a, s, k)
    if scale:
        # centre again with the scale
        M = turn(-E.axis)
        for _ in range(4):
            q = ((U.p@turn(a).T+s)@M.T/k)@M
            a2, s2 = icp(E.tree(), q, 0., np.zeros(3), 1, .85)
            s = ((s2@M.T)*k)@M+s@turn(a2).T
            a += a2
        r2 = measure(E, U, a, s, k)
        if min(r2['cover']) >= min(r['cover']):
            r = r2
    return r


def measure(E, U, a, s, k=np.ones(3)):
    M = turn(-E.axis)
    to = lambda p: ((p@turn(a).T+s)@M.T/k)@M
    back = lambda p: (((p@M.T)*k)@M-s)@turn(a)
    m = U.over
    f, j = E.off(to(U.p[m]))
    n = E.over & (back(E.p)[:, 1]+U.mid[1] > U.floor)
    if n.sum() < 20 or m.sum() < 20:
        m, n = np.ones(len(m), bool), np.ones(len(n), bool)
        f, j = E.off(to(U.p[m]))
    g, i = U.off(back(E.p[n]))
    return dict(a=float(a), s=s, scale=k, cover=(float((f <= NEAR).mean()), float((g <= NEAR).mean())), off=(float(np.quantile(f, .95)), float(np.quantile(g, .95))), on=(m, j), back=(n, i))


def small_turn(w):
    """matrix of a small turn about the vector w (radians)"""
    a = np.linalg.norm(w)
    if a < 1e-12:
        return np.eye(3)
    x, y, z = w/a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3)+np.sin(a)*K+(1-np.cos(a))*(K@K)


def lean(E, U, a, s, rounds=25, keep=.9, most=.25):
    """the same with a lean: matrix Q and shift s so that E = p@Q.T+s, points in the frames of the middles"""
    tree, I, N = E.tree()
    Q, s = turn(a), np.asarray(s, 'f8').copy()
    p = U.p[U.over]
    for _ in range(rounds):
        q = p@Q.T+s
        d, j = tree.query(q, distance_upper_bound=.4)
        m = (d <= np.partition(d, int(keep*len(d)))[int(keep*len(d))]) & (d < .4)
        if m.sum() < 20:
            break
        n, c = N[I[j[m]]], tree.data[j[m]]
        q = q[m]
        J = np.c_[np.cross(q, n), n]
        H = J.T@J+np.diag([1e-5]*3+[1e-4]*3)*len(q)
        x = np.linalg.solve(H, J.T@((c-q)*n).sum(1))
        if np.linalg.norm(x[:3]) > most:
            x *= most/np.linalg.norm(x[:3])
        R = small_turn(x[:3])
        Q, s = R@Q, s@R.T+x[3:]
        if np.abs(x).max() < 1e-5:
            break
    return Q, s


def to_up(up):
    """the shortest turn from upright to the vector up"""
    x, y, z = up
    K = np.array([[0, x, 0], [-x, 0, -z], [0, z, 0]])
    return np.eye(3)+K+K@K/(1+y)


def stretch(E, U, a, s, k=np.ones(3), wide=.16, rounds=20, keep=.93, reach=.4):
    """turn, shift and size along the axes of E at once; result as from lay(). reach: farther points do not count"""
    tree, I, N = E.tree()
    M, wide = turn(-E.axis), np.broadcast_to(wide, 3)
    s, k = np.asarray(s, 'f8').copy(), np.asarray(k, 'f8').copy()
    p = U.p[U.over] if U.over.sum() > 20 else U.p
    for _ in range(rounds):
        q = (p@turn(a).T+s)@M.T/k                                 # along the axes of E
        d, j = tree.query(q@M, distance_upper_bound=reach)
        m = (d <= np.partition(d, int(keep*len(d)))[int(keep*len(d))]) & (d < reach)
        if m.sum() < 20:
            break
        q, c, n = q[m], tree.data[j[m]]@M.T, N[I[j[m]]]@M.T
        J = np.c_[q[:, 2]*n[:, 0]-q[:, 0]*n[:, 2], n, q*n]        # about the plumb line, shift, size
        H = J.T@J+np.diag([1e-5]+[1e-4]*3+[2e-4]*3)*len(q)
        x = np.linalg.solve(H, J.T@((c-q)*n).sum(1))
        x[0] = np.clip(x[0], -.1, .1)
        k2 = np.clip(k/(1+np.clip(x[4:], -.1, .1)), 1/(1+wide), 1+wide)
        a, s = a+x[0], s@turn(x[0]).T+(x[1:4]*k)@M
        k = k2
        if np.abs(x).max() < 1e-5:
            break
    return measure(E, U, a, s, k)


def score(r):
    return min(r['cover'])-3*min(max(r['off']), .1)
