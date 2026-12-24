"""The two mixed blocks: shops and offices on the street, four floors of flats set back above them, a passage between."""
from parts import *

PANEL = Skin((216, 212, 202), 'siding', 6); BRICK = Skin((162, 104, 84), 'brick'); BEIGE = Skin((190, 176, 156), 'brick'); BAND = Skin((214, 209, 198), 'plaster')
BASE = Skin((178, 174, 164), 'plaster'); GREEN = Skin((70, 96, 84), 'metal'); RAIL = Skin((58, 66, 70), 'metal'); PALE = Skin((206, 208, 206), 'metal')
AQUA = Skin((172, 184, 186), 'glass'); STUCCO = Skin((222, 219, 210), 'siding', 6); FRAME = Skin((44, 47, 50), 'metal'); EAVE = Skin((203, 200, 192), 'plaster'); SOFFIT = Skin((206, 203, 196), 'plaster')
SLATS = Skin((160, 163, 162), 'siding', 0); RED = Skin((146, 32, 36), 'plaster'); TEAL = Skin((42, 92, 76), 'plaster')
DECK, FH, TOP = 9.1, 2.86, 10.15
SIGNS = [('BAKERY', 0), ('CLINIC', 2), ('MARKET', 1), ('RAMEN', 4), ('PRINTING', 5), ('OPTICAL', 3), ('BUBBLE TEA', 0), ('HAIR', 3), ('PHARMACY', 1), ('BURGERS', 4), ('BIKES', 5), ('DENTIST', 2), ('GIFTS', 5), ('JUICE', 0)]


