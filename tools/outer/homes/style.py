"""The colours and materials of the ten house types (S/edge/homes/homes.md,
read off street pictures, never the front of one home) and the builder that
every type in types10.py uses."""
import math
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from kernel import *
from parts import *

WHITE, CREAM, BLACK = (232, 231, 225), (226, 218, 200), (40, 40, 42)
STUCCO = [(206, 194, 174), (190, 174, 152), (206, 186, 170), (224, 220, 208), (186, 184, 178), (218, 206, 178)]
ASPHALT = [(64, 66, 71), (80, 82, 88), (86, 92, 100), (104, 101, 97), (90, 82, 76), (72, 72, 75), (112, 68, 61)]
SHAKES = [(138, 133, 127), (122, 116, 110), (102, 90, 81), (130, 126, 122)]
TILES = [(126, 127, 130), (112, 90, 79), (90, 91, 95), (124, 119, 114)]
SHEETS = [(62, 66, 74), (54, 56, 60), (70, 68, 66)]
FELT = [(126, 126, 124), (146, 143, 136), (108, 109, 110)]


def pick(rng, row, w=None): return row[int(rng.choice(len(row), p=None if w is None else np.array(w) / sum(w)))]


def jitter(rng, c, d=6): k = rng.uniform(1 - d / 100, 1 + d / 100); return rgb([v * k + rng.uniform(-d, d) * .4 for v in c])


class Roofing:
    """One roof: covering, its age and what goes with it."""
    def __init__(self, rng, kind, colour=None, age=None):
        age = rng.random() if age is None else age; self.kind, self.age = kind, age; old = age > .55; tint = 1.08 - .16 * age if kind != 'shake' else .86 + .22 * age
        if kind == 'asphalt': c = colour or pick(rng, ASPHALT, (5, 4, 4, 4, 3, 3, 1)); self.main = ink(jitter(rng, c, 4), SHINGLE, int(rng.random() < .55) + 2 * old, tint); self.cap = shaded(self.main, .92)
        elif kind == 'shake': c = colour or (SHAKES[2] if age < .25 else pick(rng, SHAKES, (5, 4, 1, 4))); self.main = ink(jitter(rng, c, 4), SHAKE, 4 * old, tint); self.cap = shaded(self.main, 1.08)
        elif kind == 'tile': c = colour or pick(rng, TILES, (4, 4, 2, 2)); self.main = ink(jitter(rng, c, 4), SHAKE, (2 if c[0] - c[2] > 60 else 1) + 4 * old); self.cap = shaded(self.main, .95)
        elif kind == 'metal': c = colour or pick(rng, SHEETS); self.main = ink(jitter(rng, c, 3), SHAKE, 3); self.cap = shaded(self.main, .96)
        else: c = colour or pick(rng, FELT); self.main = (*jitter(rng, c, 4), ROOF); self.cap = None
        self.valley = shaded(self.main, .66) if kind != 'felt' else None


