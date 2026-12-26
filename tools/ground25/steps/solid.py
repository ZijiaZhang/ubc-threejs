"""Flights of steps and retaining walls as triangles in the format of the site's objects.
Colours are sRGB bytes; the fourth byte is the finish tag (0 = plain with light stone
grain, 2 = metal). Coordinates: x east, z south, y up, metres."""
import numpy as np
import shapely as sh
from scipy import ndimage as nd

TREAD, EDGE, RISER, KERB, CAP, WALL, SOIL = ((0x8b, 0x89, 0x83, 0), (0x64, 0x62, 0x5d, 0), (0x78, 0x76, 0x70, 0), (0x80, 0x7e, 0x78, 0),
                                             (0x8a, 0x88, 0x82, 0), (0x7c, 0x7a, 0x75, 0), (0x43, 0x35, 0x29, 0))
UP = np.array([0., 1, 0])


class Solid:
    def __init__(self):
        self.p, self.n, self.c, self.i, self.m = [], [], [], [], 0

    def quad(self, a, b, c, d, n, col):
        """corners round the face; n = side it is seen from"""
        q = np.array([a, b, c, d], 'f8')
        g = np.cross(q[2]-q[0], q[3]-q[1])
        if np.linalg.norm(g) < 1e-7:
            return
        k = self.m
        self.p.append(q)
        self.n.append(np.repeat([np.asarray(n, 'f8')/np.linalg.norm(n)], 4, 0))
        self.c.append(np.repeat([col], 4, 0))
        self.i.append(np.array([(0, 1, 2), (0, 2, 3)] if g@np.asarray(n) > 0 else [(0, 2, 1), (0, 3, 2)])+k)
        self.m += 4

    def fan(self, q, col):
        """level polygon, corners in order round it"""
        q = np.asarray(q, 'f8')
        g = np.cross(q[1:-1]-q[0], q[2:]-q[0]).sum(0)
        k, n = self.m, g/np.linalg.norm(g)*(1 if g[1] > 0 else -1)
        self.p.append(q)
        self.n.append(np.repeat([n], len(q), 0))
        self.c.append(np.repeat([col], len(q), 0))
        t = np.array([(0, i, i+1) for i in range(1, len(q)-1)])+k
        self.i.append(t if g[1] > 0 else t[:, [0, 2, 1]])
        self.m += len(q)

    def loose(self, t, col, n=UP):
        """triangles (k, 3, 3) of laid paving that is no stone of its own, each with a corner in its middle: the page
        gives loose paving of three to eight corners the worn edges of one stone (src/paver-edges.js), a corner inside
        prevents that"""
        t = np.asarray(t, 'f8').reshape(-1, 3, 3)
        g = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        t, g = t[np.linalg.norm(g, axis=1) > 1e-7], g[np.linalg.norm(g, axis=1) > 1e-7]
        t[g@np.asarray(n, 'f8') < 0] = t[g@np.asarray(n, 'f8') < 0][:, ::-1]
        p = np.concatenate([t, t.mean(1, keepdims=True)], 1).reshape(-1, 3)
        self.p.append(p)
        self.n.append(np.repeat([np.asarray(n, 'f8')/np.linalg.norm(n)], len(p), 0))
        self.c.append(np.repeat([col], len(p), 0))
        self.i.append((4*np.arange(len(t))[:, None, None]+np.array([(0, 1, 3), (1, 2, 3), (2, 0, 3)])).reshape(-1, 3)+self.m)
        self.m += len(p)

    def bar(self, a, b, w, h, col):
        """square-cut bar from a to b (points of its axis)"""
        a, b = np.asarray(a, 'f8'), np.asarray(b, 'f8')
        u = (b-a)/np.linalg.norm(b-a)
        v = np.cross(UP if abs(u[1]) < .9 else [1., 0, 0], u)
        v /= np.linalg.norm(v)
        q = np.cross(u, v)
        for s in (1, -1):
            self.quad(a+s*v*w/2-q*h/2, a+s*v*w/2+q*h/2, b+s*v*w/2+q*h/2, b+s*v*w/2-q*h/2, s*v, col)
            self.quad(a+s*q*h/2-v*w/2, a+s*q*h/2+v*w/2, b+s*q*h/2+v*w/2, b+s*q*h/2-v*w/2, s*q, col)
        for e, s in ((a, -1), (b, 1)):
            self.quad(e-v*w/2-q*h/2, e+v*w/2-q*h/2, e+v*w/2+q*h/2, e-v*w/2+q*h/2, s*u, col)

    def arrays(self):
        p = np.round(np.concatenate(self.p).astype('f8')*8192)/8192
        n = np.clip(np.round(np.concatenate(self.n)*127), -127, 127).astype('i1')
        return p.astype('<f4'), np.concatenate(self.c).astype('u1'), n, np.concatenate(self.i).astype('<u4')


