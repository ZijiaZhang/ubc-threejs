"""Fronts of apartment houses and rows: a front is a string of bays, a style says what the bays are made of.

Bays: w window of two lights, W of three, 1 a small one, n a narrow one, . blank, B a hung balcony, L a loggia, C a balcony between two
columns, P a bay that stands out before the wall, D the entrance with windows over it, S a stair with a tall window, d a door with
steps, G a garage door, T a garden door on the ground floor. 'wBw|P' repeats the part before the bar and ends with the rest.
"""
from types import SimpleNamespace
from parts import *

WIDE = dict(w=3.6, W=4.3, n=1.7, P=5.8, C=4.8, B=4.4, L=4.2, D=4.2, S=2.9, d=2.3, G=3.1, T=3.6); WIDE['1'] = 2.6; WIDE['.'] = 1.3; WIDE[','] = .6
HEAD = 2.36


def style(**k):
    d = dict(skin=WHITE, base=None, top=None, bands=(), nf=3, y0=.3, fh=2.9, frame=DARK, sill=None, trim=None, sillh=.8, rail='picket', railskin=BLACK, slab=Skin((196, 190, 180)), panel=None,
             depth=1.5, bay=None, bayspec='W', bayout=.9, column=None, columntop=None, colw=.5, win=.1, gap=.17, door=Skin((96, 52, 40), 'timber'), steps=CONCRETE, canopy=BLACK, pipes=0, pipeskin=STEEL, topposts=None, rows=1, cols=2, wide=1., flatfrom=99, lowrows=None, foot=-1.6, blind=.16, reveal=None, soffit=None, roofed=True)
    d.update(k); return SimpleNamespace(**d)


def but(st, **k): d = dict(vars(st)); d.update(k); return SimpleNamespace(**d)


def bays(L, spec):
    rep, bar, tail = spec.partition('|'); wt = lambda s: sum(WIDE[c] for c in s)
    if not bar: rep, tail = '', rep
    n = max(0, round((L - wt(tail)) / wt(rep))) if rep else 0
    if not tail and n == 0: n = 1
    letters = rep * n + tail; k = L / wt(letters); out, s = [], 0.
    for c in letters: out.append((c, s, s + WIDE[c] * k)); s += WIDE[c] * k
    return out


def level(W, s): q = W.p0 + W.t * s; return float(W.B.ground(np.array([q[0]]), np.array([q[1]]))[0])


def win(W, st, m, w, y, c, f):
    """One window of a floor, middle m, width w."""
    n = {'w': st.cols, 'W': 3, '1': 1, 'n': 1}.get(c, 2); last = st.lowrows if f == 0 and st.lowrows else st.rows
    window(W, m - w / 2, m + w / 2, y + (st.sillh if c != 'W' else st.sillh - .12), y + HEAD, cols=[1, 1.5, 1] if n == 3 else n, rows=last, frame=st.frame, depth=st.win, sill=st.sill, trim=st.trim, blind=st.blind, reveal=st.reveal,
           split=.28, flat=f >= st.flatfrom, stain='auto' if W.B.rng.random() < .33 else None)


def project(W, s0, s1, out, y0, y1, skin, wrap=(False, False), far=True):
    """The front wall of a bay that stands out by `out`. wrap: the bay goes round the corner of the house at that end."""
    B = W.B; a = s0 - (out if wrap[0] else -.02 if s0 < .02 else 0); b = s1 + (out if wrap[1] else -.02 if s1 > W.L - .02 else 0); p = lambda s, d: W.p0 + W.t * s + W.n * d
    if y1 >= W.y1 - .01: W.items.append((s0, s1, max(y0, W.y0), W.y1, 'hole', None))
    for k, (u, v) in (('l', ((a, 0), (a, out))), ('r', ((b, out), (b, 0)))):
        if wrap[k == 'r']: continue
        V = Wall(B, p(*u), p(*v), y0, y1, skin, far=far); V.side = True; yield V
    V = Wall(B, p(a, out), p(b, out), y0, y1, skin, far=far); V.side = False; yield V


