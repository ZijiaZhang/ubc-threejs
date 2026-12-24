"""What is fixed to a wall or stands beside it: windows, doors, garage doors,
trim, chimneys, porches with steps, rails, downspouts, vents and skylights.
Every maker takes the triangles (Soup) and whether the near version is built."""
import math
import numpy as np
from shapely.geometry import Polygon, box
from kernel import *

DARK = (30, 29, 27)
SPARE = dict(level=0)   # how much a home that is over its budget has to do without


class Skin:
    """The finishes of a wall from bottom to top: rows (height up to which it
    reaches, finish). Damp and dirt darken the lowest .4 m; the north side is
    a little greener, the south side a little bleached."""
    def __init__(self, rows, dirt=1., inner=None): self.rows, self.dirt, self.inner = rows, dirt, inner

    def top(self, b): return self.inner or shaded(self.rows[-1][1], .8)

    def bands(self, b, i, l, g, near_):
        a, t, n, _ = b.edge(i); side = 1.03 if n[1] > .4 else .95 if n[1] < -.4 else 1.
        gs, gy = np.array([q[0] for q in g]), np.array([q[1] for q in g]); lo, hi = b.base - 1, 1e4; out = []; y0 = lo
        rows = [(min(y, hi), f) for y, f in self.rows]
        wet = Polygon([(0 - 1, lo), (l + 1, lo), (l + 1, gy[-1] + .4), *[(s, y + .4) for s, y in reversed(g)], (-1, gy[0] + .4)]) if near_ and self.dirt else None

        def foul(f):
            def c(s, y):
                k = float(np.clip(.42 + .58 * (y - np.interp(s, gs, gy) + .6), .4, 1.)); k = 1 - (1 - k) * self.dirt; m = 1 - k
                look = sum((f[q] & 1) << q for q in range(3)); return ink((f[0] * (k - .02 * m) * side, f[1] * (k + .06 * m) * side, f[2] * (k - .1 * m) * side), f[3], look)
            return c
        for y, f in rows:
            if y <= y0: continue
            z = box(-1, y0, l + 1, y); f1 = shaded(f, side)
            if wet is not None and z.intersects(wet): out += [(both(z, wet), foul(f)), (less(z, wet), f1)]
            else: out.append((z, f1))
            y0 = y
        return out


class Spot:
    """Points on a wall: s along it, y up, o out of it."""
    def __init__(self, a, t, n): self.a, self.t, self.n = a, t, n; self.N = np.array([n[0], 0, n[1]]); self.T = np.array([t[0], 0, t[1]])

    def __call__(self, s, y, o=0.): return np.array([self.a[0] + self.t[0] * s + self.n[0] * o, y, self.a[1] + self.t[1] * s + self.n[1] * o])

    def quad(self, soup, s0, s1, y0, y1, o, f, f1=None):
        p = [self(s0, y0, o), self(s1, y0, o), self(s1, y1, o), self(s0, y1, o)]
        soup.add(p, self.N, f if f1 is None else np.array([f, f, f1, f1], float), [(0, 1, 2), (0, 2, 3)])

    def slab(self, soup, s0, s1, y0, y1, o0, o1, f, sides='fudlr'):
        """A board on the wall: f front, u top, d underside, l r ends, b back."""
        P = self
        if 'f' in sides: P.quad(soup, s0, s1, y0, y1, o1, f)
        if 'b' in sides: soup.face([P(s0, y0, o0), P(s1, y0, o0), P(s1, y1, o0), P(s0, y1, o0)], f, -P.N)
        if 'u' in sides: soup.face([P(s0, y1, o0), P(s1, y1, o0), P(s1, y1, o1), P(s0, y1, o1)], f, (0, 1, 0))
        if 'd' in sides: soup.face([P(s0, y0, o0), P(s1, y0, o0), P(s1, y0, o1), P(s0, y0, o1)], f, (0, -1, 0))
        if 'l' in sides: soup.face([P(s0, y0, o0), P(s0, y1, o0), P(s0, y1, o1), P(s0, y0, o1)], f, -P.T)
        if 'r' in sides: soup.face([P(s1, y0, o0), P(s1, y1, o0), P(s1, y1, o1), P(s1, y0, o1)], f, P.T)

    def ring(self, soup, s0, s1, y0, y1, w, o, f, low=True):
        """A flat frame of width w inside the given rectangle."""
        a, b, c, d = s0 + w, s1 - w, y0 + (w if low else 0), y1 - w
        O = [(s0, y0), (s1, y0), (s1, y1), (s0, y1)]; I = [(a, c), (b, c), (b, d), (a, d)]
        for i in range(4):
            if i == 0 and not low: continue
            j = (i + 1) % 4; soup.face([self(*O[i], o), self(*O[j], o), self(*I[j], o), self(*I[i], o)], f, self.N)

    def reveal(self, soup, s0, s1, y0, y1, o0, o1, f, low=True):
        P = self; e = [((s0, y0), (s0, y1), P.T), ((s1, y0), (s1, y1), -P.T), ((s0, y1), (s1, y1), (0, -1, 0))] + ([((s0, y0), (s1, y0), (0, 1, 0))] if low else [])
        for a, b, n in e: soup.face([P(*a, o0), P(*b, o0), P(*b, o1), P(*a, o1)], f, n)


