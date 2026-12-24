"""Parts of the village buildings: walls with openings, windows, balconies, shop fronts, roofs.

Everything is made in the building's own frame: a along its long side, b across, y up from the building's datum, metres.
A wall runs from p0 to p1 and looks to the side where (-tb, ta) points, t being its direction: seen from the street it runs
from left to right. A wall is painted like a picture (paint, hole) and cut into as few rectangles as possible at the end,
once finely for the near version and once coarsely for the far one. So both always show the same colours and windows.
"""
import json, math, os, sys
import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box as sbox
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'load'))
import outer_codec as oc

K = oc.KINDS
UP, DOWN = np.array([0, 1., 0]), np.array([0, -1., 0])


class Skin:
    """Colour (sRGB), kind and, for kinds 12 to 14, the pattern of gate/skins.md."""
    def __init__(self, rgb, kind='plaster', look=0, dirt=1.):
        self.rgb = np.asarray(rgb, float); self.kind = K[kind] if isinstance(kind, str) else kind; self.look = look; self.dirt = dirt
        self.key = (*self.rgb, self.kind, look, dirt)

    def tone(self, f, warm=0):
        return Skin((self.rgb * f + np.array([warm, 0, -warm])).clip(4, 250), self.kind, self.look, self.dirt)


def ink(rgb, kind, look):
    """n x 4 bytes. The lowest bit of red, green and blue names the pattern of kinds 12 to 14."""
    rgb = np.asarray(rgb, float)
    if kind == 7: rgb = rgb.reshape(-1, 3) * .7 + rgb.reshape(-1, 3) @ np.array([[.3], [.59], [.11]]) * .22          # fired clay, not paint
    c = np.round(rgb).clip(0, 255).astype(np.uint8).reshape(-1, 3)
    if kind in (12, 13, 14):
        c = c & 0xFE
        for i in range(3): c[:, i] |= look >> i & 1
    return np.concatenate([c, np.full((len(c), 1), kind, np.uint8)], 1)


def noise(x, y, z, size, seed=0):
    """Smooth noise -1..1 in space, cells of the given size."""
    p = np.stack([np.asarray(x, float), np.asarray(y, float), np.asarray(z, float)], -1) / size
    i = np.floor(p).astype(np.int64); f = p - i; f = f * f * (3 - 2 * f); out = 0.
    for a in range(8):
        d = np.array([a & 1, a >> 1 & 1, a >> 2 & 1]); q = i + d
        h = (q[..., 0] * 73856093 ^ q[..., 1] * 19349663 ^ q[..., 2] * 83492791 ^ seed * 2654435761) & 0x7fffffff
        h = (h ^ h >> 13) * 1274126177 & 0x7fffffff
        out = out + (h % 4096 / 2047.5 - 1) * np.prod(np.where(d, f, 1 - f), -1)
    return out


class Geo:
    def __init__(self): self.P, self.N, self.C, self.T, self.n = [], [], [], [], 0

    def add(self, pts, normal, finish, tri):
        pts = np.asarray(pts, float).reshape(-1, 3); m = len(pts)
        self.P.append(pts); self.N.append(np.broadcast_to(np.asarray(normal, float), (m, 3)).copy()); self.C.append(np.asarray(finish, np.uint8).reshape(m, 4))
        self.T.append(np.asarray(tri, int).reshape(-1, 3) + self.n); self.n += m

    @property
    def triangles(self): return sum(len(t) for t in self.T)

    def arrays(self):
        if not self.n: return oc.empty()
        p, t = np.concatenate(self.P), np.concatenate(self.T); a = np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1)      # without slivers
        return dict(xyz=p, n=np.concatenate(self.N), finish=np.concatenate(self.C), tri=t[a > 1e-4])