class Path2:
    """Smoothed line on the plan with places by length: at(s, off) with off to the left (+)"""

    def __init__(self, pts, soft=.5):
        g = sh.LineString(pts)
        s = np.linspace(0, g.length, max(int(g.length/.1), 2)+1)
        q = sh.get_coordinates(sh.line_interpolate_point(g, s))
        if soft:
            a, b = 2*q[0]-q[1:41][::-1], 2*q[-1]-q[-41:-1][::-1]
            q = nd.gaussian_filter1d(np.concatenate([a, q, b]), soft/.1, axis=0)[len(a):len(a)+len(q)]
        self.q = q
        self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        d = np.gradient(q, self.s, axis=0)
        self.d = d/np.linalg.norm(d, axis=1)[:, None]
        self.length = self.s[-1]

    def at(self, s, off=0.):
        s, off = np.broadcast_arrays(np.asarray(s, 'f8'), off)
        c = np.clip(s, 0, self.length)
        p = np.stack([np.interp(c, self.s, self.q[:, k]) for k in (0, 1)], -1)
        d = np.stack([np.interp(c, self.s, self.d[:, k]) for k in (0, 1)], -1)
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
        n = np.stack([d[..., 1], -d[..., 0]], -1)
        return p+d*(s-c)[..., None]+n*off[..., None]

    def reach(self, polygon, most, step=.25):
        """distance to the edge of the polygon on both sides, evened out along the line"""
        t = np.arange(0, self.length+step, step)
        out = []
        for side in (1, -1):
            a, b = self.at(t), self.at(t, side*most)
            v = []
            for p, q in zip(a, b):
                g = sh.LineString([p, q]).intersection(polygon)
                g = [x for x in sh.get_parts(g) if x.distance(sh.Point(p)) < .05]
                v.append(max((x.length for x in g), default=np.nan))
            v = np.array(v)
            v = np.where(np.isfinite(v), v, np.nanmedian(v) if np.isfinite(v).any() else most)
            out.append(nd.gaussian_filter1d(nd.median_filter(v, 5, mode='nearest'), 1.2, mode='nearest'))
        return t, out[0], out[1]