CELL = {1: (.30, .38), 2: (.30, .38), 3: (.17, .24), 4: (.30, 9.), 5: (1.15, 1.5)}


def settle(size, cell, shares):
    """The shader counts the panes of a window from its size, which it only
    knows to about one part in a hundred. A window on the brink between two
    counts would flicker: such a pane reaches a little under its casing."""
    for more in (0, .012, .024, .036, .048, .06):
        n = [(size + more) * q / cell + .437 for q in shares]
        if all(v < .98 or abs(v - round(v)) > .012 + .004 * v for v in n): return more / 2
    return 0


def glazing(soup, P, s0, s1, y0, y1, o, look, lights=0, bars=0, paint=3, wide=False):
    """Glass that says what hangs behind it and how its frame is made, for the
    shader to draw: see src/outer-panes.js. Red runs along the wall the way
    the shader counts it, green upwards. paint 3: no frame."""
    if bars in CELL:
        c = CELL[bars]; u = settle(s1 - s0, c[0], (.5,) if lights == 1 else (1,)); v = settle(y1 - y0, c[1], (.5,) if lights == 2 else (.28, .72) if lights == 3 else (1,)); s0, s1, y0, y1 = s0 - u, s1 + u, y0 - v, y1 + v
    number = 128 + look['hangs'] + 8 * lights + 32 * look['cloth']; k = look['code']; a, b = (bars, 248 + bars) if P.t[0] * P.n[1] - P.t[1] * P.n[0] > 0 else (248 + bars, bars); g = paint + 4 * wide
    f = [(a, g, number, k or GLASS), (b, g, number, k or GLASS), (b, 248 + g, number, k + 16 if k else GLASS), (a, 248 + g, number, k + 16 if k else GLASS)]
    soup.add([P(s0, y0, o), P(s1, y0, o), P(s1, y1, o), P(s0, y1, o)], P.N, np.array(f, float), [(0, 1, 2), (0, 2, 3)])


HANGS = dict(bare=0, slats=1, half=2, drapes=3, net=4, shut=5, plain=6)


def dress(looks, rng, kind):
    """What hangs in the windows of one home, and where a lamp is on. looks:
    rows (look, wall, middle along it, width, sill, height, upstairs). People
    buy one sort of blind for most of a house; windows side by side belong to
    one room and are alike. By day 4 or 5 windows of 10 show something pale."""
    new = kind in ('modern', 'prairie', 'midcentury')
    W = dict(bare=(3.4, 2.2)[not new], slats=(.8, 1.7)[not new], half=(.5, 1.3)[not new], drapes=(1.2, 2.2)[not new], net=(1.1, .9)[not new], shut=(.3, .5)[not new], plain=(1.7, .8)[not new])
    names = list(W); w = np.array([W[n] for n in names]); mine = names[int(rng.choice(len(names), p=w / w.sum()))]; cloth = int(rng.choice(4, p=(.52, .2, .18, .10)))
    home = float(rng.choice((.12, .38, .58), p=(.25, .40, .35))); done = []
    for look, wall, s, width, y, h, up in looks:
        mate = next((q for q, wl, s1, w1, y1 in done if wl == wall and abs(y1 - y - h / 2) < .8 and abs(s1 - s) - (w1 + width) / 2 < 1.1), None)
        if mate: look.update({k: mate[k] for k in ('hangs', 'cloth', 'code')})
        else:
            bath = width * h < .75; n = mine if rng.random() < .55 and not bath else names[int(rng.choice(len(names), p=w / w.sum()))]
            if bath: n = str(rng.choice(('slats', 'plain', 'bare', 'net'), p=(.3, .2, .35, .15)))
            elif up and n == 'bare' and rng.random() < .35: n = 'half'
            look.update(hangs=HANGS[n], cloth=cloth if rng.random() < .8 else int(rng.integers(4)), code=0)
            if rng.random() < home: look['code'] = (17 if rng.random() < .52 else 18) + 32 * int(rng.choice(7, p=(.16, .16, .16, .16, .15, .06, .15)))
        done.append((look, wall, s, width, y + h / 2))


