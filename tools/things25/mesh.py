"""Building blocks of the small things: boxes, tubes, turned shapes, walls along a line.

Local frame of every thing: metres, y up, the ground in the middle at the origin, x along the
long side, z towards the front. Colours are sRGB with the finish of src/props.js in the last
byte: 0 paint, 1 glass (129 clear), 2 metal, 4 stone, 5 cedar, 6 water.
"""
import numpy as np


def rgb(c, k=1., kind=None):
    """a colour made lighter or darker"""
    c = np.asarray(c, 'f8')
    out = c.copy()
    out[..., :3] = np.clip(c[..., :3]*k, 0, 255)
    if kind is not None:
        out[..., 3] = kind
    return out


def tiers(xyz, faces):
    """the page's three meshes by size of the faces, as tools/campus/pack_props.py: 0 far, 1 fittings, 2 fine"""
    a, b, c = xyz[faces].transpose(1, 0, 2)
    area2 = np.linalg.norm(np.cross(b-a, c-a), axis=1)
    height = np.maximum(abs(a[:, 1]-b[:, 1]), abs(a[:, 1]-c[:, 1]))
    far = (area2 > .075) | ((area2 > .007) & (height > .33))
    mid = (area2 > .003) | ((area2 > .0003) & (height > .10))
    return np.where(far, 0, np.where(mid, 1, 2)).astype('u1')


