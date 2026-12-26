"""A stair from its riser lines, as triangles in the format of the site's objects.
Lines run from foot to top, each from left to right for one who climbs; they need not be
parallel or equally long, may bend and turn corners. Heights can change along a line."""
from lib import *
from solid import Solid

UP = np.array([0., 1, 0])
#         tread, riser, edge, cheek and kerb, finish tag, spread of the tone, ragged edge (m)
LOOKS = {'concrete': ((0x8b, 0x89, 0x83), (0x73, 0x71, 0x6b), (0x7d, 0x7b, 0x75), (0x82, 0x80, 0x7a), 0, .045, 0.),
         'seat': ((0x90, 0x8e, 0x87), (0x7c, 0x7a, 0x74), (0x88, 0x86, 0x80), (0x82, 0x80, 0x7a), 0, .04, 0.),
         'pale': ((0x9c, 0x99, 0x91), (0x82, 0x7f, 0x78), (0x92, 0x8f, 0x87), (0x8f, 0x8c, 0x85), 0, .045, 0.),
         'stripe': ((0x82, 0x80, 0x7a), (0x6c, 0x6a, 0x64), (0xb4, 0xb1, 0xa6), (0x82, 0x80, 0x7a), 0, .045, 0.),
         'old': ((0x7d, 0x7a, 0x71), (0x62, 0x60, 0x58), (0x74, 0x71, 0x69), (0x78, 0x75, 0x6d), 4, .08, .012),
         'aggregate': ((0x79, 0x73, 0x69), (0x62, 0x5d, 0x55), (0x70, 0x6b, 0x61), (0x7c, 0x79, 0x72), 4, .05, 0.),
         'slabs': ((0x92, 0x8c, 0x80), (0x6f, 0x6a, 0x60), (0x8a, 0x84, 0x78), (0x84, 0x7f, 0x74), 4, .10, .05),
         'stone': ((0x98, 0x94, 0x8a), (0x7a, 0x76, 0x6d), (0x92, 0x8e, 0x84), (0x8a, 0x86, 0x7c), 4, .06, 0.),
         'brick': ((0x80, 0x62, 0x55), (0x55, 0x48, 0x42), (0x4e, 0x47, 0x43), (0xb9, 0xb6, 0xad), 4, .05, 0.)}
WHITE = (0xc4, 0xc2, 0xba)
RAIL = {'': (0x6e, 0x71, 0x73), 'dark': (0x2f, 0x31, 0x33), 'white': (0xc9, 0xc9, 0xc4), 'green': (0x3c, 0x52, 0x45), 'red': (0x78, 0x35, 0x2c)}