class Sash:
    """The windows of one house."""
    def __init__(self, frame, casing=None, width=.09, reveal=None, depth=.09, bars=None, kind='hung', sill=None, head=None, shutters=None, glass=((58, 68, 74),), fw=.055, lattice=False):
        self.frame, self.casing, self.width, self.reveal, self.depth, self.bars = frame if len(frame) == 4 else (*frame, PLASTER), casing, width, reveal, depth, bars
        self.kind, self.sill, self.head, self.shutters, self.glass, self.fw, self.lattice = kind, sill, head, shutters, glass, fw, lattice

    def but(self, **k): q = Sash.__new__(Sash); q.__dict__ = dict(self.__dict__, **k); return q

    def maker(self, rng, habit=None):
        """Draws the lot of one window: what hangs in it and its lamp."""
        # These draws are those of the first version. Doors and garages, and
        # with them drives and hedges, hang on what the generator gives next.
        rng.integers(len(self.glass)); pale = rng.random(); pale < .3 and rng.uniform()
        if rng.random() < .35: rng.random(); rng.integers(7)
        rng.uniform(); look = dict(soul=int(pale * 2 ** 52), habit=habit)
        make = lambda soup, o, near_: self.build(soup, o, near_, look)
        make.look = look; return make

    def style(self, kind, bars, w):
        """Lights and bars of a pane as the shader draws them, and mullions
        that it cannot: (lights, bars, [middle of a mullion as a share])."""
        many = bars and (3 if bars[1] >= 5 or bars[1] >= 4 and kind == 'fixed' else 2)
        if kind == 'hung': return 2, 0 if not bars else 4 if bars[1] == 1 else 2 if bars[2] else 1, ()
        if kind == 'pair': return 1, many or 0, ()
        if kind == 'transom': return 3, 1 if bars else 0, ()
        if kind == 'triple': return (0, many, (1 / 3, 2 / 3)) if bars else (0, 7, ())
        return 0, dict(picture=6, grid=5).get(kind, many or 0), ()

    def build(self, soup, o, near_, look):
        P = Spot(o['a'], o['t'], o['n']); s0, y0, s1, y1 = o['rect'].bounds; w, h = s1 - s0, y1 - y0; fr = self.frame; tone = sum(fr[:3]) / 3
        spare = SPARE['level'] - (o['wall'][1] == FRONT); paint = 0 if tone > 185 else 2 if tone > 100 else 1
        lights, bars, posts = self.style(o.get('kind', self.kind), o.get('bars', self.bars), w)
        if not near_ or spare > 2 and self.casing:   # a big house draws the casings of its back as well
            c = self.width if self.casing else 0; glazing(soup, P, s0 - c, s1 + c, y0 - c, y1 + c, .03 if near_ else .06, look, lights, bars, (0 if sum(self.casing[:3]) > 480 else 1) if c else paint, bool(c))
            if self.shutters and o.get('shutters', True) and w < 1.7:
                for a in (s0 - .36, s1 + .02): P.quad(soup, a, a + .34, y0, y1, .07, self.shutters)
            return
        out = 0.
        if self.casing:
            c = self.width; out = .028; low = not self.sill
            P.ring(soup, s0 - c, s1 + c, y0 - (c if low else 0), y1 + c, c, out, self.casing, low)
            for a, b, n in (((s0 - c, y0), (s0 - c, y1 + c), -P.T), ((s1 + c, y0), (s1 + c, y1 + c), P.T), ((s0 - c, y1 + c), (s1 + c, y1 + c), (0, 1, 0))): spare > 0 or soup.face([P(*a, 0), P(*b, 0), P(*b, out), P(*a, out)], self.casing, n)
        if self.head and spare < 2: P.slab(soup, s0 - self.width - .05, s1 + self.width + .05, y1 + (self.width if self.casing else 0), y1 + (self.width if self.casing else 0) + self.head[1], 0, self.head[2], self.head[0], 'fudlr' if spare < 1 else 'fud')
        if self.sill:
            e = self.width + .03 if self.casing else .05; P.slab(soup, s0 - e, s1 + e, y0 - .06, y0, 0, .075, self.sill, 'fudlr' if spare < 1 else 'fu')
        d = -self.depth; P.reveal(soup, s0, s1, y0, y1, out, d, self.reveal or shaded(fr, .9)); glazing(soup, P, s0, s1, y0, y1, d, look, lights, bars, paint)
        for q in posts: P.quad(soup, s0 + w * q - .04, s0 + w * q + .04, y0 + .05, y1 - .05, d + .02, fr)
        if self.shutters and o.get('shutters', True) and w < 1.7:
            q = self.width + .02 if self.casing else .03; k = min(.42, w * .42)
            for s in (s0 - q - k, s1 + q):
                P.slab(soup, s, s + k, y0 - .04, y1 + .04, .012, .05, self.shutters, 'flrud')
                P.quad(soup, s + .05, s + k - .05, y0 + .03, (y0 + y1) / 2 - .03, .053, shaded(self.shutters, .72)); P.quad(soup, s + .05, s + k - .05, (y0 + y1) / 2 + .03, y1 - .03, .053, shaded(self.shutters, .72))