class Mesh:
    """Collects parts. `piece` counts what stands on its own ground: a post, a hoop, a stone."""

    def __init__(self):
        self.parts, self.n, self.piece, self.at = [], 0, 0, [(0., 0.)]

    def next(self, x, z):
        """what is added from now on stands on the ground at x, z"""
        if self.n or self.piece:
            self.piece += 1
            self.at.append((float(x), float(z)))
        else:
            self.at[0] = (float(x), float(z))

    def add(self, p, n, c, i, t=None, line=None):
        p = np.asarray(p, 'f8').reshape(-1, 3)
        n = np.broadcast_to(np.asarray(n, 'f8'), p.shape)
        c = np.broadcast_to(np.asarray(c, 'f8'), (len(p), 4))
        i = np.asarray(i, int).reshape(-1, 3)
        # faces look the way their corners say
        g = np.cross(p[i[:, 1]]-p[i[:, 0]], p[i[:, 2]]-p[i[:, 0]])
        i = np.where((g*n[i].sum(1)).sum(1)[:, None] < 0, i[:, ::-1], i)
        t = tiers(p, i) if t is None else np.asarray(t)
        line = np.broadcast_to(np.asarray(self.at[self.piece] if line is None else line, 'f8'), (len(p), 2))
        self.parts.append((p, n, c, i+self.n, t, np.full(len(p), self.piece), line))
        self.n += len(p)

    def quad(self, a, b, c, d, ink, line=None):
        """a flat face, corners counter-clockwise from outside; ink: one colour or four"""
        p = np.array([a, b, c, d], 'f8')
        n = np.cross(p[2]-p[0], p[3]-p[1])
        self.add(p, n/max(np.linalg.norm(n), 1e-12), ink, [[0, 1, 2], [0, 2, 3]], line=line)

    def box(self, mid, size, ink, turn=None, skip='b', top=None, front=None):
        """skip: faces left out of b(ottom) t(op) l(eft) r(ight) f(ront, +z) k (back);
        top, front: other colours for the top and for the front corners of it (worn edge)"""
        h = np.asarray(size, 'f8')/2
        R = np.eye(3) if turn is None else np.asarray(turn)
        s = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])*h
        p = s@R.T+np.asarray(mid, 'f8')
        F = dict(l=(0, 1, 3, 2), r=(5, 4, 6, 7), b=(0, 4, 5, 1), t=(2, 3, 7, 6), f=(1, 5, 7, 3), k=(4, 0, 2, 6))
        for k, v in F.items():
            if k in skip:
                continue
            c = np.array([ink]*4, 'f8')
            if k == 't':
                c[:] = ink if top is None else top
                if front is not None:
                    c[[1, 2]] = front
            self.quad(*p[list(v)], c)

    def tube(self, path, r, ink, sides=6, caps=True, r2=None, start=0.):
        """round bar along a line of points; r2: radius at the end"""
        p = np.asarray(path, 'f8')
        d = np.diff(p, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        t = np.r_[d[:1], d[:-1]+d[1:], d[-1:]]
        t /= np.linalg.norm(t, axis=1)[:, None]
        u = np.cross(t[0], [0, 1, 0] if abs(t[0][1]) < .9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        a = np.arange(sides)*2*np.pi/sides+start
        P, N = [], []
        R = np.linspace(r, r if r2 is None else r2, len(p))
        for k in range(len(p)):
            u = u-t[k]*(u@t[k])
            u /= np.linalg.norm(u)
            v = np.cross(t[k], u)
            n = np.cos(a)[:, None]*u+np.sin(a)[:, None]*v
            # keep the bar as thick in a bend as on the straight
            m = 1. if k in (0, len(p)-1) else 1/max(np.sqrt((1+d[k-1]@d[k])/2), .5)
            q = np.cross(d[min(k, len(d)-1)], d[max(k-1, 0)])
            if np.linalg.norm(q) > 1e-6:
                q /= np.linalg.norm(q)
                n2 = n+(m-1)*(n-np.outer(n@q, q))
            else:
                n2 = n
            P.append(p[k]+n2*R[k]); N.append(n)
        s = np.arange(sides)
        e = (s+1) % sides
        f = np.concatenate([np.r_[np.c_[k*sides+s, k*sides+e, (k+1)*sides+e], np.c_[k*sides+s, (k+1)*sides+e, (k+1)*sides+s]] for k in range(len(p)-1)])
        P, N = np.concatenate(P), np.concatenate(N)
        self.add(P, N, ink, f)
        if caps:
            for k, o in ((0, -1), (len(p)-1, 1)) if caps is True else ((len(p)-1, 1),):
                ring = P[k*sides:(k+1)*sides]
                f = np.c_[np.zeros(sides-2, int), np.arange(1, sides-1), np.arange(2, sides)]
                self.add(ring, t[k]*o, ink, f if o > 0 else f[:, ::-1])

    def turned(self, profile, ink, sides=12, mid=(0., 0.), cap=True, start=0., flat=False, sx=1.):
        """a turned shape: profile [(radius, y)] from the foot to the top, every band with its own
        colour if ink is a list; flat: with corners (4 sides: a square post)"""
        a = np.arange(sides)*2*np.pi/sides+start
        C = np.c_[np.cos(a)*sx, -np.sin(a)]
        s = np.arange(sides)
        e = (s+1) % sides
        many = isinstance(ink, list)
        for k in range(len(profile)-1):
            (r0, y0), (r1, y1) = profile[k], profile[k+1]
            c = ink[k] if many else ink
            lo = np.c_[C[:, 0]*r0+mid[0], np.full(sides, y0), C[:, 1]*r0+mid[1]]
            hi = np.c_[C[:, 0]*r1+mid[0], np.full(sides, y1), C[:, 1]*r1+mid[1]]
            slope = np.array([y1-y0, r0-r1])/max(np.hypot(y1-y0, r0-r1), 1e-9)
            c0, c1 = (c if isinstance(c, tuple) and len(c) == 2 else (c, c))
            if flat:
                for j in range(sides):
                    if r1 < 1e-6:
                        self.add([lo[j], lo[e[j]], hi[j]], unit(np.cross(lo[e[j]]-lo[j], hi[j]-lo[j])), [c0, c0, c1], [[0, 1, 2]])
                    else:
                        self.quad(lo[j], lo[e[j]], hi[e[j]], hi[j], [c0, c0, c1, c1])
                continue
            n = np.c_[C[:, 0]*slope[0], np.full(sides, slope[1]), C[:, 1]*slope[0]]
            f = np.r_[np.c_[s, e, e+sides], np.c_[s, e+sides, s+sides]] if r1 > 1e-6 else np.c_[s, e, s+sides]
            if r0 < 1e-6:
                f = np.c_[s, e+sides, s+sides]
            self.add(np.r_[lo, hi], np.r_[n, n], np.r_[np.array([c0]*sides), np.array([c1]*sides)], f)
        if cap and profile[-1][0] > 1e-6:
            r, y = profile[-1]
            c = ink[-1] if many else ink
            c = c[1] if isinstance(c, tuple) and len(c) == 2 else c
            f = np.c_[np.zeros(sides-2, int), np.arange(1, sides-1), np.arange(2, sides)]
            self.add(np.c_[C[:, 0]*r+mid[0], np.full(sides, y), C[:, 1]*r+mid[1]], [0, 1, 0], c, f)

    def prism(self, ring, y0, y1, ink, top=None, bevel=0., foot=None, follow=False):
        """upright body over a convex outline; foot: colour at the ground, bevel: broken edge on top"""
        q = np.asarray(ring, 'f8')
        if ((q[:, 0]*np.roll(q[:, 1], -1)-np.roll(q[:, 0], -1)*q[:, 1]).sum()) > 0:
            q = q[::-1]                                     # outside to the right in x, z: faces look out
        m = len(q)
        top = ink if top is None else top
        rows = [(q, y0, ink if foot is None else foot)]
        if foot is not None:
            rows.append((q, max(y0, 0.)+.09, ink))
        rows.append((q, y1-bevel, ink))
        inner = q
        if bevel:
            inner = inset(q, bevel)
            rows.append((inner, y1, rgb(top, 1.08)))
        for (a, ya, ca), (b, yb, cb) in zip(rows[:-1], rows[1:]):
            for j in range(m):
                e = (j+1) % m
                self.quad([a[j, 0], ya, a[j, 1]], [a[e, 0], ya, a[e, 1]], [b[e, 0], yb, b[e, 1]], [b[j, 0], yb, b[j, 1]], [ca, ca, cb, cb])
        f = np.c_[np.zeros(m-2, int), np.arange(1, m-1), np.arange(2, m)]
        self.add(np.c_[inner[:, 0], np.full(m, y1), inner[:, 1]], [0, 1, 0], top, f)

    def sweep(self, line, profile, inks, ends=True, tone=None, up=None):
        """a body along a line on the ground: profile [(offset to the right, y)] from the foot on the left
        over the top to the foot on the right, one pair of colours per band; tone: factor per point of the line"""
        p = np.asarray(line, 'f8')
        d = unit(np.diff(p, axis=0))
        t = unit(np.r_[d[:1], d[:-1]+d[1:], d[-1:]])
        k = 1/np.maximum(np.r_[1., (t[1:-1]*d[1:]).sum(1), 1.], .6)[:, None]
        right = np.c_[-t[:, 1], t[:, 0]]*k
        tone = np.ones(len(p)) if tone is None else np.asarray(tone)
        m = len(p)
        s = np.arange(m-1)
        y = np.zeros(m) if up is None else np.asarray(up)
        for (a, b), (ca, cb) in zip(zip(profile[:-1], profile[1:]), inks):
            A, B = p+right*a[0], p+right*b[0]
            P = np.r_[np.c_[A[:, 0], y+a[1], A[:, 1]], np.c_[B[:, 0], y+b[1], B[:, 1]]]
            f = np.array([b[0]-a[0], b[1]-a[1]])
            f = np.array([-f[1], f[0]])/max(np.hypot(*f), 1e-9)        # out of the body
            r = unit(right)
            N = np.c_[r[:, 0]*f[0], np.full(m, f[1]), r[:, 1]*f[0]]
            C = np.r_[rgb(np.tile(ca, (m, 1)), tone[:, None]), rgb(np.tile(cb, (m, 1)), tone[:, None])]
            self.add(P, np.r_[N, N], C, np.r_[np.c_[s, s+1, s+1+m], np.c_[s, s+1+m, s+m]], line=np.r_[p, p])
        if ends:
            for j, o in ((0, -1), (m-1, 1)):
                P = np.array([[p[j, 0]+right[j, 0]*a, y[j]+b, p[j, 1]+right[j, 1]*a] for a, b in profile])
                f = np.c_[np.zeros(len(P)-2, int), np.arange(1, len(P)-1), np.arange(2, len(P))]
                c = np.array([inks[0][0]]+[q[1] for q in inks], 'f8')
                self.add(P, [t[j, 0]*o, 0, t[j, 1]*o], rgb(c, tone[j]*.96), f[:, ::-1] if o > 0 else f, line=p[j])

    def put(self, m, move=(0., 0., 0.), turn=0., tilt=(0., 0.), scale=1., ink=None):
        """a mesh of the library: dict p, n, c, i, t. turn in degrees counter-clockwise from above"""
        a = np.radians(turn)
        R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        R = tilted(*tilt)@R
        c = m['c'].astype('f8')
        self.add((m['p']*scale)@R.T+np.asarray(move), m['n']@R.T, c if ink is None else ink(c), m['i'], m['t'])

    def merge(self, other, move=(0., 0., 0.), turn=0., tilt=(0., 0.), scale=1.):
        """all of another Mesh, as part of the piece at hand"""
        self.put(other.joined(), move, turn, tilt, scale)

    def joined(self):
        p, n, c, i, t, k, line = (np.concatenate(v) for v in zip(*self.parts))
        return dict(p=p, n=n, c=c, i=i, t=t, k=k, line=line)


def unit(v):
    v = np.asarray(v, 'f8')
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def tilted(ax, az):
    """lean in degrees about the x and the z axis"""
    a, b = np.radians([ax, az])
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Z = np.array([[np.cos(b), -np.sin(b), 0], [np.sin(b), np.cos(b), 0], [0, 0, 1]])
    return X@Z


def inset(q, by):
    """a convex outline moved inwards"""
    c = q.mean(0)
    e = np.roll(q, -1, 0)-q
    n = unit(np.c_[-e[:, 1], e[:, 0]])
    n *= np.sign(((c-q)*n).sum(1))[:, None]
    m = np.roll(n, 1, 0)
    return q+(n+m)*by/np.maximum(1+(n*m).sum(1), .3)[:, None]


def rounded(length, width, r, steps=3):
    """outline of a rectangle with round corners"""
    r = min(r, length/2, width/2)
    out = []
    for cx, cz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for a in np.radians(np.linspace(a0, a0+90, steps+1)):
            out.append((cx*(length/2-r)+r*np.cos(a), cz*(width/2-r)+r*np.sin(a)))
    q = np.array(out)
    return q[np.linalg.norm(q-np.roll(q, 1, 0), axis=1) > 1e-6]


def arc(length, radius, n=None):
    """line of the given length on a circle, the middle at the origin, the centre at z = radius"""
    n = n or max(int(np.ceil(length/.7)), 4)
    a = np.linspace(-.5, .5, n+1)*length/radius
    return np.c_[radius*np.sin(a), radius-radius*np.cos(a)]


def along(line, every):
    """the same line with a point at least every so many metres; returns points and running length"""
    p = np.asarray(line, 'f8')
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    t = np.unique(np.r_[s, np.linspace(0, s[-1], max(int(np.ceil(s[-1]/every)), 1)+1)].round(6))
    t = t[np.r_[True, np.diff(t) > .05*every]] if len(t) > 2 else t
    t[-1] = s[-1]
    return np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], t
