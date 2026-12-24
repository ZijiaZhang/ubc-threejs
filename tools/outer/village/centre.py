"""The two towers, the shops with the green metal roofs and the college with the copper ridge."""
from facade import *
from mixed import bushes, planter

# ------------------------------------------------------------ towers
CONC = Skin((194, 191, 182), 'plaster', dirt=1.5); DIRTY = Skin((176, 173, 164), 'plaster', dirt=1.5); GREY = Skin((112, 116, 118), 'siding', 7); TFRAME = Skin((52, 56, 58), 'metal'); TSLAB = Skin((206, 203, 194), 'plaster'); TRAIL = Skin((48, 50, 52), 'metal')
FL, Y0, N = 2.93, .35, 12


def tower_wall(W, spec, low=3):
    """Stacks from the ground to the roof: r wide three-light windows over grey panels, n a narrow stack, l loggias with a railing, . bare concrete."""
    WD = dict(r=4.4, n=1.7, l=4.4, e=4.4); WD['.'] = 1.5; WD['-'] = .7
    k = W.L / sum(WD[c] for c in spec); s = 0.; B = W.B; y = lambda f: Y0 + FL * f
    for f in range(1, N): W.quad(0, W.L, y(f) - .06, y(f) - .0, .012, DIRTY, where='near')          # the joint of each pour
    for c in spec:
        a, b = s, s + WD[c] * k; s = b; m = (a + b) / 2
        if c in '.-': continue
        if c in 'rn':
            w = 2.7 if c == 'r' else .95
            W.paint(m - w / 2, m + w / 2, y(0) + .2, y(N) - .55, GREY if c == 'n' else CONC.tone(.93), far=c == 'n')
            for f in range(N):
                a0, a1, b0, b1 = m - w / 2, m + w / 2, y(f) + (.95 if c == 'r' else .55), y(f) + 2.45; la = lamp(B); W.hole(a0, a1, b0, b1, lamp=la); hi = f >= low
                W.reveal(a0, a1, b0, b1, .13, CONC, 'lrt' if hi else 'lrtb'); W.quad(a0, a1, b0, b1, -.13, TFRAME); n = 3 if c == 'r' else 1; x = np.linspace(a0, a1, n + 1)
                for i in range(n):
                    e = b1 - .05
                    if la is None and B.rng.random() < .14: h = e - (b1 - b0) * (.3 + .4 * B.rng.random()); W.pane(x[i] + .04, x[i + 1] - .04, h, e, -.105, (178, 175, 166)); e = h
                    W.pane(x[i] + .04, x[i + 1] - .04, b0 + .05, e, -.105, glass(B), la)
                if not hi and c == 'r': W.block(a0 - .06, a1 + .06, b0 - .08, b0, 0, .06, TSLAB, 'ft')
        elif c == 'e': entrance(W, m, 3.6, but(TSTYLE), level(W, m), Y0)
        elif c == 'l':
            a0, a1 = a + .25, b - .25
            for f in range(N):
                Y = y(f); top = Y + FL - .32; hi = f >= low; d = 1.35; A = W.at; F = lambda q, k, t: B.face(q, k, where='near', tone=t)
                W.hole(a0, a1, Y, top, far=Skin((74, 76, 76), 'plaster'))
                F([A(a0, Y, 0), A(a0, Y, -d), A(a0, top, -d), A(a0, top, 0)], CONC, [.95, .66, .6, .85]); F([A(a1, Y, -d), A(a1, Y, 0), A(a1, top, 0), A(a1, top, -d)], CONC, [.66, .95, .85, .6])
                F([A(a0, top, -d), A(a1, top, -d), A(a1, top, 0), A(a0, top, 0)], TSLAB, [.6, .6, .9, .9]); F([A(a0, Y, 0), A(a1, Y, 0), A(a1, Y, -d), A(a0, Y, -d)], CONCRETE, [.9, .9, .6, .6])
                W.quad(a0, a1, Y, top, -d, DIRTY, [.62, .62, .62, .62]); la = lamp(B); g = a0 + .35
                for x0, x1, z0 in ((g, g + 1.05, .08), (g + 1.1, g + 2.15, .08), (g + 2.35, a1 - .15, .9)):
                    if x1 - x0 < .3: continue
                    W.quad(x0 - .05, x1 + .05, Y + z0, Y + 2.2, -d + .02, TFRAME); W.pane(x0, x1, Y + z0 + .05, Y + 2.15, -d + .045, glass(B), la)
                if f == 0: continue
                W.block(a0 - .1, a1 + .1, Y - .2, Y + .04, 0, .3, TSLAB, 'ftb' if not hi else 'fb')
                r = lambda x, q: tuple(W.p0 + W.t * x + W.n * q); rail(B, [r(a0 - .05, .24), r(a1 + .05, .24)], Y + .04, kind='picket', skin=TRAIL, gap=.17 if not hi else .42, posts=not hi)
                W.quad(a0 - .1, a1 + .1, Y - .22, Y + .05, .3, TSLAB, where='far'); W.quad(a0 - .1, a1 + .1, Y + .05, Y + 1.05, .28, Skin((92, 94, 94), 'plaster'), where='far')
                if B.rng.random() < (.6 if not hi else .16): clutter(W, a0, a1, Y, -.45)