def door(leaf, frame, casing=None, width=.1, panels='six', side=None, glass=(58, 66, 70), lit=None, double=False, brass=(150, 128, 82)):
    """A front door with its frame. side: finish of side lights or None."""
    def build(soup, o, near_):
        P = Spot(o['a'], o['t'], o['n']); s0, y0, s1, y1 = o['rect'].bounds; d = -.11
        if not near_:
            P.quad(soup, s0, s1, y0, y1, .06, tuple(leaf)); return
        if casing:
            P.ring(soup, s0 - width, s1 + width, y0, y1 + width, width, .035, casing, False)
            for a, b, n in (((s0 - width, y0), (s0 - width, y1 + width), -P.T), ((s1 + width, y0), (s1 + width, y1 + width), P.T), ((s0 - width, y1 + width), (s1 + width, y1 + width), (0, 1, 0))): soup.face([P(*a, 0), P(*b, 0), P(*b, .035), P(*a, .035)], casing, n)
        P.reveal(soup, s0, s1, y0, y1, .035 if casing else 0, d, frame, False); soup.face([P(s0, y0 + .02, .06), P(s1, y0 + .02, .06), P(s1, y0 + .02, d), P(s0, y0 + .02, d)], (96, 92, 86, TIMBER), (0, 1, 0))
        P.ring(soup, s0, s1, y0, y1, .05, d + .03, frame, False); a, b, c, e = s0 + .05, s1 - .05, y0 + .02, y1 - .05
        P.quad(soup, s0, s1, y0, y1, d - .006, shaded(frame, .45))   # or a slanting look finds a gap beside the leaf
        g = lambda u0, u1, v0, v1: glazing(soup, P, u0, u1, v0, v1, d + .004, dict(hangs=0, cloth=1, code=lit or 0))
        if side:
            w = .3
            for u in (a, b - w): g(u, u + w, c + .32, e); P.quad(soup, u, u + w, c, c + .32, d + .012, side); P.quad(soup, u + (w if u == a else -.05), u + (w + .05 if u == a else 0), c, e, d + .03, frame)
            a, b = a + w + .05, b - w - .05
        n = 2 if double else 1; q = (b - a) / n
        for i in range(n):
            u0, u1 = a + q * i, a + q * (i + 1); P.quad(soup, u0, u1, c, e, d, leaf); dk, lt = shaded(leaf, .7), shaded(leaf, 1.12); m = (u0 + u1) / 2; w = u1 - u0; h = e - c
            if panels == 'six':
                for v0, v1 in ((.06, .3), (.36, .72), (.78, .94)):
                    for x0, x1 in ((u0 + .1 * w, m - .04 * w), (m + .04 * w, u1 - .1 * w)): P.quad(soup, x0, x1, c + v0 * h, c + v1 * h, d + .006, dk); P.quad(soup, x0 + .025, x1 - .025, c + v0 * h + .03, c + v1 * h - .03, d + .012, lt)
            elif panels == 'lite':
                g(u0 + .16 * w, u1 - .16 * w, c + .52 * h, c + .92 * h); P.quad(soup, u0 + .14 * w, u1 - .14 * w, c + .08 * h, c + .44 * h, d + .006, dk); P.quad(soup, u0 + .18 * w, u1 - .18 * w, c + .1 * h, c + .42 * h, d + .012, lt)
            elif panels == 'plank':
                for k in range(1, 5): x = u0 + w * k / 5; P.quad(soup, x - .006, x + .006, c, e, d + .004, shaded(leaf, .5))
                g(m - .11, m + .11, c + .66 * h, c + .82 * h)
            elif panels == 'glass': g(u0 + .1, u1 - .1, c + .12, e - .1)
            elif panels == 'slot': g(u1 - .28, u1 - .14, c + .15 * h, c + .9 * h)
            P.slab(soup, u1 - .11 if i == 0 else u0 + .06, u1 - .06 if i == 0 else u0 + .11, c + .92, c + 1.1, d, d + .06, (*brass, METAL), 'fud')
    return build