class Mould(Solid):
    """Solid with its own colour for every corner and round tubes"""

    def face(self, q, n, col, tone=1.):
        """corners round the face, seen from side n; tone: one number, or one per corner"""
        q = np.asarray(q, 'f8')
        g = np.cross(q[2]-q[0], q[3]-q[1]) if len(q) == 4 else np.cross(q[1]-q[0], q[2]-q[0])
        if np.linalg.norm(g) < 1e-7:
            return
        n = np.asarray(n, 'f8')
        n = np.broadcast_to(n, (len(q), 3))
        k = self.m
        self.p.append(q)
        self.n.append(n/np.linalg.norm(n, axis=1)[:, None])
        c = np.clip(np.round(np.asarray(col[:3], 'f8')[None]*np.broadcast_to(tone, len(q))[:, None]), 0, 255)
        self.c.append(np.c_[c, np.full(len(q), col[3] if len(col) > 3 else 0)].astype('u1'))
        t = np.array([(0, 1, 2), (0, 2, 3)][:len(q)-2])
        self.i.append((t if g@n[0] > 0 else t[:, ::-1])+k)
        self.m += len(q)

    def tube(self, pts, r, col, sides=6):
        """round bar along a line of points"""
        p = np.asarray(pts, 'f8')
        p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-4]]
        if len(p) < 2:
            return
        d = np.diff(p, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        t = np.concatenate([d[:1], d[:-1]+d[1:], d[-1:]])
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]
        a = np.cross(t, UP if np.abs(t[:, 1]).max() < .95 or len(p) > 2 else [1., 0, 0])
        bad = np.linalg.norm(a, axis=1) < .05
        if bad.all():
            a[:] = [1., 0, 0]
        elif bad.any():
            a[bad] = a[np.flatnonzero(~bad)[0]]
        a /= np.linalg.norm(a, axis=1)[:, None]
        a = a-(a*t).sum(1)[:, None]*t
        a /= np.linalg.norm(a, axis=1)[:, None]
        b = np.cross(t, a)
        w = np.arange(sides)*2*np.pi/sides
        n = np.cos(w)[None, :, None]*a[:, None]+np.sin(w)[None, :, None]*b[:, None]
        q = p[:, None]+n*r
        k = self.m
        self.p.append(q.reshape(-1, 3))
        self.n.append(n.reshape(-1, 3))
        self.c.append(np.tile(np.array([*col, 2], 'u1'), (len(p)*sides, 1)))
        i = np.arange(len(p)-1)[:, None]*sides+np.arange(sides)
        j = np.arange(len(p)-1)[:, None]*sides+(np.arange(sides)+1) % sides
        f = np.concatenate([np.stack([i, j, j+sides], -1).reshape(-1, 3), np.stack([i, j+sides, i+sides], -1).reshape(-1, 3)])
        v = q.reshape(-1, 3)
        c = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
        f = np.where(((c*n.reshape(-1, 3)[f[:, 0]]).sum(1) > 0)[:, None], f, f[:, ::-1])
        caps = [np.array([(0, m, m+1) for m in range(1, sides-1)])+s for s in (0, (len(p)-1)*sides)]
        self.i.append(np.concatenate([f, *caps, *[c[:, ::-1] for c in caps]])+k)
        self.m += len(p)*sides


def spread(lines, slab=2.4):
    """the same number of points on every line: corners stay where all lines have them; more points
    near both ends and every slab metres. Returns the lines (k, m, 2) and the part of the width of each point"""
    n = {len(l) for l in lines}
    if len(n) > 1:                                     # by length, on as many points as the finest line has
        m = max(n)
        out = []
        for l in lines:
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]
            out.append(np.stack([np.interp(np.linspace(0, s[-1], m), s, l[:, k]) for k in (0, 1)], 1))
        lines = out
    L = np.array(lines, 'f8')
    w = np.linalg.norm(np.diff(L, axis=1), axis=2).max(0)
    t = []
    for j, a in enumerate(w):
        e = np.linspace(0, 1, max(int(np.ceil(a/slab-.2)), 1)+1)
        if j == 0 and a > .7:
            e = np.r_[e, .2/a]
        if j == len(w)-1 and a > .7:
            e = np.r_[e, 1-.2/a]
        t += [j+v for v in np.unique(e)[:-1]]
    t = np.array([*t, len(w)])
    j = np.minimum(t.astype(int), len(w)-1)
    f = (t-j)[None, :, None]
    q = L[:, j]*(1-f)+L[:, j+1]*f
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=1), axis=2).mean(0))]
    return q, s/s[-1]


def recount(lines, parts, new):
    """riser lines for another number of risers per part, between the same first and last line"""
    out, at = [], 0
    for n, m in zip(parts, new):
        P = lines[at:at+n]
        at += n
        for t in np.linspace(0, n-1, m) if m > 1 else [0.]:
            i = min(int(t), max(n-2, 0))
            out.append(P[i]+(P[min(i+1, n-1)]-P[i])*(t-i))
    return np.array(out)