class Builder:
    """One home while it is put together. Local plan: a along the street
    front, d towards the street, both from the middle of the main part."""
    def __init__(self, rng, fr, ground):
        self.taken_wall = {}   # where a chimney stands before a wall
        self.rng, self.fr, self.g = rng, fr, ground; self.house = House([], ground); self.house.floor = 1e9
        self.extra, self.ramps, self.doors, self.garages, self.clear = [], [], [], [], []
        self.sided = False   # late in the work windows keep clear of chimneys
        self.wild = []; self.wants = None; self.bias = 0.   # bias: how much the ground at the door stands above the usual

    def car(self, p):
        """Is there a garage door? Where the drive of the lot leads to the front
        there is, where it passes the house there is not."""
        q = self.rng.random(); return q < {True: .93, False: .06, None: p}[self.wants]

    # ---- ground and storeys ----
    def gy(self, a, d): return self.g(*self.fr.at(a, d))

    def along(self, a0, a1, d0, d1, n=5): return [self.gy(a0 + (a1 - a0) * i / (n - 1), d0 + (d1 - d0) * i / (n - 1)) for i in range(n)]

    def survey(self, A, D):
        """Ground at the four sides and the base of all walls."""
        w = .6; self.A, self.D = A, D; self.side = dict(front=self.along(-A / 2, A / 2, D / 2 + w, D / 2 + w), back=self.along(-A / 2, A / 2, -D / 2 - w, -D / 2 - w), right=self.along(A / 2 + w, A / 2 + w, -D / 2, D / 2), left=self.along(-A / 2 - w, -A / 2 - w, -D / 2, D / 2))
        every = sum(self.side.values(), []); self.low, self.high = min(every), max(every); self.base = self.low - .6; self.house.floor = self.base

    def storeys(self, eave, t, tall=False, knee=False, rise=.5):
        """Chooses the floor heights under a given eave: self.F ground floor,
        self.floors all of them, self.knee height of a wall above the last ceiling."""
        g = float(np.median(self.side['front'])); T = eave - t - .02 - g; best = None
        for n in (1, 2, 3):
            lo, hi = (n - 1) * 2.6 + 2.3, (n - 1) * 3.1 + 2.85
            for r in np.arange(.16, 1.5, .02) + self.bias:
                q = T - r; miss = max(0, lo - q, q - hi); cost = miss * 3 + abs(r - max(rise, .16 + self.bias)) + (.12 * n if not tall else 0)
                if best is None or cost < best[0]: best = (cost, n, r, miss)
        _, n, r, miss = best
        if T < 2.5: n, r = 1, min(.16, T - 2.25)
        q = T - r; self.knee = 0.
        if knee and 3.2 < q < 5.1 or (miss > .25 and 2.9 < q < 5.2): n = 1; self.knee = q - 2.75
        self.F = g + float(r); top = q if not self.knee else 2.75; h = (top - 2.55) / (n - 1) if n > 1 else 0
        h = min(max(h, 2.55), 3.1); self.floors = [self.F + h * i for i in range(n)]; self.n = n; self.h = h if n > 1 else 2.75; self.eave = eave; self.t = t; self.room = eave - t - self.floors[-1]
        if self.knee: self.attic = self.F + 2.75
        else: self.attic = eave + .15
        return self.floors

    def head(self, i=0):
        """Height of the window heads of storey i."""
        return min(self.floors[i] + 2.12, (self.eave - self.t - .22) if i == self.n - 1 and not self.knee else 1e9)

    # ---- bodies ----
    def body(self, name, a0, a1, d0, d1, form, eave, ridge, axis='a', over=.5, wall=None, base=None, roof=None, solid=True, **kw):
        """A part of the house with its own roof. over: overhang, one number
        or (front, right, back, left). base: only for parts that do not stand
        on the ground."""
        a0, a1, d0, d1 = min(a0, a1), max(a0, a1), min(d0, d1), max(d0, d1); rf = roof or self.roof; belly = kw.pop('belly', None)
        planes = PLANES(self.fr, a0, a1, d0, d1, form, eave, ridge, axis, kw)
        b = Body(name, self.fr.rect(a0, a1, d0, d1), planes, over, self.base if base is None else base, kw.pop('t', self.t), rf.main,
                 kw.pop('fascia', self.fascia), kw.pop('soffit', self.soffit), (wall or self.skin) if solid else None,
                 gutter=kw.pop('gutter', self.gutter), cap=rf.cap, valley=rf.valley, **kw)
        b.local = (a0, a1, d0, d1); b.stands = solid and base is None; b.belly = belly; return self.house.add(b)

    def ghost(self, name, of, a0, a1, d0, d1, over, wall=None):
        """More room under the roof of another body: walls only."""
        m = self.house[of]; a0, a1 = min(a0, a1), max(a0, a1)
        b = Body(name, self.fr.rect(a0, a1, d0, d1), m.planes, over, self.base, m.t, None, None, None, wall or self.skin, ghost=True); b.local = (a0, a1, d0, d1); b.stands = True; return self.house.add(b)

    # ---- walls ----
    def edge(self, name, side): return dict(front=FRONT, right=RIGHT, back=BACK, left=LEFT)[side] if isinstance(side, str) else side

    def s(self, name, side, u):
        a, t, n, l = self.house[name].edge(self.edge(name, side)); p = self.fr.at(u, 0) if side in ('front', 'back') else self.fr.at(0, u); return float((p - a) @ t)

    def put(self, name, side, u, y, w, h, make=None, **k):
        """A window with its middle at u and its sill at y; None if there is no room."""
        o = self.house.opening(name, self.edge(name, side), self.s(name, side, u), y, w, h, None, **k)
        if o and self.clear:
            p = o['a'] + o['t'] * o['s'] + o['n'] * .3; near_ = LineString([p - o['t'] * w / 2, p + o['t'] * w / 2])
            if self.sided and any(c is not None and c.distance(near_) < .22 for c in self.clear): self.house[name].holes[self.edge(name, side)].remove(o); return None
        if o: o['build'] = make or (k.get('sash') or self.sash).maker(self.rng); o.setdefault('sash', None)
        return o

    def range(self, name, side):
        """The free stretch of a wall in local measure."""
        q, a, t, n, l = self.house.wall(name, self.edge(name, side))
        a0, a1, d0, d1 = self.house[name].local; o = self.house[name].over
        return (a0 + o[LEFT], a1 - o[RIGHT]) if side in ('front', 'back') else (d0 + o[BACK], d1 - o[FRONT])

    def fill(self, name, side, floors=None, sizes=((1.1, 1.35),), every=3.2, **k):
        """Windows on a side that nobody designed. What sketch() finds only
        keeps the later draws, and so doors and garages, as they were; the
        windows that stay are set by redo() when all parts are there."""
        e = self.edge(name, side); row = self.house[name].holes.setdefault(e, []); old = {id(o) for o in row}; got = self.sketch(name, side, floors, sizes, every, **k)
        for o in row: o['wild'] = id(o) not in old and not o.get('door')
        keep = {q: k[q] for q in ('kind', 'bars', 'shutters', 'sash') if q in k}
        self.wild.append((name, e, side if isinstance(side, str) else 'front right back left'.split()[e], self.floors if floors is None else floors, [self.head(f) for f in range(len(self.floors))] if floors is None else [y + 2.12 for y in floors], sizes, every, k.get('skip', ()), keep, self.fr, k.get('basement', True))); return got

    def redo(self, rng):
        """Side and back walls: windows stand over each other on a few axes, in
        at most three sizes. A bath keeps its small window on every floor, a
        stair has a tall one between the floors."""
        fr0 = self.fr; self.sided = True
        for b in self.house.bodies:
            for i, row in b.holes.items():
                if i != 'gutters': row[:] = [o for o in row if not o.get('wild')]
        for name, e, side, floors, heads, sizes, every, skip, keep, fr, low in self.wild:
            self.fr = fr; u0, u1 = self.range(name, side); L = u1 - u0
            if L < 1.6 or not floors: continue
            back = side == 'back'; n = max(1, int(round(L / (every * (rng.uniform(.95, 1.15) if back else rng.uniform(1.05, 1.35)))))); w, h = sizes[int(rng.integers(len(sizes)))]; w = min(w, L / n - .5); h2 = h if rng.random() < .5 else max(.9, h - .25)
            lean = rng.choice((1., .8, 1.25), p=(.6, .2, .2)); at = [u0 + L * ((i + .5) / n) ** lean for i in range(n)]; job = ['room'] * n
            if n > 1 and not back and rng.random() < .55 or n > 2: job[int(rng.integers(n))] = 'bath'
            if n > 1 and len(floors) > 1 and rng.random() < (.4 if not back else .2): job[int(rng.integers(n))] = 'stair'
            if n > 2 and not back and rng.random() < .35: job[int(rng.integers(n))] = 'none'
            for u, j in zip(at, job):
                if j == 'stair' and len(floors) > 1:
                    y = floors[1] - .35; q = min(2.3, heads[1] - .1 - y); o = q > 1.2 and self.put(name, side, u, y, min(.85, w), q, **{**keep, 'kind': 'fixed'})
                    if o: continue
                    j = 'room'
                if j == 'none': continue
                for f, top in enumerate(heads):
                    if f == 0 and any(abs(u - q) < v for q, v in skip): continue
                    a, b = (.6, .7) if j == 'bath' else (w, h if f == 0 else h2)
                    if a < .4: continue
                    for du, k in ((0, 1), (0, .75), (.45, .75), (-.45, .75), (0, .5)):
                        if self.put(name, side, u + du, top - b * k, a, b * k, **keep): break
            if low: self.basement(name, side, at, rng)
        self.fr = fr0

    def bare(self, name, e, step=.35):
        """The largest part of a wall with nothing on it: middle, width, foot, height."""
        q, a, t, n, l = self.house.wall(name, e)
        if q.is_empty or l < 3: return None
        x0, y0, x1, y1 = q.bounds; y0 = max(y0, min(self.g(*(a + t * s)) for s in np.linspace(0, l, 5))); X, Y = np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step)
        if len(X) < 3 or len(Y) < 3: return None
        U, V = np.meshgrid(X, Y); M = shapely.contains_xy(q, U, V); best = (0, 0, 0, 0, 0); high = np.zeros(len(X), int)
        for r in [o['rect'] for o in self.house[name].holes.get(e, [])] + self.taken_wall.get((name, e), []): c = r.bounds; M &= ~((U > c[0] - .1) & (U < c[2] + .1) & (V > c[1] - .1) & (V < c[3] + .1))
        for r in range(len(Y)):
            high = np.where(M[r], high + 1, 0); open_ = []
            for c in range(len(X) + 1):
                v = high[c] if c < len(X) else 0; s = c
                while open_ and open_[-1][1] >= v: s, k = open_.pop(); best = max(best, (k * (c - s), r - k + 1, s, k, c - s))
                open_.append((s, v))
        _, r, s, k, w = best; return x0 + (s + w / 2) * step, w * step, y0 + r * step, k * step

    def relieve(self, rng, most=19.):
        """No wall stays bare over more than some 20 m2: another window on the
        line of the others, a low one in a tall foot, a louvre in a high gable."""
        by = {}
        for w in self.wild: by.setdefault(w[0], w)
        for b in self.house.bodies:
            if not b.solid or b.name.startswith('dormer') or b.name in ('hood', 'bay', 'gablet'): continue
            w0 = by.get(b.name); floors, heads, sizes, keep = (w0[3], w0[4], w0[5], w0[8]) if w0 else (self.floors, [self.head(f) for f in range(len(self.floors))], ((1.2, 1.3),), {})
            for e in range(4):
                pipes = 0
                for turn in range(7):
                    f = self.bare(b.name, e)
                    if not f or f[1] * f[3] < most * (1.3 if e == FRONT else 1.): break
                    s, w, y, h = f; own = [o for o in b.holes.get(e, []) if o.get('sash', 1) is None and .8 < o['w'] < 2.6 and .8 < o['h'] < 1.8]; size = (own[0]['w'], own[0]['h']) if own else sizes[0]; done = False
                    ss = [s] if w < 7 else [s - w / 4, s + w / 4]
                    for top in sorted(heads, reverse=True):
                        if y + .5 < top - size[1] and top < y + h + .3:
                            for v in ss:
                                for ds, k in ((0, 1.), (.3, .8), (-.3, .8), (0, .6)):
                                    if self.cut(b.name, e, v + ds, top - size[1] * k, min(size[0], w - .5), size[1] * k, keep): done = True; break
                    if not done:
                        g = max(self.g(*(self.house.wall(b.name, e)[1] + self.house.wall(b.name, e)[2] * (s + v))) for v in (-.5, 0, .5)); foot = max(y + .2, g + .5)
                        if y + h > g + 1.2 and self.F - g > 1. and y < self.F - .9: done = self.cut(b.name, e, s, max(foot, min(self.F, y + h) - 1.1), 1.2, min(.65, max(.4, min(self.F, y + h) - .3 - foot)), dict(kind='pair', shutters=False))
                    if not done and pipes < 2 and (turn or h < 1.5 or y < self.F + 1.6):   # a down pipe divides the wall
                        q, a, t, n, l = self.house.wall(b.name, e); P = Spot(a, t, n)
                        for v in (0, .2, -.2, .35, -.35, .45, -.45):
                            c = s + v * w; pole = q.intersection(box(c - .05, -1e3, c + .05, 1e4)); g = self.g(*P(c, 0, .1)[[0, 2]])
                            if pole.is_empty or pole.geom_type != 'Polygon' or pole.bounds[3] - max(g, pole.bounds[1]) < 1.8 or any(o['rect'].buffer(.12).intersects(pole) for o in b.holes.get(e, [])) or any(r.intersects(pole) for r in self.taken_wall.get((b.name, e), [])) or any(k is not None and k.distance(Point(*P(c, 0, .1)[[0, 2]])) < .1 for k in self.clear): continue
                            low = max(g - .1, pole.bounds[1]); top = pole.bounds[3] - .05; tone = shaded(self.fascia, .92)
                            def pipe(soup, near_, P=P, c=c, low=low, top=top, tone=tone):
                                if near_: P.slab(soup, c - .04, c + .04, low, top, .02, .10, tone, 'flr'); [P.slab(soup, c - .055, c + .055, z, z + .03, 0, .115, shaded(tone, .8), 'fulr') for z in np.arange(low + .6, top - .3, 2.1)]
                            self.extra.append(pipe); self.taken_wall.setdefault((b.name, e), []).append(box(c - .1, low, c + .1, top)); done = True; pipes += 1; break
                    if not done:
                        z = y + h * .55 if h > 2 else y + h * .3; P = Spot(*self.house.wall(b.name, e)[1:4]); k = .24 if h > 2.4 else .13; tone = shaded(self.fascia, .94)
                        def louvre(soup, near_, P=P, s=s, z=z, k=k, tone=tone):
                            if near_: P.slab(soup, s - k, s + k, z, z + 2.6 * k, 0, .05, tone, 'fudlr'); [P.quad(soup, s - k * .82, s + k * .82, z + k * (.3 + .5 * j), z + k * (.52 + .5 * j), .054, (62, 62, 60, 0)) for j in range(4)]
                        self.extra.append(louvre); self.taken_wall.setdefault((b.name, e), []).append(box(s - k - .1, z - .1, s + k + .1, z + 2.6 * k + .1))

    def cellar(self, rng):
        """A front on a high foot has basement windows under those of the floor."""
        if self.kind == 'garage' or rng.random() < .15: return
        for b in self.house.bodies:
            if not b.solid or not getattr(b, 'stands', False): continue
            for o in list(b.holes.get(FRONT, [])):
                if o.get('door') or abs(o['y'] - self.F) > 1.6 or o['y'] < self.F - .1: continue
                p = o['a'] + o['t'] * o['s'] + o['n'] * .5; g = max(self.g(*(p + o['t'] * v)) for v in (-.5, 0, .5)); top = self.F - .34; sill = max(g + .17, top - .75)
                if top - sill < .34 or not self.taken.is_empty and self.taken.distance(Point(*p)) < .8: continue
                self.cut(b.name, FRONT, o['s'], sill, min(1.15, max(.8, o['w'])), top - sill, dict(kind='pair', bars=None, shutters=False))

    def cut(self, name, e, s, y, w, h, keep):
        o = self.house.opening(name, e, s, y, w, h, None, **{q: v for q, v in keep.items() if q != 'sash'})
        if not o: return None
        p = o['a'] + o['t'] * s + o['n'] * .3; line = LineString([p - o['t'] * w / 2, p + o['t'] * w / 2])
        if any(b.intersects(o['rect']) for b in self.taken_wall.get((name, e), [])) or any(c is not None and c.distance(line) < .22 for c in self.clear): self.house[name].holes[e].remove(o); return None
        o['build'] = (keep.get('sash') or self.sash).maker(self.rng); o['sash'] = None; return o

    def sketch(self, name, side, floors=None, sizes=((1.1, 1.35),), every=3.2, chance=.8, sill=None, skip=(), jit=.25, basement=True, **k):
        """Windows in a loose rhythm over a side that nobody designed."""
        rng = self.rng; u0, u1 = self.range(name, side); L = u1 - u0
        if L < 1.6: return
        if side == 'back' and name in ('main', 'low') and floors is None or side == 'back' and name == 'low': self.patio(name, u0, u1, k.get('sash'))
        n = max(1, int(round(L / every))); at = [u0 + L * (i + .5) / n for i in range(n)]; got = 0
        for f, y in enumerate(self.floors if floors is None else floors):
            some = 0
            for i, u in enumerate(at):
                if f == 0 and any(abs(u - q) < w for q, w in skip): continue
                if rng.random() > chance and not (some == 0 and i == n - 1): continue
                w, h = sizes[int(rng.integers(len(sizes)))]; w = min(w, L / n - .5); top = y + 2.12
                if floors is None: top = self.head(f)
                if rng.random() < .16 and side != 'front': w, h = .65, .75
                if w < .4: continue
                x = u + rng.uniform(-jit, jit) * L / n
                for hh in (h, h * .75, .6):
                    if self.put(name, side, x, top - hh, w, hh, **k): some += 1; break
            got += some
        if basement: self.basement(name, side, at)
        return got

    def patio(self, name, u0, u1, sash=None):
        """A sliding door to the garden with a slab and a step, where the floor is near the ground."""
        if u1 - u0 < 5 or hasattr(self, 'slid'): return
        for q in self.rng.permutation((.3, .5, .7)):
            u = u0 + (u1 - u0) * float(q); s = self.s(name, 'back', u); a, t, n, l = self.house[name].edge(self.edge(name, 'back')); p = a + t * s; g = [self.g(*(p + n * e + t * v)) for e in (.05, 1.2) for v in (-1, 0, 1)]
            if max(g) > self.F - .03 or min(g) < self.F - .75: continue
            o = self.house.opening(name, self.edge(name, 'back'), s, self.F + .02, 1.9 if u1 - u0 < 9 else 2.4, 2.02, (sash or self.sash).maker(self.rng), dry=None, margin=.08, kind='pair', shutters=False, bars=None, door=True)
            if not o: continue
            class Blind:
                def __getattr__(self, _): return lambda *a, **k: None
            self.slid = True; self.ramps += steps(Blind(), self.g, p, None, n, 2.8, self.F, (146, 142, 134, 0), False, platform=1.6, side=t)[0]; self.extra.append(lambda soup, near_: near_ and steps(soup, self.g, p, None, n, 2.8, self.F, (146, 142, 134, 0), near_, platform=1.6, side=t)); return

    def basement(self, name, side, at, rng=None):
        """Low windows where the ground falls away from the floor."""
        for u in at:
            if (rng or self.rng).random() < .25: continue
            q = self.fr.at(u, self.range2(name, side)) if side in ('front', 'back') else self.fr.at(self.range2(name, side), u); g = self.g(*q); top = self.F - .38; sill = max(g + .42, top - 1.25)
            if top - sill > .38: self.put(name, side, u, sill, min(1.3, 1.1 * max(1, (top - sill))), top - sill, kind='pair', shutters=False)

    def range2(self, name, side): a0, a1, d0, d1 = self.house[name].local; return dict(front=d1 + .3, back=d0 - .3, right=a1 + .3, left=a0 - .3)[side]

    def gable_window(self, name, side, w=.9, h=1.1, y=None, **k):
        """A window in the triangle of a gable, as high as it fits."""
        u0, u1 = self.range(name, side); b = self.house[name]; y = max(self.attic, b.planes[:, 2].min() * 0 + self.attic) + .55 if y is None else y
        for s in (1, .8, .62):
            for dy in (0, -.25, -.5):
                o = self.put(name, side, (u0 + u1) / 2, y + dy, w * s, h * s, **k)
                if o: return o

    # ---- trim ----
    def belt(self, name, side, y, h, out, fin, sides='fud'):
        """A board or moulding along the visible part of a wall."""
        e = self.edge(name, side) if isinstance(side, str) else side
        def go(soup, near_):
            if not near_ and (e != FRONT or h < .17): return
            q, a, t, n, l = self.house.wall(name, e); P = Spot(a, t, n); band = q.intersection(box(-1, y + h * .45, l + 1, y + h * .55))
            for o in self.house[name].holes.get(e, []): band = band.difference(box(o['rect'].bounds[0] - .12, -1e3, o['rect'].bounds[2] + .12, 1e4)) if o['rect'].bounds[1] < y + h and o['rect'].bounds[3] > y else band
            for g in pieces(band, 1e-4):
                s0, _, s1, _ = g.bounds
                if not near_: s1 - s0 > 2 and P.quad(soup, s0, s1, y, y + h, .07, fin)
                elif s1 - s0 > .15: P.slab(soup, s0 - (out if s0 < .01 else 0), s1 + (out if s1 > l - .01 else 0), y, y + h, 0, out, fin, sides)
        self.extra.append(go)

    def belts(self, name, y, h, out, fin, sides='fud'):
        for s in ('front', 'right', 'back', 'left'): self.belt(name, s, y, h, out, fin, sides)

    def corners(self, name, fin, w=.12, out=.024, quoin=None):
        """Corner boards, or quoins when `quoin` gives the height of a block."""
        def go(soup, near_):
            if not near_: return
            for i in range(4):
                q, a, t, n, l = self.house.wall(name, i); P = Spot(a, t, n); g = [self.g(*(a + t * s)) for s in (0, l)]
                for s0, s1, gg in ((-out, w, g[0]), (l - w, l + out, g[1])):
                    if quoin and (i == BACK or i != FRONT and (s0 < 0) == (i == RIGHT) and SPARE['level'] > 0): continue
                    m = min(max((s0 + s1) / 2, .03), l - .03); band = q.intersection(box(m - .02, -1e3, m + .02, 1e4))
                    for p in pieces(band, 1e-4):
                        _, y0, _, y1 = p.bounds
                        if y1 - max(y0, gg) < .6: continue
                        y0 = max(y0, min(g) - .3); y1 -= .02
                        if not quoin: P.slab(soup, s0, s1, y0, y1, 0, out, fin, 'flr'); continue
                        y = max(y0, gg - .1); k = 0
                        while y + quoin < y1:
                            e = .14 * (k % 2); P.slab(soup, s0 - (0 if s0 < 0 else e), s1 + (e if s0 < 0 else 0), y + .012, y + quoin - .012, 0, .03, fin, 'fulr' if SPARE['level'] < 1 else 'flr'); y += quoin; k += 1
        self.extra.append(go)

    def boards(self, name, side, rows, fin, w=.16, out=.03, far=False):
        """Timber framing: rows of (s0, y0, s1, y1) centre lines in wall measure."""
        e = self.edge(name, side)
        def go(soup, near_):
            if not near_ and not far: return
            q, a, t, n, l = self.house.wall(name, e); P = Spot(a, t, n); o = out if near_ else .07
            free = q.difference(unary_union([r['rect'].buffer(.1, join_style=2) for r in self.house[name].holes.get(e, [])])) if self.house[name].holes.get(e) else q
            for s0, y0, s1, y1 in rows:
                for v in lines(LineString([(s0, y0), (s1, y1)]).intersection(free), .25):
                    A, B = v[0], v[-1]; d = (B - A) / np.linalg.norm(B - A); m = np.array([-d[1], d[0]]) * w / 2; c = [A - m, B - m, B + m, A + m]; F = jf = shaded(fin, .85 + .3 * abs(math.sin(s0 * 7 + y0 * 3)))
                    soup.face([P(*k, o) for k in c], F, P.N)
                    if near_:
                        for i, j, z in ((0, 1, -1), (2, 3, 1)): nn = P.T * m[0] * z + np.array([0, m[1] * z, 0]); soup.face([P(*c[i], 0), P(*c[j], 0), P(*c[j], o), P(*c[i], o)], F, nn / np.linalg.norm(nn))
        self.extra.append(go)

    # ---- doors ----
    def entry(self, name, side, u, make, w=1.0, h=2.1, stoop=1.8, platform=1.3, fin=(150, 144, 134, 0), rails=None, y=None, **k):
        """Front door with landing and steps. Moves along the wall until it fits."""
        y = self.F if y is None else y; o = None
        for du in (0, .3, -.3, .6, -.6, 1., -1.):
            for hh in (h, h - .1, h - .2, h - .3):
                o = o or hh > 1.94 and self.house.opening(name, self.edge(name, side), self.s(name, side, u + du), y, w, hh, make, dry=None, margin=.06, door=True)
        if not o: return None
        p = o['a'] + o['t'] * o['s']; out = o['n']; g = self.g(*(p + out * 1.6))
        if g > y + .5 or self.taken.distance(shapely.LineString([p + out * .5, p + out * 2.6])) < w / 2 + .1: self.house[name].holes[self.edge(name, side)].remove(o); return None
        if not hasattr(self, 'doorway'): self.doorway = (o, stoop, platform, y)
        ends = {}
        def go(soup, near_): steps(soup, self.g, p, None, out, stoop, y, fin, near_, platform=platform, rails=rails, side=o['t'])
        class Blind:
            def __getattr__(self, _): return lambda *a, **k: None
        ramps, end = steps(Blind(), self.g, p, None, out, stoop, y, fin, False, platform=platform, side=o['t'])
        self.sunk = max(getattr(self, 'sunk', 0.), max(self.g(*(p + out * d + o['t'] * s)) for d in (.1, .8, 1.4) for s in (-w / 2, 0, w / 2)) - y)
        self.extra.append(go); self.ramps += ramps; q = p + out * end
        self.doors.append(dict(x=round(float(p[0]), 2), z=round(float(p[1]), 2), y=round(float(y), 2), out=[round(float(v), 3) for v in out], foot=[round(float(v), 2) for v in q], main=not self.doors)); return o

    def drive(self, name, side, u, make, w=4.8, h=2.2):
        """A garage door at the height of the ground outside."""
        s = self.s(name, side, u); a, t, n, l = self.house[name].edge(self.edge(name, side)); g = [self.g(*(a + t * (s + e * w / 2) + n * .8)) for e in (-1, 0, 1)]; y = float(np.mean(g)) + .04
        if max(g) - min(g) > .5: return None
        o = self.house.opening(name, self.edge(name, side), s, y, w, h, make, dry=None, margin=.08, door=True)
        if o:
            p = o['a'] + o['t'] * o['s']; self.garages.append(dict(x=round(float(p[0]), 2), z=round(float(p[1]), 2), y=round(y, 2), out=[round(float(v), 3) for v in n], width=w))
        return o

    # ---- roof things ----
    def stack(self, a, d, w, k, top, fin, bottom=None, **kw):
        y0 = self.base if bottom is None else bottom; self.extra.append(lambda soup, near_: chimney(soup, self.fr, a, d, w, k, y0, top, fin, near_, **kw))
        if bottom is None: x = kw.get('wide') or w; self.clear.append(Polygon(self.fr.rect(a - x / 2, a + x / 2, d - k / 2, d + k / 2)))

    def roofbits(self, name, n=2, lights=0):
        """Vents, pipes and skylights, mostly on the back slope."""
        b = self.house[name]; a0, a1, d0, d1 = b.local; rng = self.rng
        def free(p, r):
            y = float(b.y(p))
            return all(o is b or o.ghost or o.solid is False or not Polygon(o.foot).buffer(r).contains(Point_(p)) or float(o.y(p)) < y - .3 for o in self.house.bodies)
        for i in range(n + lights):
            for _ in range(8):
                p = self.fr.at(rng.uniform(a0 + 1.5, a1 - 1.5), rng.uniform(d0 + 1.2, d0 + (d1 - d0) * .42) if rng.random() < .75 else rng.uniform(d0 + 1.2, d1 - 1.2))
                if not free(p, 1.): continue
                if i < n: k = 'pipe' if rng.random() < .5 else 'box'; self.extra.append(lambda soup, near_, p=p, k=k: near_ and vent(soup, b, p, k))
                else: self.extra.append(lambda soup, near_, p=p: skylight(soup, b, p, .75, 1.1, near_))
                break

    def spouts(self, fin, most=5):
        """Downspouts at the ends of the gutters, after the roofs are built."""
        def go(soup, near_):
            if not near_: return
            done = []
            for b in self.house.bodies:
                if not b.gutter or not b.solid: continue
                for i, s0, s1, top in b.holes.get('gutters', []):
                    q, a, t, n, l = self.house.wall(b.name, i); f, ft, _, fl = b.edge(i, False); off = float((a - f) @ ft); P = Spot(a, t, n)
                    for s in (s0 - off + .75, s1 - off - .8):
                        if len(done) >= most or not .05 < s < l - .1: continue
                        if any(np.hypot(*(P(s, 0)[[0, 2]] - e)) < 3.5 for e in done): continue
                        g = self.g(*(a + t * s + n * .1)); column = box(s - .05, g + .3, s + .13, top - b.t - .1)
                        if column.area < .1 or not q.buffer(.01).contains(column) or any(o['rect'].buffer(.12).intersects(column) for o in b.holes.get(i, [])): continue
                        spout(soup, P, s, top, g, b.over[i] + .03, fin); done.append(P(s, 0)[[0, 2]])
        self.extra.append(go)

    # ---- what people add over the years ----
    def high_row(self, rng):
        """Where a wall goes on for more than a metre and a half above its last
        windows (a tall hall, a stair, a wing with its own storeys), windows
        stand over them: narrow ones under the eave or a whole row."""
        n = 0
        for b in self.house.bodies:
            if not b.solid or not getattr(b, 'stands', False): continue
            for i in range(4):
                q, a, t, nn, l = self.house.wall(b.name, i); row = b.holes.get(i, [])
                if q.is_empty or l < 2 or not row: continue
                ends = [q.intersection(box(s - .02, -1e3, s + .02, 1e4)) for s in (.35, l - .35)]
                if any(e.is_empty for e in ends): continue
                top = min(e.bounds[3] for e in ends); last = max(p['y'] + p['h'] for p in row) - .35
                for o in sorted(row, key=lambda o: o['s']):
                    if o.get('door') or o['w'] < .6: continue
                    head = max(p['y'] + p['h'] for p in row if abs(p['s'] - o['s']) < (p['w'] + o['w']) / 2); free = top - head
                    if free < 1.5 or head < last or i != FRONT and rng.random() < .12: continue
                    h = float(np.clip(free - .95, .5, 1.25)); w = min(o['w'], 2.2) if h < .8 else min(o['w'], 1.5)
                    p = self.house.opening(b.name, i, o['s'], top - .28 - h, w, h, None, shutters=False)
                    if p: p['build'] = self.sash.maker(self.rng); p.setdefault('sash', None); n += 1
        return n

    def free(self, name, i, s0, s1, y0, y1):
        q, a, t, n, l = self.house.wall(name, i); r = box(s0, y0, s1, y1)
        return q.contains(r) and not any(b.intersects(r) for b in self.taken_wall.get((name, i), [])) and not any(o['rect'].buffer(.03).intersects(r) for o in self.house[name].holes.get(i, []))

    def slab_stack(self, fin, w, top):
        """The broad chimney of low homes: it stands in the front wall beside the door."""
        if not hasattr(self, 'doorway') or self.n > 1: return False
        o, stoop, platform, y = self.doorway; (name, i), row = o['wall'], self.house[o['wall'][0]].holes[o['wall'][1]]; q, a, t, n, l = self.house.wall(name, i)
        if name != 'main' or y - self.g(*(a + t * o['s'] + n * .5)) > .9: return False
        for m in sorted((-1, 1), key=lambda m: -min(l, max(0, l / 2 + m * (o['s'] - l / 2)))):
            s = o['s'] + m * (max(stoop, o['w'] + .5) / 2 + .12 + w / 2); r = box(s - w / 2 - .12, y - .2, s + w / 2 + .12, y + 2.2); hit = [p for p in row if p['rect'].intersects(r)]
            if s - w / 2 < .4 or s + w / 2 > l - .4 or any(p.get('door') or p['h'] > 1.95 for p in hit) or len([p for p in row if not p.get('door')]) - len(hit) < 1 or not q.contains(r.intersection(box(-9, y + .1, 99, y + 2)).buffer(-.05)): continue
            for p in hit:   # the window gives way, what is left beside the chimney stays a window
                row.remove(p); s0, y0, s1, y1 = p['rect'].bounds; s0, s1 = (s0, s - w / 2 - .22) if (s0 + s1) / 2 < s else (s + w / 2 + .22, s1)
                if s1 - s0 > .7:
                    e = self.house.opening(name, i, (s0 + s1) / 2, y0, s1 - s0, y1 - y0, None, **{k: p[k] for k in ('kind', 'bars', 'shutters') if k in p and s1 - s0 > 1.6})
                    if e: e['build'] = self.sash.maker(self.rng); e.setdefault('sash', None)
            c = a + t * s + n * .14 - self.fr.c; self.stack(float(c @ self.fr.r), float(c @ self.fr.f), w, .72, top, fin); self.taken_wall.setdefault((name, i), []).append(r); return True
        return False

    def beds(self, step=.25):
        """Where shrubs may stand along the foot of the walls: runs [x0, z0, x1, z1,
        ground, height up to the sill above, out x, out z] at the wall, clear of
        doors, garages, steps, porches, decks and other parts for 1.2 m."""
        bodies = [(b.name, Polygon(b.ring)) for b in self.house.bodies if b.solid and getattr(b, 'stands', False)]; block = [self.taken] + [c for c in self.clear if c is not None] + ([self.decked[1]] if hasattr(self, 'decked') else []) + [LineString([np.asarray(a)[[0, 2]], np.asarray(c)[[0, 2]]]).buffer(r) for a, c, r in self.ramps]
        for g in self.garages + self.doors: p, n = np.array([g['x'], g['z']]), np.array(g['out']); block.append(LineString([p - n * .3, p + n * 1.6]).buffer(g.get('width', 1.) / 2 + .15, cap_style=2))
        near_ = unary_union([b for b in block if not b.is_empty]); out = []
        for b in self.house.bodies:
            if not b.solid or not getattr(b, 'stands', False): continue
            rest = unary_union([q for n, q in bodies if n != b.name] + [near_])
            for e in range(4):
                q, a, t, n, l = self.house.wall(b.name, e); run = None
                for s in np.arange(step / 2 + .1, l, step):
                    p = a + t * s; g = self.g(*(p + n * .5)); strip = LineString([p + n * .12, p + n * 1.2]); h = 0
                    if q.contains(Point(s, g + .35)) and not rest.intersects(strip.buffer(step / 2, cap_style=2)):
                        h = min([2.6] + [o['y'] - g - .12 for o in b.holes.get(e, []) if abs(o['s'] - s) < o['w'] / 2 + .2 and o['y'] < g + 2.6] + [r.bounds[1] - g - .1 for r in self.taken_wall.get((b.name, e), []) if r.bounds[0] - .1 < s < r.bounds[2] + .1])
                    if run and (h < .3 or abs(h - run[2]) > .15 or s + step > l):
                        if run[1] - run[0] > .5: p0, p1 = a + t * run[0], a + t * run[1]; out.append([round(float(v), 2) for v in (*p0, *p1, run[3], run[2], *n)])
                        run = None
                    if h >= .3: run = [run[0], s + step / 2, min(run[2], h), min(run[3], g)] if run else [s - step / 2, s + step / 2, h, g]
        return out

    def furnish(self, rng):
        """Lamps and pots at the door, a planter below the big window, a meter
        and a heat pump at the side, corner boards on siding. Near only."""
        kind = self.kind; self.lamps = []
        def spot(name, i): q, a, t, n, l = self.house.wall(name, i); return Spot(a, t, n), l
        metal = (*pick(rng, ((44, 44, 46), (70, 62, 52), (196, 194, 188)), (6, 2, 1)), METAL)
        if hasattr(self, 'doorway'):
            o, stoop, platform, y = self.doorway; (name, i), s, w = o['wall'], o['s'], o['w']; P = Spot(o['a'], o['t'], o['n']); sides = (-1, 1) if kind in ('colonial', 'villa', 'tudor', 'craftsman') or rng.random() < .35 else (rng.choice((-1, 1)),)
            on = rng.random() < .62; slim = kind in ('modern', 'prairie', 'midcentury'); hl = .30 if slim else .24
            for m in sides:
                for off in (.24, .36, .5, -9):
                    c = s + m * (w / 2 + off)
                    if off > 0 and self.free(name, i, c - .1, c + .1, y + 1.62, y + 1.98): break
                if off < 0: continue
                if on:
                    self.house.__dict__.setdefault('glows', {}).setdefault((name, i), []).append((c, y + 1.8)); q = P(c, y + 1.8, .45); up = max(1.2, q[1] - self.g(q[0], q[2])); self.lamps.append([round(float(v), 3) for v in (*q, up, (3.6 if len(sides) > 1 else 5.2) / up ** 2)])   # the light grows with the square of the height
                def lamp(soup, near_, c=c, P=P, y=y, on=on):
                    if not near_: return
                    k = .05 if slim else .065; P.slab(soup, c - k, c + k, y + 1.66, y + 1.66 + hl, 0, .13, metal, 'udlr'); P.quad(soup, c - k, c + k, y + 1.66, y + 1.66 + hl, .13, (226, 212, 180, 241) if on else (118, 120, 116, 1))
                self.extra.append(lamp)
            if kind != 'modern' and rng.random() < .42 and stoop > 1.7 and not (kind == 'craftsman'):
                pot = (*pick(rng, ((130, 82, 62), (72, 74, 76), (176, 172, 162))), 0); leaf = pick(rng, ((58, 78, 40), (74, 92, 44), (52, 70, 44)))
                for m in (-1, 1) if rng.random() < .5 else (rng.choice((-1, 1)),):
                    c = s + m * (stoop / 2 - .2); h = float(rng.uniform(.3, .4)); top = float(rng.uniform(.3, .55))
                    def tub(soup, near_, c=c, h=h, top=top, P=P, y=y, pot=pot, leaf=leaf):
                        if not near_: return
                        k = .15; P.slab(soup, c - k, c + k, y, y + h, .1, .1 + 2 * k, pot, 'fulr'); P.slab(soup, c - k * .9, c + k * .9, y + h - .03, y + h - .02, .1 + .02, .1 + 1.9 * k, (52, 42, 34, 0), 'u'); bush(soup, P(c, y + h - .04, .25), k * 1.45, top + .08, leaf, turn=c * 7)
                    self.extra.append(tub)
            if kind == 'modern' and rng.random() < .75:
                for m in rng.permutation((-1, 1)):
                    n = next((n for n in (12, 9, 6) if self.free(name, i, *sorted((s + m * (w / 2 + .3), s + m * (w / 2 + .3 + n * .17))), y + .02, y + 2.3)), 0)
                    if n:
                        fin = ink((126, 90, 64), CLAD, 3)
                        self.extra.append(lambda soup, near_, m=m, n=n, P=P, s=s, w=w, y=y, fin=fin: near_ and [P.slab(soup, s + m * (w / 2 + .34 + j * .17) - .025, s + m * (w / 2 + .34 + j * .17) + .025, y + .02, y + 2.28, .03, .13, fin, 'flr') for j in range(n)]); break
        if kind in ('ranch', 'midcentury', 'stucco', 'cottage'):
            best = None
            for b in self.house.bodies:
                for o in b.holes.get(FRONT, []):
                    if o.get('door') or b.name.startswith('part') or o['w'] < 1.3: continue
                    P = Spot(o['a'], o['t'], o['n']); g = [self.g(*P(o['s'] + v, 0, e)[[0, 2]]) for v in (-o['w'] / 2 - .1, 0, o['w'] / 2 + .1) for e in (.05, .5)]
                    if .62 < o['y'] - max(g) and o['y'] - min(g) < 1.4 and max(g) - min(g) < .35 and (best is None or o['w'] > best[0]['w']): best = (o, P, min(g), max(g))
            if best and rng.random() < (.6 if kind in ('ranch', 'midcentury') else .3):
                o, P, g0, g1 = best; s0, s1 = o['s'] - o['w'] / 2 - .08, o['s'] + o['w'] / 2 + .08; h = g1 + min(.42, o['y'] - g1 - .3); fin = pick(rng, ((146, 88, 72, BRICK), ink((150, 140, 126), CLAD, 5), (150, 146, 138, 0))); leaf = pick(rng, ((58, 78, 40), (70, 84, 42), (50, 68, 44)))
                if self.free(o['wall'][0], o['wall'][1], s0, s1, g1 + .02, o['y'] - .14):
                    def bed(soup, near_, P=P, s0=s0, s1=s1, g0=g0, h=h, fin=fin, leaf=leaf):
                        if not near_: return
                        P.slab(soup, s0, s1, g0 - .2, h, 0, .5, fin, 'flr'); P.slab(soup, s0, s1, h, h + .05, 0, .54, (158, 154, 146, 0), 'fulr')
                        n = max(2, int((s1 - s0) / .7)); q = [.2 + .045 * math.sin(3.1 * j + g0 * 7) for j in range(n)]; k = (s1 - s0 - .1) / n
                        for j in range(n): P.slab(soup, s0 + .05 + k * j, s0 + .05 + k * (j + 1), h + .05, h + .05 + q[j] + .08, .07, .46, (*leaf, 9), 'fu' + ('l' if j == 0 or q[j] > q[j - 1] else '') + ('r' if j == n - 1 or q[j] > q[j + 1] else ''))
                    self.extra.append(bed)
        # Meter and heat pump, on a side the street hardly sees
        for side in rng.permutation(('right', 'left')):
            i = self.edge('main', side); P, l = spot('main', i); done = False
            for q in rng.permutation((.2, .35, .5, .65, .8)):
                c = l * float(q); g = max(self.g(*P(c + v, 0, .3)[[0, 2]]) for v in (-.5, 0, .5))
                if not self.free('main', i, c - .62, c + .62, g + .03, g + 1.75): continue
                pump = kind != 'garage' and rng.random() < .5; grey = (150, 152, 152, METAL)
                q_ = self.house.wall('main', i)[0].intersection(box(c - .39, g + 1.7, c - .35, 1e4)); head = min([o['rect'].bounds[1] - .06 for o in self.house['main'].holes.get(i, []) if o['rect'].bounds[0] - .1 < c - .37 < o['rect'].bounds[2] + .1 and o['y'] > g + 1.7] + [q_.bounds[3] - .12 if not q_.is_empty else g + 1.7])
                def set_(soup, near_, P=P, c=c, g=g, pump=pump, head=head):
                    if not near_: return
                    P.slab(soup, c - .5, c - .24, g + 1.2, g + 1.62, 0, .13, grey, 'fulrd'); P.slab(soup, c - .40, c - .34, g - .1, g + 1.2, 0, .05, grey, 'flr'); head > g + 2.2 and P.slab(soup, c - .385, c - .355, g + 1.62, head, 0, .035, shaded(grey, .8), 'flr')
                    if pump: P.slab(soup, c - .12, c + .62, g - .1, g + .72, .1, .42, (204, 204, 198, METAL), 'fulr'); P.quad(soup, c - .06, c + .42, g + .08, g + .62, .424, (52, 53, 54, METAL))
                self.extra.append(set_); done = True; break
            if done: break
        f = self.skin.rows[-1][1]; look = sum((int(f[q]) & 1) << q for q in range(3)) if len(f) > 3 and f[3] == CLAD else -1
        if kind in ('ranch', 'garage', 'midcentury') and look in (0, 1, 3): self.corners('main', self.fascia if kind != 'midcentury' else shaded(f, .8), .1)

    def deck(self, rng):
        """A wooden deck behind the house, where the floor lies well above the
        garden, with a glass door and, if it is low, steps down."""
        if hasattr(self, 'slid') or self.kind == 'garage' or rng.random() > .8: return False
        name = 'low' if 'low' in self.house.index else 'main'; e = self.edge(name, 'back'); q, a, t, n, l = self.house.wall(name, e); row = self.house[name].holes.setdefault(e, [])
        if l < 5.5: return False
        others = [Polygon(b.ring) for b in self.house.bodies if b.name != name and b.solid] + [self.taken]
        for m in rng.permutation((.28, .5, .72)):
            w, deep = min(l - .6, rng.uniform(3.4, 5.4)), rng.uniform(2.1, 3.1); s = float(np.clip(l * m, w / 2 + .3, l - w / 2 - .3)); P = Spot(a, t, n); y = self.F - .03
            plan = Polygon([P(s + i * w / 2, 0, o)[[0, 2]] for i, o in ((-1, .06), (1, .06), (1, deep + .5), (-1, deep + .5))]); g = [self.g(*P(s + i * w / 2, 0, o)[[0, 2]]) for i in (-1, 0, 1) for o in (.2, deep)]
            if not .45 < y - min(g) < 3.4 or max(g) > y - .25 or any(o.distance(plan) < .4 for o in others if not o.is_empty) or any(c is not None and c.distance(plan) < .1 for c in self.clear): continue
            keep = row[:]; row[:] = [o for o in row if not (o.get('wild') or o['wall'][1] == BACK and not o.get('door')) or abs(o['s'] - s) > o['w'] / 2 + 1.25 or o['y'] > self.F + 2.2]
            o = next((o for v in (0, .5, -.5) for hh in (2.05, 1.9) for o in [self.house.opening(name, e, s + v, self.F + .02, 1.9, hh, None, dry=None, margin=.05, kind='pair', shutters=False, bars=None, door=True)] if o), None)
            if not o: row[:] = keep; continue
            o['build'] = self.sash.maker(self.rng); wood = pick(rng, ((128, 116, 102, TIMBER), (142, 112, 84, TIMBER), (110, 106, 100, TIMBER))); solid = rng.random() < .4; pale = (*pick(rng, ((226, 224, 216), wood[:3], (72, 66, 60)), (3, 3, 1)), TIMBER); down = y - min(g); side = rng.choice((-1, 1)); low = down < 2.1
            corner = lambda i, d, h: P(s + i * w / 2, h, d)
            def go(soup, near_):
                P.slab(soup, s - w / 2, s + w / 2, y - .24, y, .01, deep, wood, 'fudlr' if near_ else 'fu')
                for i in (-1, 1): post(soup, corner(i * .94, deep - .12, 0)[[0, 2]], self.g(*corner(i * .94, deep - .12, 0)[[0, 2]]) - .3, y - .24, .13, wood, near_, fr=self.fr)
                gap = 1.0 if low else 0; runs = [((-1, .05), (-1, deep - .04)), ((1, .05), (1, deep - .04))]; edge = (-1 + (2 * gap / w if side < 0 else 0), 1 - (2 * gap / w if side > 0 else 0)); runs.append(((edge[0], deep - .04), (edge[1], deep - .04)))
                for (i, c), (j, d) in runs:
                    A, B = corner(i, c, y), corner(j, d, y); u = (B - A) / np.linalg.norm(B - A); m = np.array([-u[2], 0, u[0]]); up = np.array([0, 1., 0])
                    if solid or not near_:
                        f = ink(pale[:3], CLAD, 3) if near_ else pale; h0 = .1 if solid else .55
                        for z in (-1, 1) if near_ else (1,): soup.face([A + up * h0 + m * .02 * z, B + up * h0 + m * .02 * z, B + up * .93 + m * .02 * z, A + up * .93 + m * .02 * z], f, m * z)
                    else:
                        for h in (.12, .33, .54, .75): soup.box(A + up * h - m * .015, B - A, m * .03, up * .09, pale, 'vVwW')
                        for z in range(int(np.linalg.norm(B - A) / 1.6) + 1): soup.box(A + u * min(z * 1.6, np.linalg.norm(B - A) - .08) - m * .04, u * .08, m * .08, up * .95, pale, 'uUvV')
                    if near_: soup.box(A + up * .93 - m * .06, B - A, m * .12, up * .04, pale, 'vVwW')
                if low: steps(soup, self.g, P(s + side * (w / 2 - .5), 0, deep - .02)[[0, 2]], None, n, .92, y - .02, wood, near_, platform=.02, side=t)
            class Blind:
                def __getattr__(self, _): return lambda *a, **k: None
            if low: self.ramps += [(P(s - w / 2 + .5, y, .1), P(s - w / 2 + .5, y, deep), .5), (P(s + w / 2 - .5, y, .1), P(s + w / 2 - .5, y, deep), .5), (P(s - w / 2 + .3, y, deep / 2), P(s + w / 2 - .3, y, deep / 2), deep / 2)] + steps(Blind(), self.g, P(s + side * (w / 2 - .5), 0, deep - .02)[[0, 2]], None, n, .92, y - .02, wood, False, platform=.02, side=t)[0]
            self.extra.append(go); self.taken_wall.setdefault((name, e), []).append(box(s - w / 2, y - 3, s + w / 2, y + 1.1)); self.decked = (name, plan); return True
        return False

    def lived(self, rng):
        """What gathers on the walls the street sees from the side: hoods of
        fans and a tap with its hose. Near only."""
        white, grey = (214, 214, 208, METAL), (150, 152, 152, METAL)
        for name, e, side in dict.fromkeys((w[0], w[1], w[2]) for w in self.wild):
            q, a, t, n, l = self.house.wall(name, e); P = Spot(a, t, n)
            if l < 4 or side == 'front': continue
            def place(w, h, y, tries=6, over=False):
                for _ in range(tries):
                    s = float(rng.uniform(w / 2 + .35, l - w / 2 - .35)); g = max(self.g(*P(s + v, 0, .25)[[0, 2]]) for v in (-w / 2, 0, w / 2)); z = g + y if over else y
                    if self.free(name, e, s - w / 2 - .05, s + w / 2 + .05, z, z + h) and z > g: self.taken_wall.setdefault((name, e), []).append(box(s - w / 2 - .1, z - .1, s + w / 2 + .1, z + h + .1)); return s, z, g
            for y in [self.F + 2.15] * int(rng.integers(0, 3)) + ([self.floors[1] + 2.05] * int(rng.integers(0, 2)) if self.n > 1 else []):
                at = place(.2, .2, y)
                if at: s, z, g = at; f = white if rng.random() < .6 else grey; self.extra.append(lambda soup, near_, P=P, s=s, z=z, f=f: near_ and (P.slab(soup, s - .1, s + .1, z, z + .2, 0, .09, f, 'fulr'), P.quad(soup, s - .08, s + .08, z + .015, z + .11, .094, (58, 58, 58, METAL))))
            if side != 'front' and rng.random() < .4 and not hasattr(self, 'tapped'):
                at = place(.5, .6, .45, over=True)
                if at:
                    self.tapped = True; s, z, g = at; f = (*pick(rng, ((58, 92, 62), (70, 74, 78), (150, 128, 70))), 0)
                    def hose(soup, near_, P=P, s=s, z=z, f=f):
                        if not near_: return
                        k = [(s + .21 * math.cos(v), z + .25 + .21 * math.sin(v)) for v in np.arange(8) * math.pi / 4]
                        for (s0, y0), (s1, y1) in zip(k, k[1:] + k[:1]):
                            c0, c1 = (s0 * .45 + s * .55, y0 * .45 + (z + .25) * .55), (s1 * .45 + s * .55, y1 * .45 + (z + .25) * .55)
                            soup.face([P(s0, y0, .11), P(s1, y1, .11), P(*c1, .11), P(*c0, .11)], f, P.N); soup.face([P(s0, y0, 0), P(s1, y1, 0), P(s1, y1, .11), P(s0, y0, .11)], shaded(f, .7))
                        P.slab(soup, s - .02, s + .02, z + .46, z + .62, 0, .1, (120, 104, 66, METAL), 'fulr')
                    self.extra.append(hose)

    def dormer(self, name, u, w, d, high, form='gable', rise=.8, over=.18, t=.13, sill=.14, **win):
        """A dormer on the front slope of the main roof, its face at depth d and
        `high` from the roof to its eave. It stays below the ridge and ends
        where its own roof meets the slope. None if there is no room."""
        a0, a1, d0, d1 = self.house['main'].local; mid = (d0 + d1) / 2; run = (self.ridge - self.eave) / ((d1 - d0) / 2); y = self.eave + run * (d1 - d); top = self.ridge - .14
        if form == 'shedf': high = min(high, (d - mid) * run - .1); k = .3 * run; long = high / (run - k); end = d - long - .05; ev, pk = y + high - over * k, y + high + k * long
        else:
            if y + high + rise > top: q = y + high + rise - top; high -= q * .6; rise -= q * .4
            long = (high + rise) / run + .3; end = max(d - long, mid + .02); ev, pk = y + high, y + high + rise
        if high < .72 or rise < .25 and form != 'shedf': return None
        self.body(name, u - w / 2, u + w / 2, end, d + over, form, ev, pk, 'a' if form == 'shedf' else 'd', (over, over, 0, over), base=y - .7, t=t, gutter=None)
        h = high - t - sill - .1; o = self.put(name, 'front', u, y + sill, win.pop('ww', w * .56), h, dry=None, margin=.03, shutters=False, **win)
        return y

    # ---- triangles ----
    def build(self, near_, most=2700):
        """The near version is built with less and less relief on the sides
        and the back until the home keeps to its budget."""
        if not hasattr(self, 'dressed'):
            self.dressed = True; rows = [(o['build'].look, o['wall'], o['s'], o['w'], o['y'], o['h'], o['y'] > self.F + 2.2) for b in self.house.bodies for i, r in b.holes.items() if i != 'gutters' for o in r if hasattr(o['build'], 'look')]
            dress(sorted(rows, key=lambda q: (q[1], q[2])), np.random.default_rng(self.seed), self.kind)
        for level in range(5 if near_ else 1):
            SPARE['level'] = level; o = self.once(near_)
            if len(o['tri']) <= most: break
        SPARE['level'] = 0; return o

    def once(self, near_):
        s = Soup(); h = self.house
        for b in h.bodies: b.holes.pop('gutters', None)
        if not near_:   # from afar only the larger windows, the front first
            row = [o for b in h.bodies for i, r in b.holes.items() for o in r if 'sash' in o]
            row.sort(key=lambda o: -o['w'] * o['h'] * (1.6 if o['wall'][1] == FRONT else 1.))
            for i, o in enumerate(row): o['far'] = i < 20 and o['w'] * o['h'] > .4
        h.roofs(s, near_); h.walls(s, near_)
        for b in h.bodies:
            for i, row in b.holes.items():
                if i == 'gutters': continue
                for o in row:
                    if near_ or o.get('far', True): o['build'](s, o, near_)
        for b in h.bodies:
            if b.solid and not getattr(b, 'stands', True) and getattr(b, 'belly', None):
                q = Polygon(b.ring)
                for o in h.bodies:
                    if o is not b and o.solid and o.base < b.base and near(o, b): q = q.difference(Polygon(o.ring))
                s.region(q, lambda v: np.c_[v[:, 0], np.full(len(v), b.base), v[:, 1]], (0, -1, 0), b.belly)
        for e in self.extra: e(s, near_)
        return s.arrays()


from shapely.geometry import Point as Point_, LineString
from kernel import roof as roof_


def PLANES(fr, a0, a1, d0, d1, form, eave, ridge, axis, kw): return roof_(fr, a0, a1, d0, d1, form, eave, ridge, axis, **{k: kw.pop(k) for k in ('clipped', 'steep') if k in kw}, cap=kw.pop('hipcap', 0.))