class Building:
    def __init__(self, id, x, z, turn, base, ground=None, seed=None, no_near_shade=False):
        """ground(a, b) -> height over the datum, in the building's frame (arrays)."""
        self.id, self.x, self.z, self.base = id, x, z, base
        r = math.radians(turn); self.c, self.s = math.cos(r), math.sin(r)
        self.near, self.far = Geo(), Geo()
        self.seed = seed if seed is not None else sum(ord(q) * (i + 3) for i, q in enumerate(id))
        self.rng = np.random.default_rng(self.seed)
        self.ground = ground or (lambda a, b: np.zeros(np.shape(a)))
        self.outlines, self.walls, self.ramps, self.lamps, self.doors = [], [], [], [], []
        self.where = 'both'                      # 'near', 'far' or 'both': where faces go

    # -------------------------------------------------------- single faces
    def entry(self, W, s, y, g, w=1., main=True):
        """Remembers a door for those who build paths: where the steps end, the way out, the width."""
        run = max(0., (y - g)) / .175 * .29 + (1.4 if y - g > .08 else .3); q = self.world(W.at(s, y, 0))[0]; f = self.world(W.at(s, g, run))[0]; n = self.turn((W.n[0], 0, W.n[1]))[0]
        self.doors.append(dict(id=self.id, x=round(float(q[0]), 2), z=round(float(q[2]), 2), y=round(float(q[1]), 2), foot=[round(float(f[0]), 2), round(float(f[2]), 2)], out=[round(float(n[0]), 3), round(float(n[2]), 3)], width=round(w, 2), main=main))

    def lantern(self, p, power=.3):
        """A lamp of the house that lights walls and ground near it at dusk and at night: local point, strength (1 = street lantern)."""
        q = self.world(p)[0]; h = p[1] - float(self.ground(np.array([p[0]]), np.array([p[2]]))[0]); self.lamps.append([round(float(v), 2) for v in (*q, max(h, .5), power)])

    def world(self, p):
        p = np.asarray(p, float).reshape(-1, 3)
        return np.stack([self.x + p[:, 0] * self.c - p[:, 2] * self.s, self.base + p[:, 1], self.z + p[:, 0] * self.s + p[:, 2] * self.c], 1)

    def turn(self, n):
        n = np.asarray(n, float).reshape(-1, 3)
        return np.stack([n[:, 0] * self.c - n[:, 2] * self.s, n[:, 1], n[:, 0] * self.s + n[:, 2] * self.c], 1)

    def shade(self, p, n, dirt=1., foot=None):
        """Weather: earth thrown up at the foot, broad cloudy patches, a little green to the north and near the ground."""
        p = np.asarray(p, float).reshape(-1, 3)
        h = p[:, 1] - self.ground(p[:, 0], p[:, 2])
        foot = np.clip(1 - h / .75, 0, 1) ** 1.5 if foot is None else np.asarray(foot, float)
        w = self.world(p)
        f = 1 + dirt * (.055 * noise(w[:, 0], w[:, 1], w[:, 2], 5.3, self.seed) + .04 * noise(w[:, 0], w[:, 1], w[:, 2], 1.7, 7))
        f = f * (1 - .30 * dirt * foot)
        c = np.repeat(f[:, None], 3, 1)
        nw = self.turn(n)[:, 2]                     # z south: negative looks north
        moss = foot * dirt * np.clip(.3 - nw, 0, 1)
        c *= 1 - moss[:, None] * np.array([.12, .02, .16])
        return c

    def face(self, pts, skin, n=None, tone=None, tri=None, where=None, plain=False, foot=None):
        """A flat face, corners counter-clockwise from outside. tone: a factor, one per corner. foot: how much earth is on each corner."""
        p = np.asarray(pts, float).reshape(-1, 3)
        if n is None:
            q = np.roll(p, -1, 0)
            n = np.array([((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])).sum(), ((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])).sum(), ((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1])).sum()])
            n = n / max(np.linalg.norm(n), 1e-9)
        n = np.asarray(n, float)
        if tri is None: tri = [(0, i, i + 1) for i in range(1, len(p) - 1)]
        c = np.repeat(skin.rgb[None], len(p), 0)
        if tone is not None: c = c * np.asarray(tone, float).reshape(-1, 1)
        if not plain and skin.kind != 1: c = c * self.shade(p, n[None] if n.ndim == 1 else n, skin.dirt, foot)
        f = ink(c, skin.kind, skin.look); w = self.world(p); m = self.turn(n)
        where = where or self.where
        if where != 'far': self.near.add(w, m, f, tri)
        if where != 'near': self.far.add(w, m, f, tri)

    def pane(self, a, b, c, d, rgb=(38, 44, 48), lamp=None, where=None, code=None):
        """Sill left, sill right, head right, head left. lamp None or (night only, room 0..6). code: the bytes of a Room."""
        p = np.array([a, b, c, d], float); n = np.cross(p[1] - p[0], p[3] - p[0]); n /= max(np.linalg.norm(n), 1e-9)
        f = ink(np.repeat([rgb if rgb is not None else (40, 46, 50)], 4, 0), 1, 0)
        if code is not None: f = code
        elif lamp is not None: f[:, 3] = [oc.lamp(lamp[0], lamp[1]), oc.lamp(lamp[0], lamp[1]), oc.lamp(lamp[0], lamp[1], True), oc.lamp(lamp[0], lamp[1], True)]
        where = where or self.where; w = self.world(p); m = self.turn(n); t = [(0, 1, 2), (0, 2, 3)]
        if where != 'far': self.near.add(w, m, f, t)
        if where != 'near': self.far.add(w, m, f, t)

    def coded(self, pts, n, code, tri=None, where='near'):
        """A face with ready bytes: signs that are lit from inside."""
        p = np.asarray(pts, float).reshape(-1, 3); g = self.near if where == 'near' else self.far
        g.add(self.world(p), self.turn(n), np.repeat(np.asarray([code], np.uint8), len(p), 0), tri or [(0, i, i + 1) for i in range(1, len(p) - 1)])

    def box(self, a0, a1, y0, y1, b0, b1, skin, skip='', where=None, tone=None):
        """Box along the frame. skip: b(ottom) t(op) w -a, e +a, n -b, s +b."""
        P = lambda i, j, k: (a1 if i else a0, y1 if j else y0, b1 if k else b0)
        F = dict(t=[(0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)], b=[(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], s=[(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
                 n=[(1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)], e=[(1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)], w=[(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)])
        for name, q in F.items():
            if name not in skip: self.face([P(*v) for v in q], skin, where=where, tone=tone)

    def beam(self, p, q, w, h, skin, where='near', skip=''):
        """A bar from p to q (local points), w wide, h high. Any direction. skip: 'e' ends, 'b' underside."""
        p, q = np.asarray(p, float), np.asarray(q, float); t = q - p; L = np.linalg.norm(t); t /= L
        r = np.cross(t, UP) if abs(t[1]) < .95 else np.array([1., 0, 0]); r /= np.linalg.norm(r); u = np.cross(r, t)
        c = lambda e, i, j: (q if e else p) + r * (w / 2 * i) + u * (h / 2 * j)
        F = [('t', [c(0, -1, 1), c(0, 1, 1), c(1, 1, 1), c(1, -1, 1)]), ('b', [c(0, 1, -1), c(0, -1, -1), c(1, -1, -1), c(1, 1, -1)]),
             ('r', [c(0, 1, 1), c(0, 1, -1), c(1, 1, -1), c(1, 1, 1)]), ('l', [c(0, -1, -1), c(0, -1, 1), c(1, -1, 1), c(1, -1, -1)]),
             ('e', [c(0, -1, -1), c(0, 1, -1), c(0, 1, 1), c(0, -1, 1)]), ('e', [c(1, 1, -1), c(1, -1, -1), c(1, -1, 1), c(1, 1, 1)])]
        for k, f in F:
            if k not in skip: self.face(f, skin, where=where)

    def post(self, a, b, y0, y1, w, skin, where='near', sides=4, top=True):
        """An upright post: square, or round with 6 or 8 sides."""
        if sides == 4: return self.box(a - w / 2, a + w / 2, y0, y1, b - w / 2, b + w / 2, skin, skip='b' if top else 'bt', where=where)
        t = np.arange(sides) * 2 * math.pi / sides
        x, z = a + w / 2 * np.cos(t), b + w / 2 * np.sin(t)
        for i in range(sides):
            j = (i + 1) % sides
            p = [(x[j], y0, z[j]), (x[i], y0, z[i]), (x[i], y1, z[i]), (x[j], y1, z[j])]
            n = [(math.cos(t[k]), 0, math.sin(t[k])) for k in (j, i, i, j)]
            self.face(p, skin, n=n, where=where)
        if top: self.face([(x[i], y1, z[i]) for i in range(sides - 1, -1, -1)], skin, n=UP, where=where)

    # -------------------------------------------------------- flat shapes
    def sheet(self, shape, y, skin, up=True, cell=0, mottle=.0, where=None):
        """A level surface from a shapely shape (a, b). cell > 0 cuts it into patches of that size, for stains."""
        shapes = [shape] if shape.geom_type == 'Polygon' else [g for g in getattr(shape, 'geoms', []) if g.geom_type == 'Polygon']
        yy = y if callable(y) else (lambda a, b: np.full(np.shape(a), float(y)))
        for g in shapes:
            parts = [g]
            if cell:
                x0, z0, x1, z1 = g.bounds; parts = []
                na, nb = max(1, round((x1 - x0) / cell)), max(1, round((z1 - z0) / cell))
                xs, zs = np.linspace(x0 - .01, x1 + .01, na + 1), np.linspace(z0 - .01, z1 + .01, nb + 1)
                for i in range(na):
                    for j in range(nb):
                        q = g.intersection(sbox(xs[i], zs[j], xs[i + 1], zs[j + 1]))
                        parts += [k for k in ([q] if q.geom_type == 'Polygon' else getattr(q, 'geoms', [])) if k.geom_type == 'Polygon' and k.area > .02]
            for q in parts:
                pts, tri = triangulate(q)
                if up: tri = tri[:, ::-1]
                a, b = pts[:, 0], pts[:, 1]
                tone = 1 + mottle * noise(a, np.zeros(len(a)), b, 6.1, self.seed + 5) + mottle * .6 * noise(a, np.zeros(len(a)), b, 2.3, self.seed + 9) if mottle else None
                self.face(np.stack([a, yy(a, b), b], 1), skin, n=UP if up else DOWN, tri=tri, tone=tone, where=where)

    def solid(self, ring): self.outlines.append([tuple(q) for q in self.plan(ring)])

    def plan(self, ring):
        p = np.asarray(ring, float)[:, :2]; w = self.world(np.stack([p[:, 0], np.zeros(len(p)), p[:, 1]], 1)); return w[:, [0, 2]].tolist()

    def fence(self, p, q, r, h, foot=0.):
        """A wall for the walker from p to q (a, b)."""
        n = max(1, int(math.dist(p, q) // 9 + 1))
        for i in range(n):
            s, t = [np.asarray(p, float) + (np.asarray(q, float) - p) * k / n for k in (i, i + 1)]
            g = [float(self.ground(np.array([v[0]]), np.array([v[1]]))[0]) + foot for v in (s, t)]
            A, B = self.world([(s[0], g[0], s[1]), (t[0], g[1], t[1])]).tolist(); self.walls.append(dict(a=A, b=B, r=r, h=h))

    def ramp(self, p, q, r): A, B = self.world([p, q]).tolist(); self.ramps.append(dict(a=A, b=B, r=r))

    def save(self, folder):
        oc.write_object(f'{folder}/{self.id}.npz', self.near.arrays(), self.far.arrays())
        return self.near.triangles, self.far.triangles


def triangulate(poly):
    """(points, triangles counter-clockwise in a right, b up)."""
    pts, idx, tri = [], {}, []
    for t in constrained_delaunay_triangles(poly).geoms:
        c = list(t.exterior.coords)[:3]
        if (c[1][0] - c[0][0]) * (c[2][1] - c[0][1]) - (c[1][1] - c[0][1]) * (c[2][0] - c[0][0]) < 0: c = c[::-1]
        k = []
        for q in c:
            key = (round(q[0], 4), round(q[1], 4))
            if key not in idx: idx[key] = len(pts); pts.append(key)
            k.append(idx[key])
        if len(set(k)) == 3: tri.append(k)
    return np.array(pts, float).reshape(-1, 2), np.array(tri, int).reshape(-1, 3)


def ring(poly_or_points):
    """Outline ordered so that every edge looks outwards as a wall (left to right from the street)."""
    p = list(poly_or_points.exterior.coords)[:-1] if hasattr(poly_or_points, 'exterior') else [tuple(q) for q in poly_or_points]
    A = sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
    return p if A < 0 else p[::-1]


def edges(points):
    r = ring(points); return [(r[i], r[(i + 1) % len(r)]) for i in range(len(r))]


GLASS = Skin((38, 44, 48), 'glass')
_far_snap = .3


class Room:
    """The room behind a shop window, drawn by src/outer-shops.js. sells: 0 noodles, cafe; 1 groceries; 2 office, bank; 3 clothes;
    4 dark restaurant; 5 books, copies; 6 the lobby of the flats; 7 blind down. s0, s1: its side walls on the wall W, y0 its floor."""
    def __init__(self, s0, s1, y0=.06, sells=0, lit=True):
        w = math.ceil(max(3., min(10., s1 - s0)) * 2 - 1e-6) / 2; m = (s0 + s1) / 2; self.s, self.y = m - w / 2, y0; self.id = sells + (8 if lit else 0) + 16 * int(round((w - 3) * 2)); self.key = (self.s, y0, self.id)

    def code(self, places):
        """Four bytes for every place (s, y) on the wall."""
        q = np.array([(min(247, 8 + 50 * max(0, y - self.y)), 25 * (s - self.s), self.id, 242) for s, y in places]); return np.round(q).clip(0, 255).astype(np.uint8)


CELLS = {1: (.30, .38), 2: (.30, .38), 3: (.17, .24), 4: (.30, 9.), 5: (1.15, 1.5)}


def settle(size, cell, shares):
    """By how much a pane grows at each end so that its number of small panes does not lie on the brink between two (see homes/parts.py)."""
    for more in (0, .012, .024, .036, .048):
        if all(v < .98 or abs(v - round(v)) > .01 + .012 * v for v in ((size + more) * q / cell + .437 for q in shares)): return more / 2
    return 0.


class Dress:
    """A window whose rim, bars and curtains the page draws, see src/outer-panes.js. hangs: 0 nothing, 1 slats, 2 slats part of the way,
    3 drapes at the sides, 4 net, 5 drapes shut, 6 a blind part of the way; cloth: 0 white, 1 grey, 2 cream, 3 dark; lights: 0 one,
    1 two side by side, 2 two above each other, 3 a low one on top; bars: 0 none, 2 small panes, 5 lights of 1.2 x 1.5 m, 6 narrow
    ones at both sides, 7 three; paint: 0 white, 1 dark, 2 grey, 3 no rim. lamp as in pane()."""
    def __init__(self, hangs=0, cloth=0, lights=0, bars=0, paint=0, wide=False, lamp=None): self.hangs, self.cloth, self.lights, self.bars, self.paint, self.wide, self.lamp = hangs, cloth, lights, bars, paint, wide, lamp

    def code(self, places=None):
        n = 128 + self.hangs + 8 * self.lights + 32 * self.cloth; g = self.paint + 4 * self.wide; b = self.bars; k, h = (1, 1) if self.lamp is None else (oc.lamp(self.lamp[0], self.lamp[1]), oc.lamp(self.lamp[0], self.lamp[1], True))
        return np.array([(b, g, n, k), (248 + b, g, n, k), (248 + b, 248 + g, n, h), (b, 248 + g, n, h)], np.uint8)

    def wider(self): return Dress(self.hangs, self.cloth, 0, 5, self.paint, self.wide, self.lamp)      # neighbours seen from far away as one


class Wall:
    def __init__(self, B, p0, p1, y0, y1, skin, far=True, near=True, plain=False):
        """plain: a wall that is only seen from far above or through a gap. Its windows are flat."""
        self.plain = plain; self.over = []
        self.B, self.p0, self.p1 = B, np.asarray(p0, float), np.asarray(p1, float)
        d = self.p1 - self.p0; self.L = float(np.hypot(*d)); self.t = d / self.L; self.n = np.array([-self.t[1], self.t[0]])
        self.y0, self.y1 = y0, y1
        self.items = [(0., self.L, y0, y1, skin, None)]      # painter's order: s0 s1 y0 y1 skin tone(bottom, top) or 'hole'
        self.rough = [(0., self.L, y0, y1, skin, None)]
        self.isnear, self.isfar = near, far

    # ---- places on the wall
    def at(self, s, y, d=0.):
        q = self.p0 + self.t * s + self.n * d; return (q[0], y, q[1])

    def quad(self, s0, s1, y0, y1, d, skin, tone=None, where='near'):
        if where != 'near' and 0 < d < .1:                          # the far version keeps 10 cm between layers
            if where == 'both': self.quad(s0, s1, y0, y1, d, skin, tone)
            d, where = .1, 'far'
        self.B.face([self.at(s0, y0, d), self.at(s1, y0, d), self.at(s1, y1, d), self.at(s0, y1, d)], skin, n=(self.n[0], 0, self.n[1]), tone=tone, where=where)

    def pane(self, s0, s1, y0, y1, d, rgb, lamp=None, where='near'):
        code = lamp.code([(s0, y0), (s1, y0), (s1, y1), (s0, y1)]) if isinstance(lamp, (Room, Dress)) else None
        if isinstance(lamp, Dress) and lamp.bars in CELLS:
            c = CELLS[lamp.bars]; u = settle(s1 - s0, c[0], (.5,) if lamp.lights == 1 else (1,)); v = settle(y1 - y0, c[1], (.5,) if lamp.lights == 2 else (.28, .72) if lamp.lights == 3 else (1,)); s0, s1, y0, y1 = s0 - u, s1 + u, y0 - v, y1 + v
        self.B.pane(self.at(s0, y0, d), self.at(s1, y0, d), self.at(s1, y1, d), self.at(s0, y1, d), rgb, lamp, where, code)

    def block(self, s0, s1, y0, y1, d0, d1, skin, faces='fltbr', where='near', tone=None):
        """A box on the wall between depth d0 and d1 > d0. faces f(ront) l(eft) r(ight) t(op) b(ottom) k (back)."""
        A = self.at; F = self.B.face
        if 'f' in faces: self.quad(s0, s1, y0, y1, d1, skin, tone, where)
        if 'k' in faces: F([A(s1, y0, d0), A(s0, y0, d0), A(s0, y1, d0), A(s1, y1, d0)], skin, where=where)
        if 'l' in faces: F([A(s0, y0, d0), A(s0, y0, d1), A(s0, y1, d1), A(s0, y1, d0)], skin, where=where)
        if 'r' in faces: F([A(s1, y0, d1), A(s1, y0, d0), A(s1, y1, d0), A(s1, y1, d1)], skin, where=where)
        if 't' in faces: F([A(s0, y1, d1), A(s1, y1, d1), A(s1, y1, d0), A(s0, y1, d0)], skin, where=where)
        if 'b' in faces: F([A(s0, y0, d0), A(s1, y0, d0), A(s1, y0, d1), A(s0, y0, d1)], skin, where=where)

    # ---- painting
    def paint(self, s0, s1, y0, y1, skin, tone=None, far=True):
        s0, s1, y0, y1 = max(0, s0), min(self.L, s1), max(self.y0, y0), min(self.y1, y1)
        if s1 - s0 < 1e-3 or y1 - y0 < 1e-3: return
        self.items.append((s0, s1, y0, y1, skin, tone))
        if far: self.rough.append((s0, s1, y0, y1, skin, None))

    def hole(self, s0, s1, y0, y1, far=None, lamp=None):
        """far: skin that stands for the opening in the far version, GLASS by default."""
        self.items.append((s0, s1, y0, y1, 'hole', None)); self.lay(s0, s1, y0, y1, far or GLASS, lamp)

    def lay(self, s0, s1, y0, y1, skin, lamp=None, d=.2):
        """A patch of the far version, a little before the wall: windows, doors, rails."""
        if self.isfar and s1 - s0 > .45: self.over.append([s0, s1, y0, y1, skin, lamp, d])

    def reveal(self, s0, s1, y0, y1, depth, skin, faces='lrtb'):
        A = self.at; F = self.B.face; d = -depth
        if 'l' in faces: F([A(s0, y0, 0), A(s0, y0, d), A(s0, y1, d), A(s0, y1, 0)], skin, where='near', tone=.9)
        if 'r' in faces: F([A(s1, y0, d), A(s1, y0, 0), A(s1, y1, 0), A(s1, y1, d)], skin, where='near', tone=.9)
        if 't' in faces: F([A(s0, y1, d), A(s1, y1, d), A(s1, y1, 0), A(s0, y1, 0)], skin, where='near', tone=.8)
        if 'b' in faces: F([A(s0, y0, 0), A(s1, y0, 0), A(s1, y0, d), A(s0, y0, d)], skin, where='near', tone=.95)

    # ---- cutting
    def done(self):
        if self.isnear:
            for s0, s1, y0, y1, skin, tone in cut(self.items, 0): self.emit(s0, s1, y0, y1, skin, tone, 'near')
        if self.isfar:
            for s0, s1, y0, y1, skin, tone in cut(self.rough, _far_snap): self.emit(s0, s1, y0, y1, skin, None, 'far')
            done = []
            for o in sorted(self.over, key=lambda o: (o[6], round(o[2], 1), round(o[3], 1), o[0])):      # neighbours become one patch
                q = done[-1] if done else None
                if q and q[4].key == o[4].key and abs(q[2] - o[2]) < .25 and abs(q[3] - o[3]) < .25 and q[6] == o[6] and -.5 < o[0] - q[1] < 1.45 and o[1] - q[0] < 9. and not (isinstance(q[5], Room) and isinstance(o[5], Room) and q[5].key != o[5].key): q[1] = max(q[1], o[1]); q[5] = q[5] or o[5]; q[5] = q[5].wider() if isinstance(q[5], Dress) else q[5]
                else: done.append(list(o))
            for s0, s1, y0, y1, skin, la, d in done:
                if skin.kind == 1: self.pane(s0, s1, y0, y1, d, skin.rgb, la, 'far')
                else: self.quad(s0, s1, y0, y1, d, skin, where='far')

    def emit(self, s0, s1, y0, y1, skin, tone, where):
        # At the ground a row of corners at uneven height: earth splashed up a hand or two. It fades towards them from the ground on.
        t0, t1 = tone or (1., 1.); N = (self.n[0], 0, self.n[1]); lift = lambda s: .38 + .24 * float(noise(self.p0[0] + self.t[0] * s, 0., self.p0[1] + self.t[1] * s, 1.1, self.B.seed + 3))
        xs = np.linspace(s0, s1, max(1, round((s1 - s0) / 1.25)) + 1); p = self.p0[None] + self.t[None] * xs[:, None]; g = self.B.ground(p[:, 0], p[:, 1])
        if where == 'near' and y0 < g.min() and y1 > g.max() + .75:
            hi = np.array([v + lift(s) for s, v in zip(xs, g)]); lo = np.maximum(y0, g - .5); k = len(xs)
            for i in range(k - 1): self.B.face([self.at(xs[i], lo[i]), self.at(xs[i + 1], lo[i + 1]), self.at(xs[i + 1], hi[i + 1]), self.at(xs[i], hi[i])], skin, n=N, tone=[t0] * 4, where=where, foot=[1.55, 1.55, 0, 0])
            q = [(xs[i], hi[i]) for i in range(k)] + [(s1, y1), (s0, y1)]
            try: pts, tri = triangulate(Polygon(q))
            except Exception: pts, tri = np.array(q), np.array([(k + 1, i, i + 1) for i in range(k)])
            self.B.face([self.at(s, y) for s, y in pts], skin, n=N, tri=tri, tone=t0 + (t1 - t0) * np.clip((pts[:, 1] - y0) / (y1 - y0), 0, 1), where=where, foot=np.zeros(len(pts)))
        else: self.quad(s0, s1, y0, y1, 0, skin, [t0, t0, t1, t1], where)


def cut(items, snap):
    """Painter's picture -> rectangles. Lines closer than snap become one (their mean)."""
    def lines(v):
        v = sorted(set(round(q, 4) for q in v)); out, group = {}, [v[0]]
        lo, hi = v[0], v[-1]
        for q in v[1:] + [None]:
            if q is not None and snap and q - group[0] < snap: group.append(q); continue
            if q is not None and not snap:
                out[group[0]] = group[0]; group = [q]; continue
            m = lo if lo in group else hi if hi in group else sum(group) / len(group)
            for k in group: out[k] = m
            group = [q]
        return out
    S = lines([q for i in items for q in i[:2]]); Y = lines([q for i in items for q in i[2:4]])
    ss, ys = sorted(set(S.values())), sorted(set(Y.values())); si, yi = {v: k for k, v in enumerate(ss)}, {v: k for k, v in enumerate(ys)}
    grid = np.full((len(ys) - 1, len(ss) - 1), -1, int); looks = []; index = {}
    for s0, s1, y0, y1, skin, tone in items:
        a, b, c, d = si[S[round(s0, 4)]], si[S[round(s1, 4)]], yi[Y[round(y0, 4)]], yi[Y[round(y1, 4)]]
        if a == b or c == d: continue
        key = ('hole',) if skin == 'hole' else (skin.key, tone, (s0, s1, y0, y1) if tone is not None and snap == 0 else None)
        if key not in index: index[key] = len(looks); looks.append((skin, tone))
        grid[c:d, a:b] = index[key]
    best = None
    for turned in (False, True):                                 # wide pieces first or tall pieces first, whatever takes fewer
        g = grid.T if turned else grid; out, seen = [], np.zeros(g.shape, bool); U, V = (ys, ss) if turned else (ss, ys)
        for r in range(g.shape[0]):
            for c in range(g.shape[1]):
                v = g[r, c]
                if seen[r, c] or v < 0 or looks[v][0] == 'hole': continue
                w = 1
                while c + w < g.shape[1] and g[r, c + w] == v and not seen[r, c + w]: w += 1
                h = 1
                while r + h < g.shape[0] and (g[r + h, c:c + w] == v).all() and not seen[r + h, c:c + w].any(): h += 1
                seen[r:r + h, c:c + w] = True; q = (U[c], U[c + w], V[r], V[r + h]); out.append((*(q[2:] + q[:2] if turned else q), *looks[v]))
        if best is None or len(out) < len(best): best = out
    return best