def columns(W, s0, s1, st, f0, f1, d, y):
    """Two columns and the slabs with their rails between them. Returns the corners of the bay on the plan."""
    B = W.B; k = st.colw; col = st.column or st.skin; top = y(f1)
    for a in (s0 + k / 2 + .05, s1 - k / 2 - .05):
        q = W.p0 + W.t * a + W.n * (d - k / 2); g = level(W, a)
        W.block(a - k / 2, a + k / 2, g - .5, top, d - k, d, col, 'flrk')
        if W.isfar: W.block(a - k / 2, a + k / 2, g - .5, top, d - k, d, col, 'flr', where='far')
        if st.columntop: W.block(a - k / 2 - .06, a + k / 2 + .06, top - .3, top, d - k - .06, d + .06, st.columntop, 'flrkb')
        W.block(a - k / 2 - .07, a + k / 2 + .07, g - .5, g + .7, d - k - .07, d + .07, st.steps, 'flrt')
    for f in range(f0, f1):
        a, b = s0 + k + .05, s1 - k - .05
        W.block(a, b, y(f) - .22, y(f), 0, d - .1, st.slab, 'ftb')
        r = lambda s, dd: tuple(W.p0 + W.t * s + W.n * dd)
        rail(B, [r(a, d - .18), r(b, d - .18)], y(f), kind=st.rail, skin=st.railskin, panel=st.panel, gap=st.gap)
        if W.isfar: W.quad(a, b, y(f) - .22, y(f), d - .15, st.slab, None, 'far'); W.quad(a, b, y(f), y(f) + 1., d - .15, Skin(st.railskin.rgb * .3 + np.asarray(st.skin.rgb, float) * .42, 'plaster') if st.rail != 'glass' else st.panel or GALV, None, 'far')
        clutter(W, a, b, y(f), d - .2)
    A, C = W.p0 + W.t * s0, W.p0 + W.t * s1 + W.n * d
    return (min(A[0], C[0]), min(A[1], C[1]), max(A[0], C[0]), max(A[1], C[1]), tuple(W.n))


def facade(W, spec, st, inner=False):
    """Fills one wall. Returns the plan rectangles of its column bays (for their roofs)."""
    B = W.B; y = lambda f: st.y0 + st.fh * f; nf = st.nf; L = W.L; found = []
    wrap = (spec.startswith('<'), spec.endswith('>')); spec = spec.strip('<>')
    if st.base: W.paint(0, L, -9, y(0) + st.base[1], st.base[0])
    if st.top: W.paint(0, L, y(nf - st.top[1]) - .22, W.y1, st.top[0])
    for a, b, k in st.bands:
        if W.L > .3: W.quad(0, L, a, b, .03, k, where='near' if b - a < .16 else 'both')
    B_ = bays(L, spec)
    for i, (c, s0, s1) in enumerate(B_):
        m = (s0 + s1) / 2; k = s1 - s0
        if st.pipes and i and i % st.pipes == 0 and 'C' not in (c, B_[i - 1][0]) and not W.plain: pipe(W, s0 - .2, level(W, s0), W.y1 - .15, st.pipeskin)
        if c in '.,': continue
        if c == 'P' and st.bay is not None:
            for V in project(W, s0, s1, st.bayout, st.foot, W.y1, st.bay, (wrap[0] and i == 0, wrap[1] and i == len(B_) - 1)):
                V.plain = W.plain; s = but(st, bay=None, skin=st.bay, base=st.base if st.base and st.base[1] < 1.4 else None, bands=[q for q in st.bands])
                facade(V, st.bayspec if not V.side else '.', s, True); V.done()
            continue
        if c == 'S':
            window(W, m - .85, m + .85, y(1) - .3, y(nf) - .9, cols=2, rows=2 * (nf - 1), frame=st.frame, depth=st.win, sill=st.sill, trim=st.trim, lit=(False, 3)); entrance(W, m, 1.9, st, level(W, m), y(0)); continue
        if c == 'C': found.append(columns(W, s0, s1, st, 1, nf if st.roofed else nf - 1, st.depth, y))
        if c == 'C' and not st.roofed:                           # the top balcony: thin posts instead of the columns
            r = lambda s, dd: tuple(W.p0 + W.t * s + W.n * dd); d = st.depth
            W.block(s0 + .1, s1 - .1, y(nf - 1) - .22, y(nf - 1), 0, d - .05, st.slab, 'flrtb'); rail(B, [r(s0 + .2, .0), r(s0 + .2, d - .2), r(s1 - .2, d - .2), r(s1 - .2, 0)], y(nf - 1), kind=st.rail, skin=st.railskin, panel=st.panel, gap=st.gap)
            for a in (s0 + .3, s1 - .3): W.block(a - .1, a + .1, y(nf - 1), W.y1, d - .4, d - .2, st.topposts or st.railskin, 'flrk')
        for f in range(nf):
            Y = y(f)
            if c in 'wW1nP':
                win(W, st, m, {'w': min(1.75 * st.wide, k * .62), 'W': min(2.75 * st.wide, k * .72), '1': 1.0 * st.wide, 'n': .75, 'P': 2.6}[c], Y, c, f)
            elif c == 'C' or c == 'B' or c == 'T':
                w = min(2.9, k * .66)
                if c == 'T' and f: win(W, st, m, min(1.75 * st.wide, k * .62), Y, 'w', f); continue
                window(W, m - w / 2, m + w / 2, Y + .05, Y + HEAD, cols=3, rows=1, frame=st.frame, depth=st.win, reveal=st.reveal, blind=.1, flat=f >= st.flatfrom)
                if c == 'B' and f: balcony(W, s0 + .25, s1 - .25, Y, st.depth, slab=st.slab, kind=st.rail, skin=st.railskin, panel=st.panel, gap=st.gap)
            elif c == 'L':
                if f == 0 and Y < 1: window(W, m - 1.35, m + 1.35, Y + .05, Y + HEAD, cols=3, frame=st.frame, depth=st.win); continue
                recess(W, s0 + .3, s1 - .3, Y, Y + st.fh - .3, 1.3, st.skin, st.panel if st.rail == 'x' else None, ceiling=st.slab, frame=st.frame)
                r = lambda s, d: tuple(W.p0 + W.t * s + W.n * d); rail(B, [r(s0 + .3, -.06), r(s1 - .3, -.06)], Y, kind=st.rail, skin=st.railskin, panel=st.panel, gap=st.gap)
                W.block(s0 + .22, s1 - .22, Y - .16, Y + .02, 0, .05, st.slab, 'ftb')
            elif c == 'D':
                if f == 0: entrance(W, m, min(3.0, k * .72), st, level(W, m), Y)
                else: win(W, st, m, min(2.75 * st.wide, k * .66), Y, 'W', f)
            elif c == 'd':
                if f == 0: stoop(W, m, st, level(W, m), Y)
                else: win(W, st, m, min(1.05 * st.wide, k * .5), Y, '1', f)
            elif c == 'G':
                if f == 0: garage(W, m - min(1.3, k * .43), m + min(1.3, k * .43), level(W, m) + .04, level(W, m) + 2.2, st)
                else: win(W, st, m, min(1.75, k * .6), Y, 'w', f)
    return found


