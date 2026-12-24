"""Geometry of a house from a few roofs.

A house is a list of Bodies. A Body is a convex plan (its eaves line), a roof
that is the lowest of a few planes, a thickness, and walls that stand inside
the eaves. Bodies may overlap in any way: where they do, the higher roof is
the one that is seen, walls are cut by the roofs of the others, and valleys
appear where two roofs meet. So a dormer, a cross gable, a porch or a bay is
one more Body and nothing has to be cut by hand.

Web metres: x east, y up, z south. Plan points are (x, z).
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, LineString, box
from shapely.ops import unary_union

EPS = 1e-6
PLASTER, GLASS, METAL, ROOF, STONE, TIMBER, GRANITE, BRICK = range(8)
CLAD, SHINGLE, SHAKE = 12, 13, 14


def rgb(c, k=1.): return tuple(min(255, max(0, int(round(v * k)))) for v in c)


def ink(colour, kind, look=0, k=1.):
    """sRGB + kind byte. Kinds 12 to 14 carry their pattern in the lowest bit
    of red (1), green (2) and blue (4), so those bits are the same on every
    corner of a face whatever its shade."""
    c = rgb(colour, k)
    if kind in (CLAD, SHINGLE, SHAKE): c = tuple((v & 254) | (look >> i & 1) for i, v in enumerate(c))
    return (*c, kind)


def shaded(fin, k):
    """The same finish, k times as bright, with the pattern bits kept."""
    look = sum((fin[i] & 1) << i for i in range(3))
    return ink(fin[:3], fin[3], look, k)


class Soup:
    """Triangles with one normal per corner."""
    def __init__(self): self.p, self.n, self.f, self.t, self.size = [], [], [], [], 0

    def add(self, p, n, f, t):
        p = np.asarray(p, float).reshape(-1, 3); t = np.asarray(t, int).reshape(-1, 3); m = len(p)
        n = np.broadcast_to(np.asarray(n, float), (m, 3)); f = np.broadcast_to(np.asarray(f, float), (m, 4))
        a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]; g = np.cross(b - a, c - a)
        keep = np.einsum('ij,ij->i', g, g) > 1e-10; t, g = t[keep], g[keep]
        if not len(t): return
        turn = np.einsum('ij,ij->i', g, n[t[:, 0]]) < 0; t = t.copy(); t[turn] = t[turn][:, ::-1]
        self.p.append(p); self.n.append(n.copy()); self.f.append(f.copy()); self.t.append(t + self.size); self.size += m

    def face(self, p, f, n=None):
        """A flat convex polygon; the normal is worked out if not given."""
        p = np.asarray(p, float)
        if n is None:
            n = np.zeros(3)
            for i in range(1, len(p) - 1): n = n + np.cross(p[i] - p[0], p[i + 1] - p[0])
            n = n / max(1e-12, np.linalg.norm(n))
        self.add(p, n, f, [(0, i, i + 1) for i in range(1, len(p) - 1)])

    def box(self, o, u, v, w, f, sides='uUvVwW'):
        """A box from corner o along three edge vectors. sides: which faces, small = at o, capital = opposite."""
        o, u, v, w = (np.asarray(q, float) for q in (o, u, v, w)); c = o + (u + v + w) / 2
        for key, a, b, d in (('u', v, w, u), ('v', u, w, v), ('w', u, v, w)):
            n = np.cross(a, b); n = n / np.linalg.norm(n); n = n * np.sign(n @ d)
            if key in sides: self.face([o, o + a, o + a + b, o + b], f, -n)
            if key.upper() in sides: self.face([o + d, o + d + a, o + d + a + b, o + d + b], f, n)

    def region(self, poly, lift, n, f):
        """Any flat polygon with holes, given in two of its own coordinates."""
        for q in pieces(poly):
            t = shapely.constrained_delaunay_triangles(q)
            xy = shapely.get_coordinates(t).reshape(-1, 4, 2)[:, :3].reshape(-1, 2)
            if not len(xy): continue
            key, first, back = np.unique(np.round(xy, 4), axis=0, return_index=True, return_inverse=True)
            xy = xy[first]; fin = np.array([f(a, b) for a, b in xy]) if callable(f) else f
            self.add(lift(xy), n, fin, back.reshape(-1, 3))

    def arrays(self):
        p, n, f, t = (np.concatenate(q) for q in (self.p, self.n, self.f, self.t))
        brick = f[:, 3] == BRICK; grey = f[brick, :3] @ np.array([[.3], [.59], [.11]]); f[brick, :3] = f[brick, :3] * .64 + grey * .23   # fired clay, not paint
        used = np.unique(t); m = np.zeros(len(p), int); m[used] = np.arange(len(used))
        return dict(xyz=p[used].astype('f4'), n=n[used].astype('f4'), finish=np.clip(np.round(f[used]), 0, 255).astype('u1'), tri=m[t].astype('i4'))


def pieces(g, least=2e-3):
    if g.is_empty: return []
    if g.geom_type == 'Polygon': return [g] if g.area > least else []
    return [q for h in getattr(g, 'geoms', []) for q in pieces(h, least)]


def lines(g, least=.05):
    if g.is_empty: return []
    if g.geom_type == 'LineString': return [np.array(g.coords)] if g.length > least else []
    return [q for h in getattr(g, 'geoms', []) for q in lines(h, least)]


def clip(poly, h):
    """Keeps the part of a convex ring (n,2) where h[0]*x + h[1]*z + h[2] >= 0."""
    if len(poly) < 3: return poly
    d = poly @ h[:2] + h[2]; out = []
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        if d[i] >= 0: out.append(poly[i])
        if (d[i] > 0) != (d[j] > 0) and abs(d[i] - d[j]) > 1e-12: out.append(poly[i] + (poly[j] - poly[i]) * d[i] / (d[i] - d[j]))
    return np.array(out) if len(out) > 2 else np.zeros((0, 2))


def area(r): return 0. if len(r) < 3 else .5 * abs(np.dot(r[:, 0], np.roll(r[:, 1], -1)) - np.dot(r[:, 1], np.roll(r[:, 0], -1)))


def inset(ring, by):
    """Moves every edge of a convex ring inwards by its own distance."""
    n = len(ring); by = np.broadcast_to(by, n).astype(float); c = ring.mean(0); L = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]; t = (b - a) / np.linalg.norm(b - a); m = np.array([t[1], -t[0]])
        if m @ (c - a) < 0: m = -m
        L.append((m[0], m[1], -(m @ a) - by[i]))
    out = []
    for i in range(n):
        p, q = L[i - 1], L[i]; d = p[0] * q[1] - p[1] * q[0]
        out.append([(-p[2] * q[1] + p[1] * q[2]) / d, (-p[0] * q[2] + p[2] * q[0]) / d])
    return np.array(out)


class Body:
    """name; foot: eaves ring; planes: rows (a,b,c), y = a x + b z + c, lowest wins;
    over: overhang per edge; base: foot of the walls; t: thickness of the roof;
    roof, fascia, soffit: finishes; wall: Skin or None (posts);
    parapet: roof lies this far below the wall top; ghost: no roof of its own;
    gutter: finish or None; cap: finish of ridge caps or None."""
    def __init__(self, name, foot, planes, over, base, t=.2, roof=None, fascia=None, soffit=None, wall=None,
                 parapet=0., coping=None, ghost=False, gutter=None, cap=None, under=False, valley=None, trim=.0):
        self.name, self.foot, self.planes = name, np.asarray(foot, float), np.atleast_2d(np.asarray(planes, float))
        self.over = np.broadcast_to(over, len(self.foot)).astype(float); self.ring = inset(self.foot, self.over)
        self.base, self.t, self.roof, self.fascia, self.soffit, self.wall = base, t, roof, fascia, soffit or fascia, wall
        self.parapet, self.coping, self.ghost, self.gutter, self.cap, self.under, self.valley = parapet, coping, ghost, gutter, cap, under, valley
        self.solid = wall is not None; self.holes = {}; self.bands = {}
        self.bounds = (*self.foot.min(0), *self.foot.max(0))

    def y(self, p): p = np.asarray(p, float); return (p[..., :1] * self.planes[:, 0] + p[..., 1:2] * self.planes[:, 1] + self.planes[:, 2]).min(-1)

    def cells(self, ring=None):
        """The plan of every roof plane, as convex rings."""
        out = []
        for i, a in enumerate(self.planes):
            r = self.foot if ring is None else ring
            for j, b in enumerate(self.planes):
                if i != j: r = clip(r, b - a + np.array([0, 0, 1e-9 * (j - i)]))
            out.append(r)
        return out

    def edge(self, i, wall=True):
        r = self.ring if wall else self.foot; a, b = r[i], r[(i + 1) % len(r)]; l = float(np.linalg.norm(b - a)); t = (b - a) / l
        n = np.array([t[1], -t[0]])
        if n @ (r.mean(0) - a) > 0: n = -n
        return a, t, n, l

    def along(self, a, t, l, drop=0.):
        """The roof over a line as a polyline (s, y)."""
        k = np.c_[self.planes[:, 0] * t[0] + self.planes[:, 1] * t[1], self.planes[:, 0] * a[0] + self.planes[:, 1] * a[1] + self.planes[:, 2]]
        s = {0., l}
        for i in range(len(k)):
            for j in range(i):
                if abs(k[i, 0] - k[j, 0]) > 1e-9:
                    q = (k[j, 1] - k[i, 1]) / (k[i, 0] - k[j, 0])
                    if EPS < q < l - EPS: s.add(float(q))
        s = sorted(s); y = [float((k[:, 0] * q + k[:, 1]).min()) - drop for q in s]
        keep = [0] + [i for i in range(1, len(s) - 1) if abs((y[i + 1] - y[i - 1]) * (s[i] - s[i - 1]) - (y[i] - y[i - 1]) * (s[i + 1] - s[i - 1])) > 1e-6] + [len(s) - 1]
        return [(s[i], y[i]) for i in keep]


def inside(ring, a, t, l, grow=0.):
    """Interval of the line a + t s that runs inside a convex ring."""
    r = inset(ring, -grow) if grow else ring; lo, hi = -1e9, 1e9; c = r.mean(0)
    for i in range(len(r)):
        p, q = r[i], r[(i + 1) % len(r)]; e = q - p; m = np.array([e[1], -e[0]]); m = m / np.linalg.norm(m)
        if m @ (c - p) < 0: m = -m
        d, g = m @ (a - p), m @ t
        if abs(g) < 1e-9:
            if d < 0: return None
        elif g > 0: lo = max(lo, -d / g)
        else: hi = min(hi, -d / g)
    lo, hi = max(lo, 0.), min(hi, l)
    return (lo, hi) if hi - lo > 1e-4 else None


class House:
    def __init__(self, bodies, ground):
        self.bodies, self.ground = bodies, ground; self.index = {b.name: i for i, b in enumerate(bodies)}; self._wall = {}
        self.floor = min((b.base for b in bodies), default=1e9)

    def __getitem__(self, name): return self.bodies[self.index[name]]

    def add(self, body): self.index[body.name] = len(self.bodies); self.bodies.append(body); self._wall.clear(); return body

    def cover(self, k, drop=0., line=None):
        """What the walls and roofs of the others hide of body k in plan (drop = below its roof)."""
        b = self.bodies[k]; out = []
        for j, o in enumerate(self.bodies):
            if j == k or not o.solid or not near(o, b) or (o.ghost and not drop): continue
            tie = 1e-4 if j < k else -1e-4
            if b.ghost or o.ghost: tie = 1e-4
            for p in b.planes:
                r = o.ring
                for q in o.planes: r = clip(r, q - p + np.array([0, 0, tie + drop]))
                if area(r) > 1e-4: out.append(Polygon(r))
        return unary_union(out) if out else Polygon()

    def strip(self, k, i, wall=True, top=0., low=None):
        """Edge i of body k as seen polygon in (along, height): the wall, or the edge of the roof."""
        b = self.bodies[k]; a, t, n, l = b.edge(i, wall); roof = b.along(a, t, l, top)
        foot = [(0., b.base), (l, b.base)] if low is None else [(s, y + top - low) for s, y in roof]
        q = Polygon(foot + roof[::-1])
        if not q.is_valid or q.area < 1e-4: return Polygon(), a, t, n, l
        for j, o in enumerate(self.bodies):
            if j == k or not o.solid or not near(o, b): continue
            h = inside(o.ring, a, t, l, 1e-3 if j < k else -1e-3)
            if not h: continue
            up = [(s + h[0], y) for s, y in o.along(a + t * h[0], t, h[1] - h[0], .02)]; dn = min(o.base, *(y for _, y in up)) if o.base < b.base + 1 else o.base
            q = q.difference(Polygon([(h[0], dn - 5 if o.base <= b.base + .01 else dn), (h[1], dn - 5 if o.base <= b.base + .01 else dn)] + up[::-1]))
        return q, a, t, n, l

    def wall(self, name, i):
        key = (name, i)
        if key not in self._wall: self._wall[key] = self.strip(self.index[name], i, True, self[name].t if not self[name].parapet else 0.)
        return self._wall[key]

    def opening(self, name, i, s, y, w, h, build, margin=.1, force=False, **more):
        """Cuts a hole into a wall if it fits. s = middle along the wall, y = sill."""
        q, a, t, n, l = self.wall(name, i); r = box(s - w / 2, y, s + w / 2, y + h); b = self[name]
        if not force and not q.contains(r.buffer(margin, join_style=2)): return None
        for o in b.holes.get(i, []):
            if o['rect'].buffer(.12, join_style=2).intersects(r): return None
        g = [self.ground(*(a + t * q)) for q in (s - w / 2, s - w / 4, s, s + w / 4, s + w / 2)]
        if more.get('dry', .44) is not None and y < max(g) + more.get('dry', .44): return None
        o = dict(rect=r, s=s, y=y, w=w, h=h, build=build, wall=(name, i), a=a, t=t, n=n, **more); b.holes.setdefault(i, []).append(o); return o

    # ---- into triangles ----

    def roofs(self, soup, near_):
        for k, b in enumerate(self.bodies):
            if b.ghost or b.roof is None: continue
            hide = self.cover(k); ring = b.foot if not b.parapet else inset(b.foot, .24); cells = b.cells(ring)
            seen = [Polygon(r).difference(hide) if area(r) > 1e-3 else Polygon() for r in cells]
            valleys = [[] for _ in cells]
            if near_ and b.valley:
                for j, o in enumerate(self.bodies):
                    if j == k or o.ghost or not o.solid or not near(o, b): continue
                    for r, p, w, row in zip(cells, b.planes, seen, valleys):
                        if w.is_empty: continue
                        for s, q in zip(o.cells(), o.planes):
                            v = meet(p, q, r, s)
                            if v is not None: row += [LineString(e).buffer(.055, cap_style=2) for e in lines(both(v, w.boundary.buffer(.02)), .25)]
            for p, q, gut in zip(b.planes, seen, valleys):
                if q.is_empty: continue
                gut = unary_union(gut) if gut else None
                n = np.array([-p[0], 1, -p[1]]); n = n / np.linalg.norm(n); lift = lambda v, p=p, d=b.parapet: np.c_[v[:, 0], v @ p[:2] + p[2] - d, v[:, 1]]
                if gut is not None and q.intersects(gut):
                    mix = shapely.node(shapely.union_all([q.boundary, gut.intersection(q).boundary]))
                    a, c = noded(q.difference(gut)), noded(q.intersection(gut)); a, c = weld([a, c]); soup.region(a, lift, n, b.roof); soup.region(c, lift, n, b.valley)
                else: soup.region(q, lift, n, b.roof)
            if b.parapet:
                rim = Polygon(b.foot).buffer(.03, join_style=2).difference(Polygon(ring)); y = float(b.planes[0, 2]) + .04
                soup.region(rim.difference(hide), lambda v: np.c_[v[:, 0], np.full(len(v), y), v[:, 1]], (0, 1, 0), b.coping or b.fascia)
                for side, r0, y0 in ((-1, ring, y - b.parapet - .05), (1, np.array(Polygon(b.foot).buffer(.03, join_style=2).exterior.coords)[:-1], y - .12)):
                    if side > 0 and not near_: continue
                    c = r0.mean(0)
                    for i in range(len(r0)):
                        a, e = r0[i], r0[(i + 1) % len(r0)]; m = np.array([e[1] - a[1], a[0] - e[0]]); m = m / np.linalg.norm(m); m = m if m @ (a - c) * side > 0 else -m
                        for u, v in cutline(a, e, hide): soup.face([(u[0], y0, u[1]), (v[0], y0, v[1]), (v[0], y, v[1]), (u[0], y, u[1])], b.wall.top(b) if side < 0 else (b.coping or b.fascia), (m[0], 0, m[1]))
                continue
            # The edge of the roof, its underside and the gutter
            for i in range(len(b.foot)):
                q, a, t, n, l = self.strip(k, i, False, 0., b.t)
                if q.is_empty: continue
                at = lambda v, a=a, t=t, o=0., n=n: np.c_[a[0] + t[0] * v[:, 0] + n[0] * o, v[:, 1], a[1] + t[1] * v[:, 0] + n[1] * o]
                soup.region(q, at, (n[0], 0, n[1]), b.fascia)
                edge = b.along(a, t, l); level = abs(edge[0][1] - edge[-1][1]) < .02 and len(edge) == 2
                if near_ and level and b.gutter:
                    top = edge[0][1]; band = q.intersection(box(-1, top - .1, l + 1, top - .02))
                    for g in pieces(band):
                        s0, _, s1, _ = g.bounds
                        if s1 - s0 < .4: continue
                        P = lambda s, y, o: (a[0] + t[0] * s + n[0] * o, y, a[1] + t[1] * s + n[1] * o); g0, g1, w = top - .015, top - .135, .115
                        soup.face([P(s0, g0, w), P(s1, g0, w), P(s1, g1, w * .8), P(s0, g1, w * .8)], b.gutter)
                        soup.face([P(s0, g1, 0), P(s1, g1, 0), P(s1, g1, w * .8), P(s0, g1, w * .8)], b.gutter, (0, -1, 0))
                        soup.face([P(s0, g0 - .03, 0), P(s1, g0 - .03, 0), P(s1, g0 - .03, w), P(s0, g0 - .03, w)], (52, 50, 44, 0), (0, 1, 0))
                        for s, d in ((s0, -1), (s1, 1)): soup.face([P(s, g0, 0), P(s, g0, w), P(s, g1, w * .8), P(s, g1, 0)], b.gutter, (t[0] * d, 0, t[1] * d))
                        b.holes.setdefault('gutters', []).append((i, s0, s1, top))
            if near_ and b.soffit and (b.under or b.over.max() > .04):
                low = Polygon(b.foot) if b.under else Polygon(b.foot).difference(Polygon(b.ring)); low = low.difference(self.cover(k, b.t))
                for p, r in zip(b.planes, b.cells()):
                    if area(r) < 1e-3: continue
                    n = -np.array([-p[0], 1, -p[1]]); n = n / np.linalg.norm(n)
                    soup.region(Polygon(r).intersection(low), lambda v, p=p: np.c_[v[:, 0], v @ p[:2] + p[2] - b.t, v[:, 1]], n, b.soffit)
            if near_ and b.cap:
                for i in range(len(cells)):
                    for j in range(i):
                        if seen[i].is_empty or seen[j].is_empty: continue
                        for v in lines(seen[i].buffer(1e-5).intersection(seen[j].buffer(1e-5)).intersection(cutter(cells[i], cells[j], b.planes[i], b.planes[j])), .3):
                            u, w = v[0], v[-1]; e = (w - u) / np.linalg.norm(w - u); m = np.array([e[1], -e[0]])
                            for q in (b.planes[i], b.planes[j]):
                                other = b.planes[j] if q is b.planes[i] else b.planes[i]; s = m if (other - q)[:2] @ m > 0 else -m; o = u + s * .14, w + s * .14
                                Y = lambda p, d: (p[0], p @ q[:2] + q[2] + d, p[1]); nn = np.array([-q[0], 1, -q[1]]); nn = nn / np.linalg.norm(nn)
                                soup.face([Y(u, .034), Y(w, .034), Y(o[1], .022), Y(o[0], .022)], b.cap, nn)

    def walls(self, soup, near_):
        for k, b in enumerate(self.bodies):
            if b.wall is None: continue
            for i in range(len(b.ring)):
                q, a, t, n, l = self.wall(b.name, i)
                if not near_ and not b.parapet:
                    q = self.strip(k, i, True, .02)[0]
                if q.is_empty: continue
                holes = b.holes.get(i, []) if near_ else []   # from afar doors and windows are pictures on a whole wall
                cut_ = unary_union([o['rect'] for o in holes]) if holes else Polygon()
                g = [(s, self.ground(*(a + t * s))) for s in np.linspace(0, l, max(2, int(l / 4) + 1) if near_ else 2)]
                parts = b.wall.bands(b, i, l, g, near_)
                if holes: parts = self.drips(q, holes, cut_, parts)
                for s, y in getattr(self, 'glows', {}).get((b.name, i), []) if near_ else []: parts = self.pool(s, y, parts)
                polys = [less(both(q, z), cut_) for z, _ in parts]
                polys = weld([noded(p) for p in polys])
                for p, (z, fin) in zip(polys, parts):
                    soup.region(p, lambda v: np.c_[a[0] + t[0] * v[:, 0], v[:, 1], a[1] + t[1] * v[:, 0]], (n[0], 0, n[1]), fin)

    def drips(self, q, holes, cut_, parts):
        """What runs off the ends of every third sill or so: a narrow wedge of the
        wall, dark at the top and lost in it at the edges and below."""
        out, done, extra = [], [], []; free = less(q, cut_.buffer(.03))
        for o in holes:
            if 'sash' not in o or o['w'] < .5: continue
            k = int(abs(o['s'] * 1931 + o['y'] * 877 + o['w'] * 389 + self.floor * 71)); e = o['w'] / 2 + (.09 if k % 2 else .02)
            for m in (-1, 1):
                r = (k // (3 if m > 0 else 7)) % 11
                if r > 3: continue
                s, y, w, l = o['s'] + m * e, o['y'] - .045, .07 + .012 * r, .45 + .22 * r; p = Polygon([(s - w, y), (s, y), (s + w, y), (s + .01 * m, y - l)])
                if not free.contains(p) or any(p.distance(d) < .05 for d in done): continue
                f = next((f for z, f in parts if z.buffer(-.02).contains(p)), None)
                if f is None: continue
                def c(u, v, f=f, s=s, y=y):
                    g = f(u, v) if callable(f) else f; return shaded(g, .80) if abs(u - s) < .002 and abs(v - y) < .002 else g
                done.append(p); extra.append((p, c))
        if not done: return parts
        return [(less(z, unary_union(done)), f) for z, f in parts] + extra

    def pool(self, s, y, parts):
        """Corners round a lamp on the wall, or its light finds no place to stay."""
        for r in (2.1, 1.1, .5):
            z = Polygon([(s + r * math.cos(k * math.pi / 3), y - .1 + r * math.sin(k * math.pi / 3)) for k in range(6)]); out = []
            for q, f in parts:
                a = both(q, z)
                if a.is_empty or a.area < .02: out.append((q, f)); continue
                out += [(a, f), (less(q, z), f)]
            parts = [(q, f) for q, f in out if not q.is_empty]
        return parts

    def outline(self):
        """Plan of everything that stands on the ground."""
        return unary_union([Polygon(b.ring) for b in self.bodies if b.solid and b.base <= self.floor + .8])


def near(a, b): return a.bounds[0] < b.bounds[2] + 1 and a.bounds[2] > b.bounds[0] - 1 and a.bounds[1] < b.bounds[3] + 1 and a.bounds[3] > b.bounds[1] - 1


def cutline(a, b, hide):
    q = LineString([a, b]); q = q.difference(hide) if not hide.is_empty else q
    return [(v[0], v[-1]) for v in lines(q)]


def meet(p, q, r, s):
    """The line where planes p and q meet, inside both rings, if water runs into it."""
    d = p - q; g = np.hypot(*d[:2])
    if g < 1e-6 or area(r) < 1e-3 or area(s) < 1e-3: return None
    o = -d[2] * d[:2] / g ** 2; e = np.array([-d[1], d[0]]) / g; line = LineString([o - e * 5e3, o + e * 5e3])
    v = line.intersection(Polygon(r)).intersection(Polygon(s))
    return v if v.geom_type == 'LineString' and v.length > .3 else None


def cutter(r, s, p, q):
    """A thin plan strip along the line where two planes of one roof meet."""
    d = p - q; g = np.hypot(*d[:2])
    if g < 1e-6: return Polygon()
    o = -d[2] * d[:2] / g ** 2; e = np.array([-d[1], d[0]]) / g; c = (r.mean(0) + s.mean(0)) / 2; o = o + e * ((c - o) @ e)
    return LineString([o - e * 100, o + e * 100])


def both(a, b):
    """Intersection that survives corners lying almost on each other."""
    try: return a.intersection(b)
    except shapely.errors.GEOSException: return shapely.intersection(a.buffer(0), b.buffer(0), grid_size=1e-4)


def less(a, b):
    try: return a.difference(b)
    except shapely.errors.GEOSException: return shapely.difference(a.buffer(0), b.buffer(0), grid_size=1e-4)


def noded(g): return shapely.set_precision(g, 1e-4) if not g.is_empty else g


def weld(polys):
    """Puts the corners of every polygon on the edges of its neighbours, so
    that no hairline of sky shows between two finishes."""
    pts = [shapely.get_coordinates(p) for p in polys if not p.is_empty]
    if not pts: return polys
    P = np.unique(np.round(np.concatenate(pts), 4), axis=0)
    def ring(c):
        c = np.asarray(c)[:-1]; out = []
        for i in range(len(c)):
            a, b = c[i], c[(i + 1) % len(c)]; out.append(a); e = b - a; l = np.hypot(*e)
            if l < 1e-6: continue
            e = e / l; r = P - a; s = r @ e; d = np.abs(r[:, 0] * e[1] - r[:, 1] * e[0]); m = (d < 2e-4) & (s > 1e-3) & (s < l - 1e-3)
            if m.any(): out.extend(P[m][np.argsort(s[m])])
        return out
    res = []
    for p in polys:
        q = [Polygon(ring(r.exterior.coords), [ring(h.coords) for h in r.interiors]) for r in pieces(p)]
        res.append(shapely.MultiPolygon([x for x in q if x.area > 1e-3]) if q else Polygon())
    return res


# ---- plans and roofs ----

class Frame:
    """a along the street front (to the right when one looks at the house from
    the street), d towards the street, origin in the middle of the plan."""
    def __init__(self, c, front):
        self.c = np.asarray(c, float); self.f = np.asarray(front, float); self.r = np.array([self.f[1], -self.f[0]])

    def at(self, a, d): return self.c + self.r * a + self.f * d

    def rect(self, a0, a1, d0, d1): return np.array([self.at(a0, d1), self.at(a1, d1), self.at(a1, d0), self.at(a0, d0)])   # edges: front, right, back, left

    def plane(self, ga, gd, y, a, d):
        """Height y at (a, d), rising ga per metre along a and gd per metre along d."""
        g = self.r * ga + self.f * gd; return np.array([g[0], g[1], y - g @ self.at(a, d)])


FRONT, RIGHT, BACK, LEFT = range(4)


def roof(fr, a0, a1, d0, d1, form, eave, ridge, axis='a', cap=0., clipped=0., steep=1.6):
    """Planes over a rectangle. axis: the direction of the ridge."""
    ca, cd = (a0 + a1) / 2, (d0 + d1) / 2; P = fr.plane; h = ridge - eave
    if form == 'flat' or h < .02: return [P(0, 0, eave, ca, cd)]
    if axis == 'a': half = (d1 - d0) / 2; long = [P(0, -h / half, eave, ca, d1), P(0, h / half, eave, ca, d0)]; ends = [(a1, -1), (a0, 1)]; mk = lambda e, s, g, y: P(s * g, 0, y, e, cd); L = a1 - a0
    else: half = (a1 - a0) / 2; long = [P(-h / half, 0, eave, a1, cd), P(h / half, 0, eave, a0, cd)]; ends = [(d1, -1), (d0, 1)]; mk = lambda e, s, g, y: P(0, s * g, y, ca, e); L = d1 - d0
    if form == 'gable': return long + ([mk(e, s, steep, ridge - clipped) for e, s in ends] if clipped else [])
    if form == 'shedf': return [P(0, -h / (d1 - d0), eave, ca, d1)]
    if form == 'shedb': return [P(0, h / (d1 - d0), eave, ca, d0)]
    if form == 'gambrel':
        low, high = 1.7, .42; k = h * .68; run = k / low; g = [mk0 for mk0 in ()]
        rest = (h - k) / (half - run)
        if axis == 'a': return [P(0, -low, eave, ca, d1), P(0, low, eave, ca, d0), P(0, -rest, eave + k, ca, d1 - run), P(0, rest, eave + k, ca, d0 + run)]
        return [P(-low, 0, eave, a1, cd), P(low, 0, eave, a0, cd), P(-rest, 0, eave + k, a1 - run, cd), P(rest, 0, eave + k, a0 + run, cd)]
    run = cap or min(half, L / 2); g = h / run
    if axis == 'a': long = [P(0, -g, eave, ca, d1), P(0, g, eave, ca, d0)]
    else: long = [P(-g, 0, eave, a1, cd), P(g, 0, eave, a0, cd)]
    planes = long + [mk(e, s, g, eave) for e, s in ends]
    if run < half - .05: planes.append(P(0, 0, ridge, ca, cd))
    return planes