TSTYLE = style(frame=TFRAME, canopy=CONC, slab=TSLAB, steps=CONCRETE, railskin=TRAIL)


def tower(B, poly, specs, boxes, drive):
    top = Y0 + FL * N; roof = top + .15
    for p, q in edges(poly):
        W = Wall(B, p, q, -2., top + .5, CONC); m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        W.paint(0, W.L, top - .12, top + .5, TSLAB); W.paint(0, W.L, -9, Y0 + .12, DIRTY)
        if W.L > 2.5: tower_wall(W, specs(*m, *W.n, W.L))
        # streaks where the water runs down from the roof
        for _ in range(int(W.L / 5)): s = W.L * B.rng.random(); W.paint(s, s + .25 + .5 * B.rng.random(), top - 1.2 - 2.5 * B.rng.random(), top - .12, CONC.tone(.84), tone=(1.17, .98), far=False) if W.items[0] else 0
        W.done()
    flat_roof(B, Polygon(poly), roof - .1, Skin((146, 143, 136), 'roof'), parapet=.42, thick=.25, cope=GALV, mottle=.2)
    for a0, a1, b0, b1, y0, y1 in boxes: plant(B, a0, a1, b0, b1, roof - .1 + y0, y1 - y0, CONC.tone(.96), cap=TSLAB)
    s = [w for w in spread(B, Polygon(poly), 12, 2) if all(not (x[0] - 1 < w[0] < x[1] + 1 and x[2] - 1 < w[1] < x[3] + 1) for x in boxes)]
    for w in s[:2]: unit(B, *w, roof - .1)
    vents(B, s[2:9], roof - .1); a0, a1, b0, b1, y0, y1 = boxes[-1]
    for x, z in ((a0 + .5, b0 + .5), (a1 - .6, b1 - .7)): B.post(x, z, roof + y1, roof + y1 + 3.2, .06, GALV, top=False)
    drive(B); B.solid(ring(Polygon(poly).buffer(.05, join_style=2)))
    return B


def north_tower(make):
    B = make('towerN'); P = [(-9.8, -21.1), (9.8, -21.1), (9.8, 11.1), (12.3, 11.1), (12.3, 17.9), (4.6, 17.9), (4.6, 21.1), (-6., 21.1), (-6., 18.1), (-12.2, 18.1), (-12.2, 11.1), (-9.8, 11.1)]
    def spec(a, b, na, nb, L):
        if L > 25: return 'lr.lnl.rl' if na < 0 else 'lr.lnl.re'
        if nb < -.5: return '.r-n-r.' if L > 12 else '.'
        if nb > .5: return 'r-l' if L > 8 else '-r-' if L > 6 else '-n-'
        return '-r-' if L > 5 else '.'
    def drive(B):
        for b0 in (-15, -4, 6): bushes(B, -12.6, -11.2, b0, b0 + 4.2, float(B.ground(np.array([-12.]), np.array([b0 + 2.]))[0]), .9)
        for b0 in (-16, -8): bushes(B, 11.2, 12.7, b0, b0 + 4.2, float(B.ground(np.array([12.]), np.array([b0 + 2.]))[0]), 1.)
    return tower(B, P, spec, [(-4.2, 5.2, -11.5, 6.5, 0, 2.7), (-3., 4.2, -7.5, 2.8, 2.7, 6.0)], drive)


def south_tower(make):
    B = make('towerS'); P = [(-21.6, -11.5), (19.1, -11.5), (19.1, -5.2), (21.6, -5.2), (21.6, 4.), (18.6, 4.), (18.6, 11.5), (11.1, 11.5), (11.1, 9.2), (-21.6, 9.2)]
    def spec(a, b, na, nb, L):
        if L > 25: return 'lr.lnl.rlnr.l' if nb < 0 else 'lr.lnl.re'
        if na < -.5: return '.r-n-r.' if L > 12 else '.'
        if na > .5: return 'l-r' if L > 8 else '-r-' if L > 6 else '-n-'
        return '-r-' if L > 5 else '.'
    def drive(B):
        for a0 in (-19, -9, 1): bushes(B, a0, a0 + 4.4, 10.4, 11.8, float(B.ground(np.array([a0 + 2.]), np.array([11.]))[0]), .95)
        for a0 in (-18, -6, 7): bushes(B, a0, a0 + 4.4, -14.2, -12.7, float(B.ground(np.array([a0 + 2.]), np.array([-13.4]))[0]), .9)
    return tower(B, P, spec, [(-8.5, 8., -5.8, 5.6, 0, 2.6), (-6., 3.4, -4., 4.2, 2.6, 6.0)], drive)