def garage(leaf, frame, rows=4, lights=True, glass=(58, 66, 70), casing=None):
    def build(soup, o, near_):
        P = Spot(o['a'], o['t'], o['n']); s0, y0, s1, y1 = o['rect'].bounds; d = -.16
        if not near_: P.quad(soup, s0, s1, y0, y1, .06, leaf); return
        P.reveal(soup, s0, s1, y0, y1, 0, d, frame, False)
        if casing: P.ring(soup, s0 - .1, s1 + .1, y0, y1 + .12, .1, .028, casing, False)
        P.quad(soup, s0, s1, y0, y1, d, leaf); dk, lt = shaded(leaf, .62), shaded(leaf, 1.06); h = (y1 - y0) / rows; n = max(2, round((s1 - s0) / 1.2)); w = (s1 - s0) / n
        for i in range(rows):
            if i: P.quad(soup, s0, s1, y0 + h * i - .009, y0 + h * i + .009, d + .006, dk)
            for j in range(n):
                u0, u1, v0, v1 = s0 + w * j + .1, s0 + w * (j + 1) - .1, y0 + h * i + .09, y0 + h * (i + 1) - .09
                if lights and i == rows - 1: glazing(soup, P, u0, u1, v0, v1, d + .012, dict(hangs=0, cloth=1, code=0))
                else: P.quad(soup, u0, u1, v0, v1, d + .012, lt)
        P.quad(soup, s0, s1, y0 - .02, y0 + .05, d + .015, (*DARK, 0))
    return build


def post(soup, c, y0, y1, w, f, near_, base=0., fr=None):
    """A square post on its middle point; base: height of a wider foot."""
    u = np.array([fr.r[0], 0, fr.r[1]]) if fr else np.array([1., 0, 0]); v = np.array([fr.f[0], 0, fr.f[1]]) if fr else np.array([0, 0, 1.])
    at = lambda k, y: np.array([c[0], y, c[1]]) - (u + v) * k / 2
    soup.box(at(w, y0), u * w, v * w, (0, y1 - y0, 0), f, 'uUvV')
    if near_ and base:
        soup.box(at(w + .07, y0), u * (w + .07), v * (w + .07), (0, base, 0), f, 'uUvVW'); soup.box(at(w + .07, y1 - .12), u * (w + .07), v * (w + .07), (0, .12, 0), f, 'uUvVw')


def column(soup, c, y0, y1, r, f, near_):
    """A round column with a plain foot and head."""
    m = 10 if near_ else 6; k = [2 * math.pi * i / m for i in range(m + 1)]; p, n, t = [], [], []
    for i, a in enumerate(k):
        d = np.array([math.cos(a), 0, math.sin(a)])
        for y, q in ((y0, r), (y1, r * .84)): p.append(np.array([c[0], y, c[1]]) + d * q); n.append(d)
        if i: j = 2 * i; t += [(j - 2, j - 1, j), (j - 1, j + 1, j)]
    soup.add(p, np.array(n), f, t)
    if near_:
        for y, h in ((y0, .14), (y1 - .16, .16)): soup.box((c[0] - r * 1.35, y, c[1] - r * 1.35), (r * 2.7, 0, 0), (0, 0, r * 2.7), (0, h, 0), f, 'uUvVwW')