def garage(W, a, b, y0, y1, st):
    skin = getattr(st, 'gate', None) or Skin((206, 204, 198), 'metal')
    W.hole(a, b, y0, y1, far=skin.tone(.9)); W.reveal(a, b, y0, y1, .16, st.trim or st.skin, 'lrt')
    n = 4; h = (y1 - y0) / n
    for i in range(n): W.B.face([W.at(a, y0 + h * i, -.16), W.at(b, y0 + h * i, -.16), W.at(b, y0 + h * i + h, -.13), W.at(a, y0 + h * i + h, -.13)], skin, where='near', tone=[.86, .86, 1.04, 1.04])


def entrance(W, m, w, st, g, y):
    """Glazed doors with side lights under a flat canopy, steps down to the path."""
    a, b = m - w / 2, m + w / 2; W.B.lantern(W.at(m, y + 2.35, 1.1), .4); W.B.entry(W, m, y, g, w + .5)
    shop(W, a, b, y + .02, y + 2.5, panes=4 if w > 2.4 else 2, frame=st.frame, base=0, door_at=(1, 2) if w > 2.4 else 1, transom=.35, depth=.3, room=Room(a - .8, b + .8, y + .02, 6, True), sheets=False)
    canopy(W, a - .35, b + .35, y + 2.62, out=1.7, skin=st.canopy, thick=.2, rods=False, under=st.slab)
    for s in (a - .24, b + .24): sconce(W, s, y + 1.85, power=.12)
    if y - g > .08: steps(W, a - .25, b + .25, g, y + .0, tread=.3, skin=st.steps, landing=1.4, rail_skin=st.railskin)
    else: W.B.ramp(W.at(m, y, 0), W.at(m, y, .3), w / 2)


def stoop(W, m, st, g, y, w=.95, hood=True, side=.0):
    """A house door: a painted leaf, a hood, steps with a rail."""
    door(W, m - w / 2, m + w / 2, y + .02, y + 2.12, st.door, frame=st.trim or st.frame, depth=.16)
    if hood: W.block(m - .85, m + .85, y + 2.4, y + 2.55, 0, .95, st.canopy, 'flrtb')
    sconce(W, m + w / 2 + .3, y + 1.85, power=.18); W.B.entry(W, m, y, g, 1.6)
    if y - g > .08: steps(W, m - .8, m + .8, g, y, tread=.28, skin=st.steps, landing=1.05, rail_skin=st.railskin)