def podium(W, seq, pitch=5.6, signs=(), back=False, top=TOP):
    """Street wall of the two lower floors. seq: one letter per bay, repeated: g glazed shop with a big window over it,
    b a brick bay with three tall windows, d an entrance between, s service (louvres, steel doors), w panels with a small window."""
    B = W.B; L = W.L; n = max(1, round(L / pitch)); p = L / n; k = 0; rng_ = np.random.default_rng(int(L * 100))
    W.paint(0, L, 4.45, 4.95, BAND); W.paint(0, L, 8.85, 9.15, BAND)
    for i in range(n):
        s, e = p * i, p * (i + 1); c = seq[i % len(seq)]
        if c in 'gb':
            for x in (s, e):                                       # brick piers on a stone foot
                a, b = max(0, x - .5), min(L, x + .5)
                if c == 'g': W.paint(a, b, -9, 4.45, BRICK)
                W.block(a, b, g0(W, x) - .4, g0(W, x) + 1., 0, .07, BASE, 'flrt')
        if c == 'g':
            word, sells = next_word(B, SIGNS); lit = B.rng.random() < .75; room = Room(s + .3, e - .3, .06, sells, lit)
            shop(W, s + .62, e - .62, .06, 4.0, panes=4 if p > 5.2 else 3, frame=[FRAME, Skin((112, 34, 34), 'metal'), GREEN][(i // 3) % 3], door_at=(1 if i % 3 == 0 else None), transom=.85, room=room)
            v = B.rng.random()
            if v < .42: awning(W, s + .55, e - .55, 4.55, drop=.7, out=1.15, skin=[RED, TEAL, Skin((58, 60, 66), 'plaster')][(i // 2 + k) % 3])
            elif v < .72: canopy(W, s + .5, e - .5, 3.95, out=1.25)
            else:
                sign(W, (s + e) / 2, 4.06, word, .32, ['letters', 'box', 'board'][k % 3], ['black', 'white', 'white'][k % 3], ['black', 'red', 'green', 'blue'][k % 4], lit=lit, width=min(3.4, e - s - 1.6))
            k += 1
            if lit: B.lantern(W.at((s + e) / 2, 2.8, 1.1), .45)
            window(W, s + .85, e - .85, 5.55, 8.4, cols=[1, 1.5, 1], rows=3, frame=FRAME, depth=.2, lit='office', sill=BAND, bars=.07)
            sconce(W, s + .0 if 0 < s else .5, 3.3)
        elif c == 'b':
            W.paint(s, e, 0 - 9, top, BRICK); W.paint(s, e, 9.5, top, BAND)
            shop(W, s + .75, e - .75, .06, 3.7, panes=4, frame=FRAME, door_at=2, transom=.8, outside=.45)
            if i in (0, n - 1) or rng_.random() < .3: awning(W, s + .7, e - .7, 4.5, drop=.85, out=1.3, skin=TEAL)          # green sheets at the corners of the passage
            else: canopy(W, s + .9, e - .9, 3.8, out=1.0, rods=False)
            m = (e - s - 1.5) / 3
            for j in range(3): a = s + .75 + m * j + .18; window(W, a, a + m - .36, 5.35, 8.35, cols=2, rows=2, frame=FRAME, depth=.18, lit='office', sill=BAND); W.block(a - .12, a + m - .24, 8.35, 8.75, 0, .04, BAND, 'flrb')
            sconce(W, s + .4, 5.0)
        elif c == 'd':
            W.paint(s, e, 0 - 9, top, FRAME.tone(1.25)); shop(W, s + .3, e - .3, .06, 3.3, panes=5, frame=FRAME, base=0, door_at=2, transom=.6); shop(W, s + .3, e - .3, 4.95, 8.7, panes=5, frame=FRAME, base=.5, transom=.9, lit='office')
            canopy(W, s + .2, e - .2, 3.45, out=1.6)
        elif c == 's':
            W.paint(s, e, 0 - 9, 4.45, BASE.tone(1.06))
            g = g0(W, (s + e) / 2)
            if i % 2:
                door(W, s + .8, s + 1.8, .05, 2.2, Skin((120, 124, 124), 'metal'), frame=STEEL, light=False, style='flat'); louvre(W, s + 2.4, e - .6, 2.4, 3.5); duct(W, e - .32, 2.9, top + .9); sconce(W, s + 1.3, 2.75)
                bins(W, s + 2.3, 1 if e - s < 5.4 else 2, g)
            else:
                a, b = s + .9, e - .9; W.hole(a, b, .05, 3.3, far=GALV); W.reveal(a, b, .05, 3.3, .25, BASE, 'lrt')
                for lo, hi, t in ((.05, .5, .86), (.5, 3.3, 1.)): W.quad(a, b, lo, hi, -.24, SLATS, tone=t)      # a curtain of narrow slats, dirty at the foot
                W.block(a, b, .05, .13, -.24, -.19, GALV, 'ft')
                shelter(W, a - .25, b + .25, 3.62)
            window(W, s + 1.1, e - 1.1, 5.9, 8.0, cols=3, rows=2, frame=FRAME, depth=.15, lit='office', stain=PANEL)
            pipe(W, s + .25, 0, top - .2)
        else: window(W, s + 1.2, e - 1.2, 5.6, 8.3, cols=3, rows=2, frame=FRAME, depth=.15, lit='office', sill=BAND)


def g0(W, s): q = W.p0 + W.t * s; return float(W.B.ground(np.array([q[0]]), np.array([q[1]]))[0])


def flats(W, y0, nf, spec, pitch=3.6, first=0):
    """Flats: window pairs, stacked balconies where spec has a B, a wider light where it has W, a blank field for '.'"""
    B = W.B; L = W.L; n = max(1, round((L - .9) / pitch)); p = (L - .9) / n
    for f in range(nf): W.quad(0, L, y0 + FH * f - .2, y0 + FH * f + .12, .07, BAND, where='both')
    W.paint(0, L, y0 + FH * nf - .5, y0 + FH * nf, BAND)
    for i in range(n):
        c = spec[(i + first) % len(spec)]; m = .45 + p * (i + .5)
        near = any(np.hypot(*(W.at(m, 0, 0)[::2] - np.array(k))) < 3.2 + 1.7 for k in getattr(B, 'turned', ()))   # the balconies round the corner stand there
        if c == 'B': W.paint(m - 1.7, m + 1.7, y0, y0 + FH * nf - .5, PANEL)
        for f in range(nf):
            y = y0 + FH * f; last = f == nf - 1
            if c == 'B':
                window(W, m - 1.25, m + 1.25, y + .05, y + 2.36, cols=3, frame=PALE, flat=True, depth=.12, rows=1)
                if (f or y0 > 12) and not near: balcony(W, m - 1.65, m + 1.65, y, 1.55, slab=EAVE, skin=RAIL, kind='clear', things=f < 3)
            elif c == 'W': window(W, m - 1.4, m + 1.4, y + (.45 if last else .75), y + 2.36, cols=[1, 1.6, 1], rows=2, frame=PALE, flat=True, depth=.1, split=.27, sill=BAND)
            elif c == 'w':
                for d in ((-.78, .78),) if f % 2 == 0 or last else ((-.95, -.1), (.1, .95)): window(W, m + d[0], m + d[1], y + .75, y + 2.36, cols=2 if d[1] - d[0] > 1.2 else 1, rows=1, frame=PALE, flat=True, depth=.1, sill=BAND)


def corner(B, a, b, da, db, y0, nf, out=1.75, w=3.6, first=1):
    """Balconies that turn round a corner of the slab (a, b); da, db = +-1 towards the outside."""
    for f in range(first, nf):
        y = y0 + FH * f; A = [a + da * out, a - da * w], [b + db * out, b - db * w]
        poly = Polygon([(a + da * out, b + db * out), (a - da * w, b + db * out), (a - da * w, b), (a, b), (a, b - db * w), (a + da * out, b - db * w)])
        B.sheet(poly, y, EAVE, where='near'); B.sheet(poly, y - .2, EAVE, up=False, where='near')
        for p, q in edges(poly):
            if min(abs(p[0] - a) + abs(q[0] - a), abs(p[1] - b) + abs(q[1] - b)) < .01: continue
            B.face([(p[0], y - .2, p[1]), (q[0], y - .2, q[1]), (q[0], y, q[1]), (p[0], y, p[1])], EAVE)
        i = out - .07; path = [(a - da * w, b + db * .0), (a - da * w, b + db * i), (a + da * i, b + db * i), (a + da * i, b - db * w), (a, b - db * w)]
        if da * db < 0: path = path[::-1]
        rail(B, path, y, kind='clear', skin=RAIL)


def slab(B, poly, specs, plain=lambda a, b: False, y0=DECK, nf=4, over=1.35, roof=Skin((158, 154, 146), 'roof')):
    """The block of flats above the podium. specs: list of patterns, one per wall, in the order of edges(poly)."""
    top = y0 + nf * FH
    for i, (p, q) in enumerate(edges(poly)):
        W = Wall(B, p, q, y0 - .3, top, BEIGE, plain=plain((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
        if W.L > 2.6: flats(W, y0, nf, specs[i % len(specs)])
        else:
            for f in range(nf): W.quad(0, W.L, y0 + FH * f - .2, y0 + FH * f + .12, .07, BAND, where='both')
        W.done()
    eave(B, poly, top, out=over, thick=.26, skin=EAVE, soffit=SOFFIT, top=roof, cell=6.5, mottle=.16)
    return top + .26


def passage_side(W, top):
    n = max(1, round(W.L / 4.6)); podium(W, 'gwg', pitch=4.6, top=top)


def trellis(B, a0, a1, b0, b1, y=4.3, step=4.2):
    """Green steel frame over the walk by the lane."""
    n = max(2, round((a1 - a0) / step)); s = np.linspace(a0, a1, n + 1); g = B.ground(s, np.full(n + 1, b1))
    for x, h in zip(s, g):
        B.post(x, b1, h - .1, y, .16, GREEN); B.beam((x, y, b0), (x, y + .12, b1 + np.sign(b1 - b0) * .5), .1, .16, GREEN)
        B.beam((x, y - .75, b1), (x, y - .05, b1 + (b0 - b1) * .3), .07, .07, GREEN, skip='e')
    for t in np.linspace(0, 1, 5): B.beam((a0 - .4, y + .2, b0 + (b1 - b0) * t), (a1 + .4, y + .2, b0 + (b1 - b0) * t), .07, .1, GREEN)
    for x in np.arange(a0, a1, 1.2): B.beam((x, y + .3, b0), (x, y + .3, b1 + np.sign(b1 - b0) * .4), .05, .07, GREEN, skip='eb')


def planter(B, a0, a1, b0, b1, h=.75, bush=.8, y=None):
    g = float(np.min(B.ground(np.array([a0, a1, a0, a1]), np.array([b0, b0, b1, b1])))) if y is None else y; e = .12
    B.box(a0, a1, g - .2, g + h, b0, b1, CONCRETE, skip='bt', where='near'); B.sheet(sbox(a0, b0, a1, b1).difference(sbox(a0 + e, b0 + e, a1 - e, b1 - e)), g + h, CONCRETE, where='near')
    B.sheet(sbox(a0 + e, b0 + e, a1 - e, b1 - e), g + h - .06, Skin((62, 50, 40), 'plaster'), where='near')
    if bush: bushes(B, a0 + e, a1 - e, b0 + e, b1 - e, g + h - .06, bush)


def bushes(B, a0, a1, b0, b1, y, h):
    """Clipped round shrubs: balls of ten sides near the walk, of six on the decks."""
    la, lb = a1 - a0, b1 - b0; n = max(1, round(max(la, lb) / 1.6))
    for i in range(n):
        t = (i + .5) / n; a = a0 + la * (t if la >= lb else .5); b = b0 + lb * (.5 if la >= lb else t); k = h * (.7 + .5 * B.rng.random()); r = min(min(la, lb) / 2 * 1.05, .75)
        c = Skin((58 + 24 * B.rng.random(), 78 + 26 * B.rng.random(), 42 + 12 * B.rng.random()), 'leaf'); ph = B.rng.random() * 6; m, R = (10, [(.80, 0.), (1.04, .30), (.96, .62), (.60, .88)]) if y < 5 and r > .63 else (7 if y < 5 else 6, [(.80, 0.), (1.05, .45), (.72, .85)])
        old = B.rng.random((3, 2, 6 if y < 5 else 5)); rng = np.random.default_rng(int(old[0, 0, 0] * 1e9)); P = []            # as many numbers as before, or the windows behind change too
        lean = 1 + .10 * (rng.random(m) - .5)                                                                       # a lump here and there, the same from foot to top
        for q, f in R:
            j = lean * (1 + .05 * (rng.random(m) - .5)); u = ph + np.arange(m) * 2 * math.pi / m; P.append(np.stack([a + r * q * j * np.cos(u), np.full(m, y + k * f) + .05 * (rng.random(m) - .5) * (f > 0), b + r * q * j * np.sin(u)], 1))
        tip = np.array([a, y + k, b]); mid = np.array([a, y + k * .4, b]); N = lambda x: (x - mid) * (1 / r, .55 / k, 1 / r) / np.linalg.norm((x - mid) * (1 / r, .55 / k, 1 / r)); T = lambda f: .55 + .5 * f
        for u in range(m):
            v = (u + 1) % m
            for l in range(len(R) - 1):
                q = [P[l][v], P[l][u], P[l + 1][u], P[l + 1][v]]; B.face(q, c, n=np.array([N(x) for x in q]), where='near', tone=[T(R[l][1])] * 2 + [T(R[l + 1][1])] * 2, plain=True)
            q = [P[-1][v], P[-1][u], tip]; B.face(q, c, n=np.array([N(x) for x in q]), where='near', tone=[1, 1, 1.08], plain=True)


def roofscape(B, poly, y, boxes, n=8):
    for a0, a1, b0, b1, h in boxes: plant(B, a0, a1, b0, b1, y, h, Skin((186, 184, 178), 'metal'))
    spots = [q for q in spread(B, poly, n + 4, 2.) if all(not (a0 - 1.3 < q[0] < a1 + 1.3 and b0 - 1.3 < q[1] < b1 + 1.3) for a0, a1, b0, b1, _ in boxes)]
    for q in spots[:4]: unit(B, *q, y)
    vents(B, spots[4:], y)


def tower(B, a0, a1, b0, b1, h):
    """White stair tower with an open pergola on top."""
    for p, q in edges(sbox(a0, b0, a1, b1)):
        W = Wall(B, p, q, -.6, h, STUCCO); L = W.L
        for f in range(1, 7): window(W, L / 2 - .5, L / 2 + .5, 1.2 + 3.1 * f, 2.6 + 3.1 * f, cols=1, frame=PALE, depth=.14, lit=(True, 2) if f % 2 else (False, 2))
        W.done()
    B.sheet(sbox(a0, b0, a1, b1), h, EAVE)
    for t in np.linspace(a0 + .2, a1 - .2, 5): B.beam((t, h + 1.5, b0 - .9), (t, h + 1.5, b1 + .9), .07, .14, RAIL)
    for b in (b0 + .3, b1 - .3): B.beam((a0 - .3, h + 1.4, b), (a1 + .3, h + 1.4, b), .1, .12, RAIL); [B.post(a, b, h, h + 1.4, .1, RAIL, top=False) for a in (a0 + .3, a1 - .3)]


def deck_edge(B, pts):
    """Glass rail on the podium, a little behind its edge, and planters."""
    rail(B, pts, TOP + .06, h=.75, kind='clear', skin=RAIL)


def base_walls(B, poly, seqs, top=TOP, tops=None, inside=None):
    for i, (p, q) in enumerate(edges(poly)):
        if inside and inside((p[0] + q[0]) / 2, (p[1] + q[1]) / 2): continue           # shared with the brick corner: nobody sees it
        t = top if tops is None else tops[i]; W = Wall(B, p, q, -1.6, t, PANEL)
        if W.L > 2.8: podium(W, seqs[i % len(seqs)], top=t)
        W.done()


def east(make):
    B = make('mixedE')
    pod = [(-20.8, -23.4), (23.0, -23.4), (23.0, 24.2), (-9.2, 24.2), (-9.2, 13.4), (-20.8, 13.4)]
    r = ring(pod); E = edges(pod)
    # which wall is which: by its middle
    def seq(p, q):
        a, b = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        return 'swsws' if b < -23 else 'gbgdgbg' if a > 22 else 'gdgbg' if b > 24 else 'gwg'
    base_walls(B, pod, [seq(p, q) for p, q in E], inside=lambda a, b: a < -9 and 13.3 < b < 24.1)
    # brick corner at the passage and the street
    cor = sbox(-20.8, 13.4, -9.2, 24.2); h = 10.75
    for p, q in edges(cor):
        m = (p[0] + q[0]) / 2; W = Wall(B, p, q, -1.6 if m < -20 or (p[1] + q[1]) / 2 > 24 else TOP - 1., h, BRICK)
        if m < -20 or (p[1] + q[1]) / 2 > 24 : podium(W, 'b', pitch=5.4, top=h)
        W.done()
    flat_roof(B, cor, h - .35, Skin((150, 146, 138), 'roof'), parapet=.3, cope=BAND)
    flats_poly = Polygon([(-19.4, -21.6), (21.1, -21.6), (21.1, -6.4), (12.5, -6.4), (12.5, 2.5), (21.1, 2.5), (21.1, 21.6), (-10.4, 21.6), (-10.4, 9.8), (-2.6, 9.8), (-2.6, -11.0), (-19.4, -11.0)])
    flat_roof(B, Polygon(pod).difference(flats_poly.buffer(-.1)), DECK + .02, Skin((166, 160, 150), 'masonry'), parapet=TOP - DECK - .1, cope=BAND, cell=0, mottle=0)
    B.turned = [(21.1, -21.6), (21.1, 21.6)]; top = slab(B, flats_poly, ['wWwBw', 'WBw', 'wBwW'], plain=lambda a, b: a < -2 and -11.1 < b < 10)
    corner(B, 21.1, -21.6, 1, -1, DECK, 4, w=3.2); corner(B, 21.1, 21.6, 1, 1, DECK, 4, w=3.2)
    deck_edge(B, [(-20.4, -22.9), (22.6, -22.9)]); deck_edge(B, [(22.6, 23.8), (-8.8, 23.8)]); deck_edge(B, [(22.6, -18.4), (22.6, 18.4)])
    roofscape(B, flats_poly, top, [(-6, 1.5, -19, -13.5, 2.6), (3, 8.5, 6, 13, 2.8)], 9)
    tower(B, -16.2, -11.6, 7.6, 12.2, 23.4)
    trellis(B, -17, 21, -23.6, -26.1)
    # the open galleries across the passage
    for f in range(4):
        y = DECK + FH * f; B.box(-27.2, -19.4, y - .22, y, -15.0, -12.8, EAVE, skip='')
        for b, k in ((-15.0, 1), (-12.8, -1)): rail(B, [(-27.2, b), (-19.4, b)][::k], y, kind='clear', skin=RAIL)
    for a, b in ((-19.6, -5.5), (-19.6, 4.5)): planter(B, a - .1, a + .9 - .2, b, b + 3.4) if False else None
    for b0 in (-8.0, 3.2): bushes(B, -18.5, -4.5, b0, b0 + 1.6, DECK + .05, .9)
    planter(B, 23.35, 24.15, -9.5, -5.9); planter(B, 23.35, 24.15, 4.5, 8.4)
    B.solid(pod[:3] + [(-20.8, 24.2)])
    return B


def west(make):
    B = make('mixedW')
    pod = [(-22.4, -26.0), (7.0, -26.0), (7.0, -22.6), (20.4, -22.6), (20.4, 16.4), (7.6, 16.4), (7.6, 26.0), (-22.0, 26.0), (-22.0, 9.4), (-12.2, 9.4), (-12.2, -8.2), (-22.4, -8.2)]
    def seq(p, q):
        a, b = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        return 'swssw' if b < -22 else 'gwgbg' if a > 20 else 'gbgdg' if b > 25 else 'dg' if a > -13 and a < -12 else 'gbg' if a < -21 else 'g'
    base_walls(B, pod, [seq(p, q) for p, q in edges(pod)], inside=lambda a, b: 7.5 < a < 20.3 and 16.3 < b < 25.9)
    cor = sbox(7.6, 16.4, 20.4, 26.0); h = 13.7
    for p, q in edges(cor):
        m = (p[0] + q[0]) / 2; W = Wall(B, p, q, -1.6 if m > 20 or (p[1] + q[1]) / 2 > 25.9 else TOP - 1., h, BRICK)
        if m > 20 or (p[1] + q[1]) / 2 > 25.9:
            podium(W, 'b', pitch=6.4, top=h); W.paint(0, W.L, 9.5, 10.0, BRICK)
            n = max(1, round(W.L / 6.4)); m = (W.L / n - 1.5) / 3
            for i in range(n):
                for j in range(3): a = W.L / n * i + .75 + m * j + .2; window(W, a, a + m - .4, 10.4, 12.4, cols=2, rows=2, frame=FRAME, depth=.18, lit='office', sill=BAND)
        W.paint(0, W.L, h - .55, h, BAND); W.done()
    flat_roof(B, cor, h - .35, Skin((150, 146, 138), 'roof'), parapet=.3, cope=BAND)
    F = Polygon([(-20.3, -24.2), (-8.7, -24.2), (-8.7, -20.6), (20.3 - 1.0, -20.6), (19.3, -9.1), (.5, -9.1), (.5, 10.8), (6.3, 10.8), (6.3, 24.2), (-19.8, 24.2), (-19.8, 10.3), (-9.8, 10.3), (-9.8, -8.6), (-20.3, -8.6)])
    flat_roof(B, Polygon(pod).difference(F.buffer(-.1)), DECK + .02, Skin((166, 160, 150), 'masonry'), parapet=TOP - DECK - .1, cope=BAND, cell=0, mottle=0)
    B.turned = [(-20.3, -24.2), (-19.8, 24.2)]; top = slab(B, F, ['wWBw', 'wBw', 'WwBwW'], plain=lambda a, b: -9.9 < a < 19 and -10 < b < 11 and not a < -9.7)
    corner(B, -20.3, -24.2, -1, -1, DECK, 4, w=3.2); corner(B, -19.8, 24.2, -1, 1, DECK, 4, w=3.2)
    deck_edge(B, [(6.6, -25.6), (-22.0, -25.6)][::-1]); deck_edge(B, [(7.2, 25.6), (-21.6, 25.6)])
    roofscape(B, F, top, [(-7.5, -1.5, -3, 4, 2.7), (4, 11, -17.5, -13, 2.5)], 9)
    tower(B, 10.6, 15.2, 10.2, 14.8, 23.0)
    for b0 in (-6.5, 4.5): bushes(B, 4.0, 18.0, b0, b0 + 1.7, DECK + .05, .9)
    planter(B, -21.2, -18.4, -6.2, -4.4); planter(B, -21.2, -18.4, 5.2, 7.0); planter(B, 21.2, 22.6, -4.5, -1.2); planter(B, 21.2, 22.6, 11.8, 14.6)
    B.solid([(-22.4, -26.0), (7.0, -26.0), (7.0, -22.6), (20.4, -22.6), (20.4, 26.0), (-22.0, 26.0), (-22.0, 9.4), (-12.2, 9.4), (-12.2, -8.2), (-22.4, -8.2)])
    return B