def rail(soup, pts, f, near_, h=.95, gap=.13, y=None, glass=None):
    """A railing along plan points with heights (x, y, z)."""
    pts = [np.asarray(p, float) for p in pts]; up = np.array([0, 1., 0])
    for a, b in zip(pts, pts[1:]):
        e = b - a; l = float(np.hypot(e[0], e[2]))
        if l < .2: continue
        t = e / l; m = np.array([-e[2], 0, e[0]]) / l
        if not near_:   # from afar a railing covers a quarter of what is behind it
            for z in (.06, h - .12): soup.face([a + up * z, b + up * z, b + up * (z + .12), a + up * (z + .12)], f, m)
            continue
        for o, w, k in ((h - .05, .05, .05),) + (((.09, .035, .035),) if not glass else ()): soup.box(a + up * o - m * w / 2, e, m * w, up * k, f, 'vVwW')
        for p in (a, b): soup.box(p - m * .025 - t * .025 * np.array([1, 0, 1]), t * .05 * np.array([1, 0, 1]), m * .05, up * h, f, 'uUvV')
        if glass: soup.face([a + up * .1, b + up * .1, b + up * (h - .06), a + up * (h - .06)], glass, m)
        else:
            n = int(l / (gap * (1 + .5 * SPARE['level'])))
            for i in range(1, n): p = a + e * i / n; q = t * .008 * np.array([1, 0, 1]); soup.face([p - q + up * .1, p + q + up * .1, p + q + up * (h - .05), p - q + up * (h - .05)], f, m)


def bush(soup, c, r, h, leaf, k=7, turn=0.):
    """A clipped ball of box in a pot, foot at c."""
    c = np.asarray(c, float); v = np.arange(k) * 2 * math.pi / k + turn; rows = ((0, .62, -.5), (.30, .98, -.1), (.66, .90, .45), (.92, .48, .9)); p, n, t = [], [], []
    for i, (y, q, up) in enumerate(rows):
        for j, a in enumerate(v): w = r * q * (1 + .07 * math.sin(5 * a + 3 * i + turn)); d = np.array([math.cos(a), up, math.sin(a)]); p.append(c + (math.cos(a) * w, y * h, math.sin(a) * w)); n.append(d / np.linalg.norm(d))
    p.append(c + (0, h, 0)); n.append((0, 1, 0))
    for i in range(3):
        for j in range(k): a, b = i * k + j, i * k + (j + 1) % k; t += [(a, b, b + k), (a, b + k, a + k)]
    t += [(3 * k + j, 3 * k + (j + 1) % k, 4 * k) for j in range(k)]; soup.add(p, n, (*leaf, 9), t)