def shellwalls(B, poly, specs, st, top, plain=None, foot=-1.6, far=None):
    """Walls round an outline. specs: function (middle a, middle b, normal a, normal b, length) -> bays. Returns the column bays."""
    out = []; E = []
    for p, q in edges(poly):
        L = math.dist(p, q); t = ((q[0] - p[0]) / L, (q[1] - p[1]) / L); n = (-t[1], t[0]); m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        E.append([p, q, L, n, m, specs(*m, *n, L) if L > 1.6 else '.'])
    for i in range(len(E)):                                      # a bay goes round a corner only if both walls want it
        j = (i + 1) % len(E)
        if not (E[i][5].endswith('>') and E[j][5].startswith('<')): E[i][5] = E[i][5].rstrip('>'); E[j][5] = E[j][5].lstrip('<')
    for p, q, L, n, m, spec in E:
        W = Wall(B, p, q, foot, top, st.skin, plain=bool(plain and plain(*m, *n)))
        out += facade(W, spec, st); W.done()
    return out


def lamps(B, spots): B.lamps = getattr(B, 'lamps', []) + spots


def lowwall(B, pts, h, skin, cap, thick=.32, fence=None, gates=(), walk=True, step=5.):
    """A garden wall along points, following the ground, with a cap, and a railing on it. gates: (distance, width) from the start."""
    run = 0.
    for p, q in zip(pts[:-1], pts[1:]):
        p, q = np.asarray(p, float), np.asarray(q, float); L = float(np.hypot(*(q - p))); t = (q - p) / L; n = np.array([-t[1], t[0]])
        cuts = [0.]
        for s, w in gates:
            if run <= s <= run + L: cuts += [s - run - w / 2, s - run + w / 2]
        cuts.append(L)
        for a, b in zip(cuts[::2], cuts[1::2]):
            if b - a < .4: continue
            m = max(1, round((b - a) / step)); xs = np.linspace(a, b, m + 1); Q = [p + t * s for s in xs]; g = B.ground(np.array([v[0] for v in Q]), np.array([v[1] for v in Q])); e = thick / 2
            for i in range(m):
                A, C = Q[i], Q[i + 1]; ga, gb = float(g[i]), float(g[i + 1]); P = lambda v, d, y: (v[0] + n[0] * d, y, v[1] + n[1] * d)
                B.face([P(A, e, ga - .4), P(C, e, gb - .4), P(C, e, gb + h), P(A, e, ga + h)], skin, where='near'); B.face([P(C, -e, gb - .4), P(A, -e, ga - .4), P(A, -e, ga + h), P(C, -e, gb + h)], skin, where='near')
                k = e + .05
                for d, s in ((k, 1), (-k, -1)):
                    f = [P(A, d, ga + h), P(C, d, gb + h), P(C, d, gb + h + .08), P(A, d, ga + h + .08)]; B.face(f if s > 0 else f[::-1], cap, where='near')
                B.face([P(A, k, ga + h + .08), P(C, k, gb + h + .08), P(C, -k, gb + h + .08), P(A, -k, ga + h + .08)], cap, where='near')
                B.face([P(A, k, ga + h), P(A, -k, ga + h), P(C, -k, gb + h), P(C, k, gb + h)], cap, where='near', tone=.7)
                if fence: slant(B, A, C, ga + h + .08, gb + h + .08, fence, BLACK)
            for end, s in ((Q[0], g[0]), (Q[-1], g[-1])):                 # piers at the ends and at the gates
                w = .27; B.box(end[0] - w, end[0] + w, s - .4, s + h + .25, end[1] - w, end[1] + w, skin, skip='bt', where='near'); w = .33; B.box(end[0] - w, end[0] + w, s + h + .25, s + h + .36, end[1] - w, end[1] + w, cap, where='near')
            if walk: B.fence(tuple(Q[0]), tuple(Q[-1]), thick / 2 + .03, h + (fence or 0))
        run += L


def slant(B, p, q, y0, y1, h, skin, gap=.16):
    """An iron railing between two heights."""
    p, q = np.asarray(p, float), np.asarray(q, float); L = float(np.hypot(*(q - p))); t = (q - p) / L; m = max(1, round(L / gap)); P = lambda s, y: (p[0] + t[0] * s, y0 + (y1 - y0) * s / L + y, p[1] + t[1] * s)
    for y, w in ((h - .02, .045), (.1, .035)): B.beam(P(0, y), P(L, y), w, .035, skin, skip='e' if y > .5 else 'eb')
    for i in range(m + 1): s = min(max(L * i / m, .01), L - .01); w = .022 if i % 14 == 0 else .009; B.face([P(s - w, 0 if w > .02 else .1), P(s + w, 0 if w > .02 else .1), P(s + w, h), P(s - w, h)], skin, where='near', plain=True)