class Stairs:
    """flights: rows (first riser s, steps n, going, bottom y, rise) in climbing order along
    the path; landings run straight from one flight to the next"""

    def __init__(self, path, flights, reach, kerb=.14, top=.6):
        self.path, self.flights, self.kerb = path, flights, kerb
        rt, rl, rr = reach
        self.off = lambda s: (np.interp(s, rt, rl), np.interp(s, rt, rr))
        self.s0 = flights[0][0]
        f = flights[-1]
        self.s1 = f[0]+(f[1]-1)*f[2]                       # last riser
        self.end = self.s1+top                             # the last tread runs on as an apron
        # treads (from, to, height at both ends) and risers
        self.treads, self.risers, nose = [], [], [(self.s0-f[2], flights[0][3])]
        for k, (s, n, g, y, r) in enumerate(flights):
            for i in range(n):
                self.risers.append((s+i*g, y+i*r, y+(i+1)*r))
                nose.append((s+i*g, y+(i+1)*r))
                if i < n-1:
                    self.treads.append((s+i*g, s+(i+1)*g, y+(i+1)*r, y+(i+1)*r))
            a, h = s+(n-1)*g, y+n*r
            if k+1 < len(flights):
                self.treads.append((a, flights[k+1][0], h, flights[k+1][3]))
                nose.append((flights[k+1][0]-min(flights[k+1][2], flights[k+1][0]-a), flights[k+1][3]))
            else:
                self.treads.append((a, self.end, h, h+.004))
                nose.append((self.end, h))
        self.nose = np.array(sorted(nose))
        self.last = f[3]+f[1]*f[4]
        self.y0, self.y1 = flights[0][3], f[3]+f[1]*f[4]

    def under(self, s):
        """height the ground may have at most below the steps: through the feet of the risers"""
        q = [(self.s0-.02, self.y0)]
        for a, y, _ in self.risers:
            q.append((a, y))
        q.append((self.risers[-1][0]+.02, self.risers[-1][1]))
        q.append((self.risers[-1][0]+.3, min(self.last, self.treads[-1][3])))
        q.append((self.end, self.treads[-1][3]))
        q = np.array(q)
        return np.maximum(np.interp(s, q[:, 0], q[:, 1])-.02, self.y0-.008)

    def join(self, level):
        """the apron behind the last step runs to this level"""
        a, b, h, _ = self.treads[-1]
        self.treads[-1] = (a, b, h, level+.006)
        self.nose[-1, 1] = level+.006

    def polygon(self, grow=0.):
        t = np.linspace(self.s0, self.end, max(int((self.end-self.s0)/.2), 2)+1)
        a, b = self.off(t)
        return sh.make_valid(sh.Polygon(np.r_[self.path.at(t, a+grow), self.path.at(t, -b-grow)[::-1]]))

    def build(self, S):
        P = lambda s, o, y: (lambda q: np.array([q[0], y, q[1]]))(self.path.at(s, o))
        for a, b, ya, yb in self.treads:
            cut = np.unique(np.r_[a, min(a+.05, b), np.linspace(min(a+.05, b), b, max(int(np.ceil((b-a-.05)/.45)), 1)+1)])
            for u, v in zip(cut[:-1], cut[1:]):
                if v-u < 1e-4:
                    continue
                lu, ru = self.off(u)
                lv, rv = self.off(v)
                h = lambda s: ya+(yb-ya)*(s-a)/(b-a)
                S.quad(P(u, lu, h(u)), P(v, lv, h(v)), P(v, -rv, h(v)), P(u, -ru, h(u)), UP, EDGE if v-a < .0501 else TREAD)
        for s, y, h in self.risers:
            l, r = self.off(s)
            d = (self.path.at(s-.05)-self.path.at(s+.05))/.1
            S.quad(P(s, l, y-.12), P(s, -r, y-.12), P(s, -r, h), P(s, l, h), (d[0], 0, d[1]), RISER)
        # side kerbs along the nosing line
        if self.kerb:
            a, b = self.s0-.22, self.end
            t = np.unique(np.r_[a, self.nose[(self.nose[:, 0] > a) & (self.nose[:, 0] < b), 0], np.arange(a, b, .4), b])
            y = np.maximum(np.interp(t, self.nose[:, 0], self.nose[:, 1]), self.y0)+.055
            for side in (0, 1):
                e = np.array([self.off(q)[side] for q in t])
                w = 1 if side == 0 else -1
                for k in range(len(t)-1):
                    u, v = t[k], t[k+1]
                    i0, i1, o0, o1 = w*(e[k]-.02), w*(e[k+1]-.02), w*(e[k]+self.kerb-.02), w*(e[k+1]+self.kerb-.02)
                    n = self.path.at((u+v)/2, w)-self.path.at((u+v)/2)
                    S.quad(P(u, i0, y[k]), P(v, i1, y[k+1]), P(v, o1, y[k+1]), P(u, o0, y[k]), UP, KERB)
                    S.quad(P(u, i0, y[k]-.32), P(v, i1, y[k+1]-.32), P(v, i1, y[k+1]), P(u, i0, y[k]), (-n[0], 0, -n[1]), KERB)
                    S.quad(P(u, o0, y[k]-.6), P(v, o1, y[k+1]-.6), P(v, o1, y[k+1]), P(u, o0, y[k]), (n[0], 0, n[1]), KERB)
                for k, z in ((0, -1), (-1, 1)):
                    d = (self.path.at(t[k]+.05)-self.path.at(t[k]-.05))/.1*z
                    S.quad(P(t[k], w*(e[k]-.02), y[k]-.6), P(t[k], w*(e[k]+self.kerb-.02), y[k]-.6), P(t[k], w*(e[k]+self.kerb-.02), y[k]), P(t[k], w*(e[k]-.02), y[k]), (d[0], 0, d[1]), KERB)

    def rail(self, S, side, height=.92, col=(0x4a, 0x4d, 0x50, 2)):
        """one handrail on posts, .1 m inside the edge; side 1 left, -1 right"""
        a, b = self.s0-.3, self.end
        t = np.r_[a, np.arange(a+1.2, b-.6, 1.2), b]
        o = np.array([side*(self.off(q)[0 if side > 0 else 1]-.1) for q in t])
        y = np.maximum(np.interp(t, self.nose[:, 0], self.nose[:, 1]), self.y0)
        q = self.path.at(t, o)
        for k in range(len(t)):
            S.bar((q[k, 0], y[k]-.2, q[k, 1]), (q[k, 0], y[k]+height, q[k, 1]), .042, .042, col)
            if k:
                S.bar((q[k-1, 0], y[k-1]+height, q[k-1, 1]), (q[k, 0], y[k]+height, q[k, 1]), .045, .045, col)