def chimney(soup, fr, a, d, w, k, y0, y1, f, near_, wide=None, cap=(150, 146, 138, 0), pots=1, shoulder=None):
    """w along the front, k across. wide: size of a broader lower part up to `shoulder`."""
    u, v = np.array([fr.r[0], 0, fr.r[1]]), np.array([fr.f[0], 0, fr.f[1]]); c = fr.at(a, d); C = np.array([c[0], 0, c[1]])
    at = lambda w, k, y: C - u * w / 2 - v * k / 2 + np.array([0, y, 0])
    lo = y0
    if wide and shoulder:
        soup.box(at(wide, k, y0), u * wide, v * k, (0, shoulder - y0, 0), f, 'uUvV'); h = (wide - w) * .75; A, B = at(wide, k, shoulder), at(w, k, shoulder + h); g = shaded(f, 1.05)
        soup.face([A, A + v * k, B + v * k, B], g); soup.face([A + u * wide, A + u * wide + v * k, B + u * w + v * k, B + u * w], g)
        soup.face([A, A + u * wide, B + u * w, B], f, -v); soup.face([A + v * k, A + u * wide + v * k, B + u * w + v * k, B + v * k], f, v); lo = shoulder + h
    m = y1 - .75
    if near_ and m > lo + .2:
        soup.box(at(w, k, lo), u * w, v * k, (0, m - lo, 0), f, 'uUvV'); p = at(w, k, m); e = [p, p + u * w, p + u * w + v * k, p + v * k]; up = np.array([0, y1 - m, 0]); black = shaded(f, .5)
        for i, n in enumerate((-v, u, v, -u)): j = (i + 1) % 4; soup.add([e[i], e[j], e[j] + up, e[i] + up], n, np.array([f, f, black, black], float), [(0, 1, 2), (0, 2, 3)])
    else: soup.box(at(w, k, lo), u * w, v * k, (0, y1 - lo, 0), f, 'uUvV')
    if not near_: q = at(w, k, y1); soup.face([q, q + u * w, q + u * w + v * k, q + v * k], shaded(cap, .8), (0, 1, 0)); return
    g = .07; soup.box(at(w + g * 1.2, k + g * 1.2, y1 - .24), u * (w + g * 1.2), v * (k + g * 1.2), (0, .1, 0), shaded(f, .82), 'uUvVwW')
    soup.box(at(w + 2 * g, k + 2 * g, y1), u * (w + 2 * g), v * (k + 2 * g), (0, .09, 0), cap, 'uUvVwW')
    for i in range(pots):
        x = (i + .5) / pots - .5; q = C + (u if w >= k else v) * x * max(w, k) * .8 + np.array([0, y1 + .09, 0]); r = .12; t = [2 * math.pi * j / 6 for j in range(7)]; clay = (148, 92, 66, 0) if pots > 1 or w > .8 else (92, 90, 88, METAL); h = .34 if pots > 1 else .22
        for j in range(6):
            A, B = (np.array([math.cos(z), 0, math.sin(z)]) * r for z in t[j:j + 2]); soup.face([q + A, q + B, q + B * .85 + [0, h, 0], q + A * .85 + [0, h, 0]], clay, (A + B) / np.linalg.norm(A + B))
        soup.face([q + np.array([math.cos(z), 0, math.sin(z)]) * r * .85 + [0, h, 0] for z in t[:6]], (24, 22, 20, 0), (0, 1, 0))


def steps(soup, ground, base, top, out, w, floor, f, near_, tread=.29, rise=.17, platform=1.3, sides=None, rails=None, side=None):
    """A landing in front of a door and steps down to the ground.
    base: middle of the wall edge in plan, out: unit vector, side: unit vector
    along the wall. Returns ramps for the walker: [(a, b, half width)]."""
    side = np.array([out[1], -out[0]]) if side is None else side; at = lambda s, o, y: np.array([base[0] + side[0] * s + out[0] * o, y, base[1] + side[1] * s + out[1] * o])
    gy = lambda o: min(ground(*(base + out * o + side * s)) for s in (-w / 2, 0, w / 2)); n = 0
    while n < 12 and floor - rise * (n + 1) > gy(platform + tread * n) + .04: n += 1
    lo = min(gy(0), gy(platform + tread * n)) - .5; prof = [(0, lo), (0, floor), (platform, floor)]
    for i in range(1, n + 1): prof += [(platform + tread * (i - 1), floor - rise * i), (platform + tread * i, floor - rise * i)]
    end = platform + tread * n; prof += [(end, lo)]; F, O, S = np.array([out[0], 0, out[1]]), np.array([side[0], 0, side[1]]), sides or shaded(f, .86)
    if not near_:
        soup.face([at(-w / 2, 0, floor), at(w / 2, 0, floor), at(w / 2, platform, floor), at(-w / 2, platform, floor)], f, (0, 1, 0)); g = gy(end)
        soup.face([at(-w / 2, platform, floor), at(w / 2, platform, floor), at(w / 2, end, g - .1), at(-w / 2, end, g - .1)], S)
        for s in (-1, 1): soup.face([at(s * w / 2, 0, floor), at(s * w / 2, platform, floor), at(s * w / 2, end, g - .1), at(s * w / 2, 0, lo)], S, O * s)
    else:
        q = Polygon(prof)
        for s in (-1, 1): soup.region(q, lambda v, s=s: np.array([at(s * w / 2, x, y) for x, y in v]), O * s, S)
        for (o0, y0), (o1, y1) in zip(prof[1:], prof[2:]):
            if abs(o1 - o0) > 1e-6: soup.face([at(-w / 2, o0, y0), at(w / 2, o0, y0), at(w / 2, o1, y1), at(-w / 2, o1, y1)], f, (0, 1, 0))
            elif y0 > y1: soup.face([at(-w / 2, o0, y0), at(w / 2, o0, y0), at(w / 2, o1, y1), at(-w / 2, o1, y1)], shaded(f, .8), F)
    if rails and floor - gy(platform) > .5:
        for s in rails.get('sides', (-1, 1)): rail(soup, [at(s * (w / 2 - .06), .05, floor), at(s * (w / 2 - .06), platform, floor)] + ([at(s * (w / 2 - .06), end - .05, floor - rise * n)] if n else []), rails['finish'], near_, .92)
    ramps = [(at(0, -.1, floor), at(0, platform, floor), w / 2)]
    if n: ramps.append((at(0, platform, floor), at(0, end + .15, gy(end + .15)), w / 2))
    return ramps, end