# ------------------------------------------------------------ the shops
TAN = Skin((216, 204, 178), 'siding', 6); PIER = Skin((210, 197, 170), 'siding', 6); BLUE = Skin((112, 126, 134), 'siding', 6); METAL = Skin((160, 176, 172), 'shake', 3); AWN = Skin((136, 162, 152), 'shake', 3); TEAL = Skin((104, 124, 122), 'metal'); LATT = Skin((104, 126, 126), 'metal'); SFRAME = Skin((198, 200, 194), 'plaster')
NAVY = Skin((56, 66, 82), 'granite', dirt=.7); PANEBAR = Skin((112, 126, 134), 'metal')
CREAMY = Skin((222, 211, 184), 'siding', 6); SOFF = Skin((206, 196, 170), 'plaster'); SIGNS = [('PIZZA', 0), ('NOODLES', 0), ('GROCERY', 1), ('COPIES', 5), ('CURRY', 4), ('BARBER', 2), ('DONAIR', 0), ('FLOWERS', 1), ('TRAVEL', 2), ('SUSHI', 4), ('CAFE', 0), ('BOOKS', 5), ('SALON', 3), ('TEA', 0)]


def lattice(B, p, q, y, h=1.05, step=1.1):
    """A rail of crossed bars in frames."""
    p, q = np.asarray(p, float), np.asarray(q, float); L = float(np.hypot(*(q - p))); t = (q - p) / L; n = max(1, round(L / step)); P = lambda s, v, d=0.: (p[0] + t[0] * s - t[1] * d, y + v, p[1] + t[1] * s + t[0] * d)
    B.beam(P(0, h), P(L, h), .07, .06, LATT, skip='eb'); B.face([P(0, .1), P(L, .1), P(L, .16), P(0, .16)], LATT, where='near'); w = .022
    for i in range(n):
        a, b = L * i / n, L * (i + 1) / n
        for u, v in ((a, b), (b, a)): B.face([P(u - w, .13, .01), P(u + w, .13, .01), P(v + w, h, .01), P(v - w, h, .01)], LATT, where='near')
        B.face([P(a - .03, .0, .015), P(a + .03, .0, .015), P(a + .03, h, .015), P(a - .03, h, .015)], LATT, where='near')
    B.face([P(0, .1), P(L, .1), P(L, h), P(0, h)], LATT.tone(1.1), where='far')