def offset(pts, o):
    """polyline moved sideways with mitred corners; + is to the left when seen along it"""
    p = np.asarray(pts, 'f8')
    d = np.diff(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.c_[d[:, 1], -d[:, 0]]
    m = np.r_[n[:1], (n[:-1]+n[1:]), n[-1:]]
    m /= np.linalg.norm(m, axis=1)[:, None]
    k = np.r_[n[:1], n[1:], n[-1:]][:len(p)]
    return p+m*(np.asarray(o)/np.clip((m*k).sum(1), .5, 1))[:, None]


def wall(S, face, top, foot, side=1, thick=.28, cap=.07, soil=None, fall=0., bury=.45):
    """retaining wall. face: line of its front; the earth lies on side (+1 left). top and
    foot: height per corner. soil: depth of the earth strip behind it (m), one number
    or one per corner; fall: slope of that earth"""
    f, b = np.asarray(face, 'f8'), offset(face, side*thick)
    f0, b0 = offset(face, -side*.03), offset(face, side*(thick+.03))
    v = lambda q, y: np.array([q[0], y, q[1]])
    n = len(f)
    if soil is not None:
        soil = np.broadcast_to(np.asarray(soil, 'f8'), n)
        rear, ry = offset(face, side*(thick+soil)), np.asarray(top)-cap-.02+fall*soil
    for k in range(n-1):
        t, g = top[k:k+2], foot[k:k+2]
        o = (f-b)[k:k+2].mean(0)
        o = np.array([o[0], 0, o[1]])
        m = max(int(np.ceil(np.linalg.norm(f[k+1]-f[k])/2.5)), 1)          # joints every 2.5 m or so
        for j in range(m):
            u, w = j/m, (j+1)/m
            L = lambda q, a: q[k]*(1-a)+q[k+1]*a
            T = lambda q, a: q[0]*(1-a)+q[1]*a
            S.quad(v(L(f, u), T(g, u)-bury), v(L(f, w), T(g, w)-bury), v(L(f, w), T(t, w)-cap), v(L(f, u), T(t, u)-cap), o, WALL)
            S.quad(v(L(b, u), T(t, u)-.5), v(L(b, w), T(t, w)-.5), v(L(b, w), T(t, w)-cap), v(L(b, u), T(t, u)-cap), -o, WALL)
            S.quad(v(L(f0, u), T(t, u)-cap), v(L(f0, w), T(t, w)-cap), v(L(f0, w), T(t, w)), v(L(f0, u), T(t, u)), o, CAP)
            S.quad(v(L(b0, u), T(t, u)-cap), v(L(b0, w), T(t, w)-cap), v(L(b0, w), T(t, w)), v(L(b0, u), T(t, u)), -o, CAP)
            S.quad(v(L(f0, u), T(t, u)), v(L(f0, w), T(t, w)), v(L(b0, w), T(t, w)), v(L(b0, u), T(t, u)), UP, CAP)
            S.quad(v(L(f0, u), T(t, u)-cap), v(L(f0, w), T(t, w)-cap), v(L(f, w), T(t, w)-cap), v(L(f, u), T(t, u)-cap), -UP, CAP)
            if soil is not None:
                S.quad(v(L(b, u), T(t, u)-cap-.02), v(L(b, w), T(t, w)-cap-.02), v(L(rear, w), T(ry[k:k+2], w)), v(L(rear, u), T(ry[k:k+2], u)), UP, SOIL)
    for k, s in ((0, -1), (n-1, 1)):
        d = (f[1]-f[0] if k == 0 else f[-1]-f[-2])*s
        d = np.array([d[0], 0, d[1]])
        S.quad(v(f[k], foot[k]-bury), v(b[k], foot[k]-bury), v(b[k], top[k]-cap), v(f[k], top[k]-cap), d, WALL)
        S.quad(v(f0[k], top[k]-cap), v(b0[k], top[k]-cap), v(b0[k], top[k]), v(f0[k], top[k]), d, CAP)
    return None if soil is None else (b, np.asarray(top)-cap-.02, rear, ry)