def spout(soup, P, s, top, foot, out, f):
    """A downspout: from the gutter back to the wall, down, and a turned foot."""
    w, d = .075, .06
    def leg(a, b):
        for n, q in ((P.N, ((0, d), (w, d))), (-P.T, ((0, 0), (0, d))), (P.T, ((w, 0), (w, d)))):
            soup.face([P(a[0] + q[0][0], a[1], a[2] + q[0][1]), P(a[0] + q[1][0], a[1], a[2] + q[1][1]), P(b[0] + q[1][0], b[1], b[2] + q[1][1]), P(b[0] + q[0][0], b[1], b[2] + q[0][1])], f, n)
    leg((s, top - .1, out), (s, top - .1 - max(.12, out * .8), .02)); leg((s, top - .1 - max(.12, out * .8), .02), (s, foot + .12, .02)); leg((s, foot + .14, .02), (s, foot + .02, .2))


def on_roof(b, p):
    y = float(b.y(np.asarray(p))); i = int(np.argmin(np.asarray(p) @ b.planes[:, :2].T + b.planes[:, 2])); q = b.planes[i]; n = np.array([-q[0], 1, -q[1]]); return np.array([p[0], y, p[1]]), n / np.linalg.norm(n)


def skylight(soup, b, p, w, h, near_):
    c, n = on_roof(b, p); s = np.cross((0, 1, 0), n)
    s = np.array([1., 0, 0]) if np.linalg.norm(s) < .02 else s / np.linalg.norm(s); u = np.cross(n, s); o = c - s * w / 2 - u * h / 2 - n * .05
    f = (70, 66, 62, METAL); k = .16
    if near_:
        soup.box(o, s * w, u * h, n * k, f, 'uUvV'); q = o + n * k; I = [q + s * .06 + u * .06, q + s * (w - .06) + u * .06, q + s * (w - .06) + u * (h - .06), q + s * .06 + u * (h - .06)]; O = [q, q + s * w, q + s * w + u * h, q + u * h]
        for i in range(4): j = (i + 1) % 4; soup.face([O[i], O[j], I[j], I[i]], f, n)
        soup.face(I, (66, 78, 86, GLASS), n)
    else: soup.face([o + n * .12, o + n * .12 + s * w, o + n * .12 + s * w + u * h, o + n * .12 + u * h], (66, 78, 86, GLASS), n)


def vent(soup, b, p, kind):
    c, n = on_roof(b, p)
    if kind == 'pipe':
        for i in range(5):
            a0, a1 = 2 * math.pi * i / 5, 2 * math.pi * (i + 1) / 5; A, B = (np.array([math.cos(a) * .045, 0, math.sin(a) * .045]) for a in (a0, a1)); q = c - np.array([0, .05, 0]); soup.face([q + A, q + B, q + B + [0, .42, 0], q + A + [0, .42, 0]], (64, 62, 60, METAL), (A + B) / np.linalg.norm(A + B))
    else:
        s = np.cross((0, 1, 0), n); s = np.array([1., 0, 0]) if np.linalg.norm(s) < .02 else s / np.linalg.norm(s); u = np.cross(n, s); soup.box(c - s * .16 - u * .16 - n * .02, s * .32, u * .32, n * .14, (58, 57, 56, METAL), 'uUvVW')