def shopfront(W, pitch=3.05, first=0, canopy=True, skip=(), up=None):
    """Ground floor of the shops: openings of two metres and more in the ochre render, small panes on top, a tiled base, two openings to a shop, its sign over them, the sloping metal canopy."""
    B = W.B; L = W.L; n = max(1, round(L / pitch)); p = L / n; rng = B.rng; w = min(2.4, p - .66)
    W.paint(0, L, -9, .14, NAVY)
    for i in range(0, n, 2):
        k = min(2, n - i); word, sells = next_word(B, SIGNS); lit = rng.random() < .78; room = Room(p * i + .1, p * (i + k) - .1, .06, sells, lit); door = int(rng.integers(0, 2)) if k > 1 else 0
        for j in range(k):
            if i + j in skip: continue
            m = p * (i + j + .5); s, e = m - w / 2, m + w / 2
            if j == door: shop(W, s, e, .06, 2.9, panes=2, frame=PANEBAR, door_at=(0, 1) if w > 1.9 else 0, transom=.62, depth=.2, base=0, under=PIER, room=room, grid=2)
            else: shop(W, s, e, .06, 2.9, panes=2 if w < 2.2 else 3, frame=PANEBAR, transom=.62, depth=.2, base=.46, base_skin=NAVY, under=PIER, room=room, grid=2)
        c = ['white', 'red', 'white', 'yellow', 'blue', 'red'][(i // 2 + first) % 6]; m = p * (i + k / 2); v = (i // 2 + first) % 5; h = .3
        if word_length(word, h) > p * k - .7: h = .22
        if v in (0, 2, 3): sign(W, m, 3.02, word, h, 'letters', c, lit=lit)
        else: sign(W, m, 3.03, word, h, 'box' if v == 1 else 'board', 'white', ['blue', 'red', 'green', 'black'][(i + first) % 4], lit=lit, width=p * k * .72)
        if lit: B.lantern(W.at(m, 2.7, 1.1), .5)
    for i in range(1, n, 2): uplight(W, p * i, 2.25, TEAL)
    if canopy:
        A = W.at; m = max(1, round(L / 3.4)); x = np.linspace(-.3, L + .3, m + 1)
        for i in range(m): B.face([A(x[i], 3.55, 1.75), A(x[i + 1], 3.55, 1.75), A(x[i + 1], 4.35, .02), A(x[i], 4.35, .02)], AWN, where='near', tone=.94 + .1 * B.rng.random(), plain=True)
        B.face([A(-.3, 3.55, 1.75), A(L + .3, 3.55, 1.75), A(L + .3, 4.35, .02), A(-.3, 4.35, .02)], AWN, where='far')
        B.face([A(-.3, 3.38, 1.75), A(L + .3, 3.38, 1.75), A(L + .3, 3.55, 1.75), A(-.3, 3.55, 1.75)], TEAL, where='both'); B.face([A(L + .3, 3.38, 1.73), A(-.3, 3.38, 1.73), A(-.3, 3.5, .05), A(L + .3, 3.5, .05)], SOFF, where='near', tone=.8)
        for q in (-.3, L + .3): f = [A(q, 3.38, 1.75), A(q, 3.55, 1.75), A(q, 4.35, .02), A(q, 3.5, .02)]; B.face(f, TEAL, where='near')


def upper(W, y, h, pitch=4.6, arch=False, lit='office'):
    B = W.B; n = max(1, round(W.L / pitch)); p = W.L / n
    for i in range(n):
        m = p * (i + .5); w = min(2.3, p * .62); window(W, m - w / 2, m + w / 2, y + .75, y + h - .75, cols=4 if w > 1.5 else 2, rows=3, frame=SFRAME, depth=.12, lit=lit, sill=TAN.tone(1.06), bars=.04)
        if arch:                                                                   # a curved brow over the window
            t = np.linspace(math.pi, 0, 6); r = w / 2 + .12; Y = y + h - .75
            for a, b in zip(t[:-1], t[1:]):
                q = lambda v, k: W.at(m + (r + k) * math.cos(v), Y + (.42 + k * .8) * math.sin(v), .06); B.face([q(a, .0), q(b, .0), q(b, .16), q(a, .16)], TAN.tone(1.09), where='near')
        if i % 2 == 0: sconce(W, p * i + .35, y + 1.9, TEAL)


PEN = Skin((142, 148, 150), 'metal')
def lev(B, a, b): return float(B.ground(np.array([a]), np.array([b]))[0])


def shops_end(W, up=False):
    """The east wall of the shops: two wide windows, a blue band with a lit board and gooseneck lamps, a window and the gable over them."""
    B = W.B; L = W.L
    if up:
        W.paint(0, L, 4.36, 4.62, Skin((58, 78, 112), 'plaster'))
        for m in (L * .24, L * .66): window(W, m - .95, m + .95, 5.05, 6.75, cols=3, rows=3, frame=SFRAME, depth=.12, lit='office', sill=CREAMY.tone(1.06), bars=.04)
        for s in np.arange(1.4, L - 1, 2.6): B.beam(W.at(s, 4.78, .03), W.at(s, 4.9, .62), .03, .03, BLACK, skip='e'); W.block(s - .12, s + .12, 4.58, 4.78, .5, .74, BLACK, 'flrt')
        return
    W.paint(0, L, -9, 9, CREAMY); W.paint(0, L, 3.86, 9, Skin((58, 78, 112), 'plaster')); W.paint(0, L, -9, .3, CREAMY.tone(.72)); m = L * .47
    room = Room(m - 3.6, m + 3.6, .06, 4, True)
    for a, b in ((m - 3.3, m - .5), (m + .5, m + 3.3)): shop(W, a, b, .06, 2.75, panes=2, frame=SFRAME, base=.62, base_skin=CREAMY, transom=.5, depth=.18, room=room)
    sign(W, m, 3.12, 'BURGERS', .34, 'board', 'white', 'red', lit=True, width=6.4); B.lantern(W.at(m - 1.9, 2.8, 1.), .45); B.lantern(W.at(m + 1.9, 2.8, 1.), .45); pipe(W, L - .5, -.4, 4.3, CREAMY.tone(.9))


def shops(make):
    B = make('shopsN'); G1, EV = 3.95, 7.2; X, U = 17.4, 13.4        # the east wall; where the galleries end and the upper floor comes forward
    west = [(-30., -10.4), (-8.7, -10.4), (-8.7, -6.4), (9.2, -6.4), (9.2, -3.4), (X, -3.4), (X, 10.3), (-30., 10.3)]
    for p, q in edges(west):
        W = Wall(B, p, q, -1.4, 4.4, TAN); m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        if abs(m[0] - X) < .1: shops_end(W)
        elif W.L > 2.7: shopfront(W, first=int(abs(m[0]) * 1.7) % 9)
        W.done()
    # upper floor: set back behind open galleries on both long sides
    up = [(-30., -10.4), (-8.7, -10.4), (-8.7, -4.3), (9.2, -4.3), (9.2, -1.4), (U, -1.4), (U, -3.4), (X, -3.4), (X, 10.3), (U, 10.3), (U, 8.1), (-30., 8.1)]
    B.sheet(Polygon(west).difference(Polygon(up).buffer(-.05)), G1 + .02, Skin((150, 144, 132), 'masonry'))
    for p, q in edges(up):
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2); W = Wall(B, p, q, 4.4 if Polygon(west).exterior.distance(Point(m)) < .02 else G1 - .1, EV + .1, TAN if m[0] < U else CREAMY)
        if abs(m[0] - X) < .1: shops_end(W, up=True)
        elif W.L > 2.7: upper(W, G1, EV - G1, arch=m[1] < -10)
        W.done()
    for run in ([(-8.7, -6.3), (9.1, -6.3), (9.1, -3.3), (U, -3.3)][::-1], [(-30., 10.2), (U, 10.2)]):
        for p, q in zip(run[:-1], run[1:]):
            L = math.dist(p, q); n = max(1, round(L / 4.6)); t = np.subtract(q, p) / L
            for i in range(n):
                a, b = np.array(p) + t * L * i / n, np.array(p) + t * L * (i + 1) / n; lattice(B, a, b, G1 + .05, step=1.5); B.post(a[0], a[1], G1, EV, .22, PIER, where='near')
                for s in (.16, .84): c = np.array(a) + (b - a) * s; e = a if s < .5 else b; B.beam((e[0], EV - .75, e[1]), (c[0], EV - .05, c[1]), .09, .12, TEAL, skip='e')
            B.post(q[0], q[1], G1, EV, .22, PIER, where='near')
    # roofs: long ones with ribs, gables to the boulevard
    R1 = [(-30.8, -11.2, -8.0, 11., 'hh')]; gab = [(-28.6, -11.7, -22.8, 0, 'gg', .5), (-19.6, -11.7, -13.8, 0, 'gg', .5)]
    pitched(B, R1 + gab, .19, EV, METAL, fascia=TEAL, soffit=SOFF, walls=Polygon([(-30, -10.4), (-8.7, -10.4), (-8.7, 8.1), (-30, 8.1)]), gutter=TEAL, cell=0, old=.09); gable_ends(B, [(*g[:4], 'g ', *g[5:]) for g in gab], .19, EV, TAN, fascia=SFRAME, inset=1.25, side=.5)
    R2 = [(-9., -7.2, 10., 11., 'hh'), (0, -4.2, X + .8, 11.1, 'hg'), (2.2, -7.7, 7.4, 1, 'gg', .5)]
    pitched(B, R2, .21, EV, METAL, fascia=TEAL, soffit=SOFF, walls=Polygon([(-8.7, -4.3), (9.2, -4.3), (9.2, -1.4), (U, -1.4), (U, -3.4), (X, -3.4), (X, 10.3), (U, 10.3), (U, 8.1), (-8.7, 8.1)]), gutter=TEAL, old=.09); gable_ends(B, [(2.2, -7.7, 7.4, 1, 'g ', .5)], .21, EV, TAN, fascia=SFRAME, inset=.8, side=.5)
    gable_ends(B, [(0, -4.2, X + .8, 11.1, ' g')], .21, EV, CREAMY, fascia=TEAL, inset=.8, side=.8)
    # the square tower
    t = sbox(-9.6, -8.6, -4.8, -3.8); h = 8.75
    for p, q in edges(t):
        W = Wall(B, p, q, 4.36, h, TAN); m = W.L / 2; window(W, m - .8, m + .8, 5.3, 7.3, cols=3, rows=3, frame=SFRAME, depth=.16, trim=None, lit=(False, 4))
        k = np.linspace(math.pi, 0, 7); c = lambda v, r: W.at(m + r * math.cos(v), 7.3 + r * math.sin(v), .03)
        B.face([W.at(m, 7.3, .03)][:0] + [c(v, .8) for v in k[::-1]], TFRAME, n=(W.n[0], 0, W.n[1]), where='near')
        for a, b in zip(k[:-1], k[1:]): B.face([c(a, .82), c(b, .82), c(b, 1.02), c(a, 1.02)], SFRAME, where='near')
        W.quad(0, W.L, h - .35, h - .1, .04, SFRAME); W.done()
    pitched(B, [(-10.3, -9.3, -4.1, -3.1)], .52, h, METAL, fascia=TEAL, soffit=SOFF, walls=t, gutter=TEAL, old=.08); B.post(-7.2, -6.2, h + 1.5, h + 2.6, .07, TEAL, top=True)
    # eight-sided glass pavilion at the west end
    r = 4.5; k = np.arange(8) * math.pi / 4 + math.pi / 8; o = [(-25.4 + r * math.cos(v), -9.6 + r * math.sin(v)) for v in k]
    for p, q in edges(o):
        if (p[1] + q[1]) / 2 > -10.4 and (p[0] + q[0]) / 2 > -29.6: continue
        W = Wall(B, p, q, -1.2, 3.6, PIER); shop(W, .3, W.L - .3, .1, 3.0, panes=2, frame=PANEBAR, base=.5, base_skin=NAVY, transom=.8, depth=.12, grid=2, sells=0); W.done()
    c = (-25.4, 5.0, -9.6); R = r + .7; o2 = ring([(-25.4 + R * math.cos(v), -9.6 + R * math.sin(v)) for v in k])
    for i in range(8):
        p, q = o2[i], o2[(i + 1) % 8]
        if (p[1] + q[1]) / 2 > -9.7: continue
        B.face([(p[0], 3.55, p[1]), (q[0], 3.55, q[1]), c], METAL, where='both', plain=True); B.face([(p[0], 3.35, p[1]), (q[0], 3.35, q[1]), (q[0], 3.55, q[1]), (p[0], 3.55, p[1])], TEAL, where='both'); B.face([(q[0], 3.36, q[1]), (p[0], 3.36, p[1]), (-25.4, 3.36, -9.6)], SOFF, where='near', tone=.8)
    # beside the east wall: a narrow cage of sheet metal for the meters (a walk passes it), a timber box for litter in the corner of the square
    pen = [(X + .05, 7.0), (X + .7, 7.0), (X + .7, 10.2), (X + .05, 10.2)]
    for p, q in zip(pen[:-1], pen[1:]):
        L = math.dist(p, q); n = round(L / 1.1); g = lev(B, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        for i in range(n):
            a, b = [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in (i, i + 1)]; B.beam((a[0], g + 1.0, a[1]), (b[0], g + 1.0, b[1]), .05, 1.8, PEN.tone(.93 + .14 * B.rng.random()), skip=''); B.post(b[0], b[1], g - .3, g + 1.98, .07, PEN.tone(.7), where='near')
    B.solid([(X, 7.), (X + .74, 7.), (X + .74, 10.25), (X, 10.25)])
    a, b = X + 3.6, -.9; g = lev(B, a, b); slat = Skin((150, 104, 66), 'timber')
    B.box(a - .42, a + .42, g - .1, g + 1.12, b - .85, b + .85, slat.tone(.5), skip='b', where='near'); B.box(a - .5, a + .5, g + 1.14, g + 1.26, b - .93, b + .93, Skin((96, 100, 102), 'metal'), where='near')
    for i in range(9): c = b - .8 + .2 * i; [B.box(a + k * .42 - (.03 if k < 0 else 0), a + k * .42 + (.03 if k > 0 else 0), g + .06, g + 1.1, c - .08, c + .08, slat.tone(.9 + .2 * B.rng.random()), skip='b', where='near') for k in (-1, 1)]
    for i in range(4): c = a - .32 + .21 * i; [B.box(c - .08, c + .08, g + .06, g + 1.1, b + k * .85 - (.03 if k < 0 else 0), b + k * .85 + (.03 if k > 0 else 0), slat.tone(.9 + .2 * B.rng.random()), skip='b', where='near') for k in (-1, 1)]
    B.solid(ring([(a - .5, b - .93), (a + .5, b - .93), (a + .5, b + .93), (a - .5, b + .93)]))
    for a, b in ((-24, 3), (-15, 4.5), (-2, 4), (7, 5), (13, 3)): y = EV + .19 * (min(a + 30.8, -8 - a) if a < -9 else 5); B.box(a - .5, a + .5, y - .6, y + .75, b - .4, b + .4, GALV, skip='b', where='near')
    B.solid([(-30., -10.4), (-29.6, -11.5), (-27.4, -14.), (-23.6, -14.), (-21., -11.5), (-20.8, -10.4), (-8.7, -10.4), (-8.7, -6.4), (9.2, -6.4), (9.2, -3.4), (X, -3.4), (X, 10.3), (-30., 10.3)])
    return B


# ------------------------------------------------------------ the college with the copper ridge
BLOCK = Skin((158, 155, 150), 'shingle', 6); PALEB = Skin((178, 112, 74), 'brick'); LGF = Skin((206, 208, 205), 'metal'); COPE = Skin((224, 224, 218), 'metal'); RF = Skin((52, 58, 60), 'metal'); COPPER = Skin((116, 156, 144), 'shake', 3); CDARK = Skin((84, 116, 108), 'metal'); MINT = Skin((166, 196, 182), 'metal')


def squares(W, a, b, y0, y1, n, m, lit='office'):
    """A group of small square panes in deep dark bars."""
    B = W.B; la = lamp(B, .1, .2); base = np.array(glass(B)) * .85; W.hole(a, b, y0, y1, lamp=la); W.reveal(a, b, y0, y1, .28, BLOCK, 'lrtb'); W.quad(a, b, y0, y1, -.28, RF); x, y = np.linspace(a, b, n + 1), np.linspace(y0, y1, m + 1); g = .06
    for j in range(m):
        i = 0
        while i < n: k = 1; W.pane(x[i] + g, x[i + k] - g, y[j] + g, y[j + 1] - g, -.25, base * (.85 + .3 * B.rng.random()), la); i += k


def college(make):
    B = make('regent'); P = [(-22.8, -23.3), (21.1, -23.3), (21.1, 13.2), (22.8, 13.2), (22.8, 23.2), (15.1, 23.2), (15.1, 20.6), (-5.1, 20.6), (-5.1, 18.4), (-22.8, 18.4)]; H = 7.95
    for p, q in edges(P):
        W = Wall(B, p, q, -1.9, H, BLOCK); L = W.L; m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        for y in (3.62, 7.3): W.paint(0, L, y, y + .21, PALEB)
        if L > 6:
            # the ridge ends in a glazed gable over the doors
            mid = None
            if abs(W.n[1]) > .5 and min(p[0], q[0]) < -3 and max(p[0], q[0]) > 1: mid = abs(p[0] + 1.)
            n = max(1, round(L / 5.6)); k = L / n
            for i in range(n):
                c = k * (i + .5)
                if mid is not None and abs(c - mid) < 4.6: continue
                for x in (c - k * .24, c + k * .24):
                    window(W, x - k * .195, x + k * .195, 4.75, 6.05, cols=3 if i % 2 else 2, frame=LGF, depth=.14, lit='office', sill=COPE, stain='auto' if B.rng.random() < .4 else None)
                    if not (i % 3 == 1 and W.n[0] < -.5): window(W, x - k * .195, x + k * .195, 1.15, 2.45, cols=2 if i % 2 else 3, frame=LGF, depth=.14, lit='office', sill=COPE, stain='auto' if B.rng.random() < .4 else None)
                if i % 3 == 1 and W.n[0] < -.5: door_bay(W, c)
            for i in range(0, n, 2): pipe(W, k * i + .3, -.4, H - .2, Skin((96, 108, 102), 'metal')) if i else None
            if mid is not None:
                shop(W, mid - 3.4, mid + 3.4, .15, 3.4, panes=6, frame=CDARK, base=0, door_at=2, transom=.7, depth=.6, sells=6, sheets=False); shop(W, mid - 3.4, mid + 3.4, 3.95, 7.2, panes=6, frame=CDARK, base=.6, transom=1.4, depth=.35, lit=(False, 2)); canopy(W, mid - 3.8, mid + 3.8, 3.45, 1.9, CDARK, rods=False)
        W.done()
    flat_roof(B, Polygon(P), H - .45, Skin((160, 158, 150), 'roof'), parapet=.45, cope=COPE, mottle=.17)
    # the ridge: a glass lantern roof with green metal ribs, the whole length
    a0, a1, b0, b1, yb, yt = -5.4, 3.2, -23.9, 20.9, H - .1, 11.75; m = (a0 + a1) / 2; n = 15; z = np.linspace(b0, b1, n + 1)
    for s, a in ((1, a1), (-1, a0)):
        W = [(a, yb, b1), (a, yb, b0), (a, yb + .9, b0), (a, yb + .9, b1)]; B.face(W if s > 0 else W[::-1], CDARK, where='both')
        for i in range(n):
            q0, q1 = z[i], z[i + 1]; u = lambda t, d, zz: (a + (m - a) * t + s * d * .6, yb + .9 + (yt - yb - .9) * t + d * .8, zz)
            f = [u(0, 0, q1), u(0, 0, q0), u(1, 0, q0), u(1, 0, q1)]; B.face(f if s > 0 else f[::-1], MINT, where='near', plain=True, tone=.92 + .16 * B.rng.random())
            if i % 5 != 0: g = [u(.12, .03, q1 - .35), u(.12, .03, q0 + .35), u(.62, .03, q0 + .35), u(.62, .03, q1 - .35)]; g = g if s > 0 else g[::-1]; B.pane(*g, rgb=(128, 160, 148), lamp=(False, 5) if i % 3 else None, where='near'); B.pane(*[(x, y + .12, w) for x, y, w in g], rgb=(128, 160, 148), lamp=(False, 5) if i % 3 else None, where='far') if i % 2 else None
            for zz in ((q0,) if i else ()): B.beam(u(0, .03, zz), u(1, .03, zz), .07, .08, CDARK, skip='eb')
        f = [u(0, 0, b1), u(0, 0, b0), u(1, 0, b0), u(1, 0, b1)]; B.face(f if s > 0 else f[::-1], MINT, where='far')
        for e in ((0, 1) if s > 0 else (0,)): B.beam(u(e, .04, b0), u(e, .04, b1), .16, .12, CDARK, skip='e')
    for zz, k in ((b0, -1), (b1, 1)):
        f = [(a0, yb, zz), (a1, yb, zz), (a1, yb + .9, zz), (m, yt, zz), (a0, yb + .9, zz)]; B.face(f if k > 0 else f[::-1], CDARK, where='both')
        for x0, x1, h0, h1 in ((a0 + .5, m - .1, yb + 1.0, yt - .7), (m + .1, a1 - .5, yt - .7, yb + 1.0)):
            y0 = yb + .2; g = [(x0, y0, zz + k * .03), (x1, y0, zz + k * .03), (x1, h1 - .1, zz + k * .03), (x0, h0 - .1, zz + k * .03)]; B.face(g if k > 0 else g[::-1], Skin((112, 140, 132), 'glass'), where='near')
    for q in ((-17, -4, 6.5, 10.5, 1.3), (12.5, 16, -15, -11.5, 1.6)): a, b, c, d, h = q[0] if q[0] < 0 else q[0], q[0] + 4, q[2], q[3], q[4]; plant(B, a, b, c, d, H - .45, h, Skin((158, 156, 148), 'metal'))
    s = [w for w in spread(B, Polygon(P), 16, 2) if not a0 - 1.5 < w[0] < a1 + 1.5]
    for w in s[:4]: unit(B, *w, H - .45)
    vents(B, s[4:], H - .45)
    # terrace with steps on the parkway side
    lowwall(B, [(-26.2, 17.), (-26.2, -23)], .8, BLOCK, CONCRETE, gates=[(9, 3), (24, 3)]); [planter(B, -25.6, -23.4, b, b + 5.5, .5, .8) for b in (-20, -8, 7)]
    # the glass tower over the library under the lawn, turned like the house, at its place on the lawn
    c = np.array([681. - B.x, 82. - B.z]); q = (c[0] * B.c + c[1] * B.s, -c[0] * B.s + c[1] * B.c); glass_tower(B, *q)
    B.solid(P); return B


def door_bay(W, c):
    shop(W, c - 1.4, c + 1.4, .1, 2.9, panes=3, frame=RF, base=0, door_at=1, transom=.55, depth=.45, sells=6, sheets=False); g = level(W, c)
    if g < -.05: steps(W, c - 1.7, c + 1.7, g, .1, skin=CONCRETE, landing=1.5, rail_skin=RF)


def glass_tower(B, a, b):
    """Blue-grey steel frame, clear below, louvres above, a slanting metal roof."""
    F = Skin((84, 102, 114), 'metal'); g = float(B.ground(np.array([a]), np.array([b]))[0]); w, d = 2.1, 3.; P = sbox(a - w, b - d, a + w, b + d)
    for p, q in edges(P):
        W = Wall(B, p, q, g - .4, g + 9.2, F); L = W.L; n = 3 if L > 5 else 2
        for i in range(n):
            s, e = .14 + (L - .28) * i / n, .14 + (L - .28) * (i + 1) / n
            for j in range(4): W.pane(s + .06, e - .06, g + .35 + 1.75 * j + .06, g + .35 + 1.75 * (j + 1) - .06, .03, (62, 76, 82), (False, 4))
            W.lay(s, e, g + .4, g + 7.3, Skin((62, 76, 82), 'glass'), (False, 4)); louvre(W, s + .05, e - .05, g + 7.5, g + 9.05, F.tone(1.1), n=6)
        W.done()
    y0, y1 = g + 9.2, g + 11.2; Q = [(a - w - .3, b - d - .3), (a + w + .3, b - d - .3), (a + w + .3, b + d + .3), (a - w - .3, b + d + .3)]; h = lambda q: y0 + (y1 - y0) * (q[1] - (b - d - .3)) / (2 * d + .6)
    B.face([(*[Q[i][0], h(Q[i]), Q[i][1]],) for i in (3, 2, 1, 0)], COPPER.tone(.95), where='both'); B.face([(Q[i][0], h(Q[i]) - .02, Q[i][1]) for i in (0, 1, 2, 3)], F, where='near', tone=.6)
    for x, k in ((a - w, -1), (a + w, 1)): f = [(x, y0, b + d), (x, y0, b - d), (x, h((x, b - d)), b - d), (x, h((x, b + d)), b + d)]; B.face(f if k > 0 else f[::-1], F)
    B.face([(a - w, y0, b + d), (a + w, y0, b + d), (a + w, h((a, b + d)), b + d), (a - w, h((a, b + d)), b + d)], F)
    B.solid([(a - w, b - d), (a + w, b - d), (a + w, b + d), (a - w, b + d)])