class Stair:
    """L (k, m, 2) riser lines, parts, low and high (k, m): heights below and above every riser;
    end (m, 2): line behind the last tread, last (m): height there"""

    def __init__(self, L, u, parts, low, high, end, last, look, rng):
        self.L, self.u, self.parts, self.low, self.high, self.end, self.last = L, u, parts, low, high, end, last
        self.look, self.rng = LOOKS[look], rng
        k = np.cumsum(parts)
        self.first_of, self.last_of = np.r_[0, k[:-1]], k-1
        d = np.concatenate([L, end[None]])
        self.ahead = np.diff(d, axis=0)                 # from every riser to the next line
        self.width = float(np.linalg.norm(np.diff(L, axis=1), axis=2).sum(1).mean())

    def polygon(self, grow=0., apron=True):
        import shapely as sh
        q = np.concatenate([self.L, self.end[None]]) if apron else self.L
        a, b = q[:-1], q[1:]
        P = sh.polygons(np.stack([a[:, :-1], a[:, 1:], b[:, 1:], b[:, :-1]], 2).reshape(-1, 4, 2))
        P = sh.union_all(sh.buffer(sh.make_valid(P), .004))
        return P.buffer(grow-.004, join_style='mitre')

    def tops(self):
        """triangles of the treads"""
        q = np.concatenate([self.L, self.end[None]])
        y0, y1 = self.high, np.concatenate([self.low[1:], self.last[None]])
        A = np.concatenate([q[:-1], y0[..., None]], 2)[..., [0, 2, 1]]
        B = np.concatenate([q[1:], y1[..., None]], 2)[..., [0, 2, 1]]
        a, b, c, d = A[:, :-1], A[:, 1:], B[:, 1:], B[:, :-1]
        return np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3, 3), np.stack([a, c, d], 2).reshape(-1, 3, 3)])

    def under(self, deep=.02):
        """triangles of the highest place the ground may have: through the feet of the risers"""
        q = np.concatenate([self.L, self.end[None]])
        y = np.concatenate([self.low, np.minimum(self.low[-1]+.02, self.last)[None]])-deep
        A = np.concatenate([q, y[..., None]], 2)[..., [0, 2, 1]]
        a, b, c, d = A[:-1, :-1], A[:-1, 1:], A[1:, 1:], A[1:, :-1]
        return np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3, 3), np.stack([a, c, d], 2).reshape(-1, 3, 3)])

    def at(self, i, t):
        """place on riser i (may lie between two), t = part of the width"""
        i0 = int(np.clip(np.floor(i), 0, len(self.L)-1))
        a = np.array([np.interp(t, self.u, self.L[i0, :, k]) for k in (0, 1)])
        if i0+1 < len(self.L) and i > i0:
            b = np.array([np.interp(t, self.u, self.L[i0+1, :, k]) for k in (0, 1)])
            a = a+(b-a)*(i-i0)
        return a

    def build(self, S):
        L, m, rng = self.L, len(self.u), self.rng
        tread, riser, edge, _, tag, loose, rag = self.look
        T, V, E = ((*c, tag) for c in (tread, riser, edge))
        q = np.concatenate([L, self.end[None]])
        W = lambda p, y: np.array([p[0], y, p[1]])
        slab = np.cumsum(np.r_[0, [w > .25 for w in np.diff(self.u)*self.width]])        # tone per slab
        dirt = np.where((self.u*self.width < .05) | ((1-self.u)*self.width < .05), .88, 1.)
        for i in range(len(L)):
            tone = 1+loose*(2*rng.random()-1)
            y1 = self.low[i+1] if i+1 < len(L) else self.last
            jag = -rag*rng.random(m) if rag else np.zeros(m)          # only outwards: no gap behind the tread below
            for j in range(m-1):
                g = tone*(1+.6*loose*np.sin(12.9898*(slab[j]+7*i)+i))
                a, b, c, d = q[i, j], q[i, j+1], q[i+1, j+1], q[i+1, j]
                f, h = (a+b)/2, (c+d)/2
                w = (h-f)/max(np.linalg.norm(h-f), 1e-6)
                fa, fb = a+w*jag[j], b+w*jag[j+1]
                n = np.array([-(b-a)[1], (b-a)[0]])
                n = n/max(np.linalg.norm(n), 1e-9)*(1 if n@w < 0 else -1)                # out of the riser
                N = np.array([n[0], 0, n[1]])
                ya, yb, yc, yd = self.high[i, j], self.high[i, j+1], y1[j+1], y1[j]
                deep = min(np.linalg.norm(d-a), np.linalg.norm(c-b))
                if deep < .02:
                    S.face([W(fa, self.low[i, j]-.13), W(fb, self.low[i, j+1]-.13), W(fb, yb), W(fa, ya)], N, V, g)
                    continue
                e1, e2 = min(.012/deep, .3), min(.055/deep, .5)
                lie = lambda t, y: (W(fa+(d-fa)*t, ya+(yd-ya)*t+y), W(fb+(c-fb)*t, yb+(yc-yb)*t+y))
                p, r = lie(e1, 0)
                S.face([W(fa, self.low[i, j]-.13), W(fb, self.low[i, j+1]-.13), W(fb, yb-.012), W(fa, ya-.012)], N, V, g*np.array([.8, .8, 1.03, 1.03])*np.array([dirt[j], dirt[j+1], dirt[j+1], dirt[j]]))
                S.face([W(fa, ya-.012), W(fb, yb-.012), r, p], N+UP, E, g*1.07)          # the worn edge
                p2, r2 = lie(e2, 0)
                S.face([p, r, r2, p2], UP, E, g)
                back = lie(1., 0)
                near_, far = np.array([dirt[j], dirt[j+1]]), np.array([dirt[j+1], dirt[j]])
                S.face([p2, r2, back[1], back[0]], UP, T, g*np.r_[near_, far*(.9 if i+1 < len(L) else 1.)])

    def skirt(self, S, s, floor):
        """side s (0 left, 1 right) closed from every tread down to floor(x, z)"""
        q = np.concatenate([self.L, self.end[None]])[:, -s]
        o = np.concatenate([self.L, self.end[None]])[:, -s]-np.concatenate([self.L, self.end[None]])[:, 1 if s == 0 else -2]
        y0, y1 = self.high[:, -s], np.r_[self.low[1:, -s], self.last[-s]]
        col = (*self.look[1], self.look[4])
        for i in range(len(q)-1):
            a, b = q[i], q[i+1]
            if np.linalg.norm(b-a) < .01:
                continue
            n = np.array([(b-a)[1], -(b-a)[0]])
            n = n*(1 if n@o[i] > 0 else -1)
            f = np.minimum(floor(np.array([a[0], b[0]]), np.array([a[1], b[1]])), self.low[i, -s])-.15
            S.face([(a[0], f[0], a[1]), (b[0], f[1], b[1]), (b[0], y1[i], b[1]), (a[0], y0[i], a[1])], (n[0], 0, n[1]), col, [.8, .8, 1, 1])

    def edge_line(self, s, out=0., before=.22):
        """line along side s with the height of the nosings: starts before the foot, ends at the apron"""
        q = np.concatenate([self.L, self.end[None]])[:, -s]
        y = np.r_[self.high[:, -s], self.last[-s]]
        keep = sorted({*self.first_of.tolist(), *self.last_of.tolist(), len(q)-1, *np.flatnonzero(self._bends(q)).tolist()})
        d = q[1]-q[0] if np.linalg.norm(q[1]-q[0]) > .05 else self.ahead[0].mean(0)
        d = d/np.linalg.norm(d)
        go = np.linalg.norm(q[min(1, len(q)-1)]-q[0])
        up = (y[1]-y[0])/max(go, .2) if self.parts[0] > 1 else 0.
        p = np.r_[[q[0]-d*before], q[keep]]
        h = np.r_[max(y[0]-up*before, self.low[0, -s]), y[keep]]
        k = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > .02]
        p, h = p[k], h[k]
        if out:
            e = np.diff(p, axis=0)
            e /= np.linalg.norm(e, axis=1)[:, None]
            n = np.c_[e[:, 1], -e[:, 0]]*(1 if s == 0 else -1)
            m = np.r_[n[:1], n[:-1]+n[1:], n[-1:]]
            m /= np.linalg.norm(m, axis=1)[:, None]
            c = (m*np.r_[n[:1], n]).sum(1)
            p = p+m*(out/np.clip(c, .5, 1))[:, None]
        return p, h

    @staticmethod
    def _bends(q):
        d = np.diff(q, axis=0)
        d = d/np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
        return np.r_[False, (d[1:]*d[:-1]).sum(1) < .995, False]

    def cheek(self, S, s, thick, over, floor, white=False):
        """side wall (or flush kerb) that follows the nosings, over above them"""
        a, h = self.edge_line(s, -.015)
        b, _ = self.edge_line(s, thick-.015)
        h = h+over
        col = (*(WHITE if white else self.look[3]), self.look[4])
        W = lambda p, y: np.array([p[0], y, p[1]])
        f = np.minimum(floor(a[:, 0], a[:, 1]), floor(b[:, 0], b[:, 1]))
        f = np.minimum(np.where(np.isfinite(f), f, h-over-.4), h-over-.25)-.2
        for k in range(len(a)-1):
            n = (b[k]+b[k+1]-a[k]-a[k+1])/2
            m = max(int(np.ceil(np.linalg.norm(a[k+1]-a[k])/2.5)), 1)
            for j in range(m):
                t0, t1 = j/m, (j+1)/m
                mix = lambda q, t: q[k]*(1-t)+q[k+1]*t
                g = 1+.03*np.sin(5.1*(k+j)+3*s)
                a0, a1, b0, b1, h0, h1, f0, f1 = mix(a, t0), mix(a, t1), mix(b, t0), mix(b, t1), mix(h, t0), mix(h, t1), mix(f, t0), mix(f, t1)
                S.face([W(a0, h0), W(a1, h1), W(b1, h1), W(b0, h0)], UP, col, g*1.05)
                S.face([W(a0, f0), W(a1, f1), W(a1, h1), W(a0, h0)], (-n[0], 0, -n[1]), col, g*np.array([.82, .82, 1, 1]))
                S.face([W(b0, f0), W(b1, f1), W(b1, h1), W(b0, h0)], (n[0], 0, n[1]), col, g*np.array([.82, .82, 1, 1]))
        for k, z in ((0, 1), (-1, -1)):
            d = (a[0]-a[1] if k == 0 else a[-1]-a[-2])
            S.face([W(a[k], f[k]), W(b[k], f[k]), W(b[k], h[k]), W(a[k], h[k])], (d[0], 0, d[1]), col, [.82, .82, 1, 1])

    def rail(self, S, t, col, base=0., out=0., height=.9, two=False):
        """hand rail at part t of the width: tube on posts, both ends level and turned down"""
        n = len(self.L)
        P = [self.at(i, t) for i in range(n)]
        w = np.array([np.interp(t, self.u, self.high[i]) for i in range(n)])
        keep = sorted({*self.first_of.tolist(), *self.last_of.tolist(), *np.flatnonzero(self._bends(np.array(P))).tolist()}) if n > 1 else [0]
        p, y = np.array(P)[keep], w[keep]
        side = 0 if t < .5 else -1
        d0 = self.ahead[0, side] if t in (0., 1.) else self.ahead[0].mean(0)
        d1 = self.ahead[-1, side] if t in (0., 1.) else self.ahead[-1].mean(0)
        d0, d1 = d0/np.linalg.norm(d0), d1/np.linalg.norm(d1)
        p = np.r_[[p[0]-d0*.3], p, [p[-1]+d1*.3]]
        y = np.r_[y[0], y, y[-1]]
        if len(p) == 3 and n == 1:
            y[0] = y[1]
        if out:
            e = np.gradient(p, axis=0)
            e /= np.linalg.norm(e, axis=1)[:, None]
            p = p+np.c_[e[:, 1], -e[:, 0]]*(out if side == 0 else -out)
        foot = np.r_[np.interp(t, self.u, self.low[0]), y[1:]]
        top = lambda q, h: np.array([q[0], h, q[1]])
        r = .021
        line = [top(q, h+height) for q, h in zip(p, y)]
        ends = lambda a, b, z: [a+(b-a)*min(.05/max(np.linalg.norm(b-a), .06), .5), a+[0, -.05, 0], np.array([a[0], z, a[2]])]
        lo, hi = ends(line[0], line[1], foot[0]-.1+base), ends(line[-1], line[-2], foot[-1]-.1+base)
        S.tube([*lo[::-1], *line[1:-1], *hi], r, col)
        if two:
            S.tube([l-[0, .42, 0] for l in line], r*.8, col, 5)
        # posts between, on the treads
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        m = int(np.ceil(L[-1]/1.5))
        for s in np.linspace(0, L[-1], m+1)[1:-1]:
            q = np.array([np.interp(s, L, p[:, k]) for k in (0, 1)])
            h = np.interp(s, L, y)
            S.tube([top(q, h-.25+base), top(q, h+height-.01)], r*.9, col, 5)
