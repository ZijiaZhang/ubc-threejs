"""Four garden courts and the two long blocks on Wesbrook Mall: brick bays, siding, balconies between columns, hipped roofs."""
from facade import *

BRICK = Skin((194, 144, 104), 'brick'); CREAM = Skin((178, 172, 160), 'siding', 3); LAP = Skin((222, 215, 196), 'siding', 0); FRAME = Skin((232, 231, 225), 'plaster'); TAUPE = Skin((116, 98, 84), 'timber'); GUTT = Skin((66, 63, 62), 'metal'); EAVES = Skin((70, 66, 64), 'timber'); SOFFIT = Skin((154, 146, 130), 'timber')
CAP = Skin((176, 170, 158), 'plaster'); SLAB = Skin((188, 178, 160), 'plaster'); RAILS = Skin((46, 44, 44), 'metal')

COURT = style(skin=LAP, base=(BRICK, .75), top=(CREAM, 1), nf=4, y0=.35, fh=2.86, frame=FRAME, trim=TAUPE, sill=CAP, rail='picket', railskin=RAILS, slab=SLAB, depth=1.7, bay=BRICK, bayspec='W', bayout=.85, column=BRICK, columntop=CAP,
              colw=.6, bands=((8.62, 8.8, CAP),), door=Skin((84, 48, 36), 'timber'), canopy=EAVES, gap=.2, roofed=False, pipes=4, pipeskin=Skin((150, 140, 122), 'metal'), topposts=TAUPE)
EAVE = 11.75


def court(B, poly, rects, specs, skin, inner, garden, pitch=.235):
    walls = Polygon(poly).buffer(-.55, join_style=2)
    found = shellwalls(B, walls, specs, COURT, EAVE - .05)
    pitched(B, rects, pitch, EAVE, skin, fascia=EAVES, soffit=SOFFIT, walls=walls, thick=.24, gutter=GUTT, cell=1, old=.13)
    # little hipped roofs over the balcony bays, a bit higher than the eaves
    for a0, b0, a1, b1, n in found:
        k = .55; q = [a0 - k, b0 - k, a1 + k, b1 + k]
        if abs(n[0]) > .5: q[0 if n[0] > 0 else 2] += -2.4 if n[0] > 0 else 2.4
        else: q[1 if n[1] > 0 else 3] += -2.4 if n[1] > 0 else 2.4
        pitched(B, [tuple(q)], .3, EAVE + .16, skin, fascia=EAVES, thick=.24, gutter=GUTT, old=.13, far=False)
        W = SOFFIT; B.face([(q[0], EAVE - .08, q[1]), (q[2], EAVE - .08, q[1]), (q[2], EAVE - .08, q[3]), (q[0], EAVE - .08, q[3])], W, n=DOWN, where='near')
    area = unary_union([sbox(*r[:4]) for r in rects])
    for a, b in spread(B, area, 11, 2.5):
        h = EAVE + pitch * roofdepth(rects, a, b); s = B.rng.random()
        if s < .7: B.post(a, b, h - .15, h + .42, .12, GALV if s < .4 else FRAME, sides=6)
        else: B.box(a - .24, a + .24, h - .15, h + .32, b - .24, b + .24, FRAME, skip='b', where='near')
    garden(B)
    B.solid(ring(walls.buffer(.3, join_style=2)))
    return B


def roofdepth(rects, a, b): return max([min(a - r[0], r[2] - a, b - r[1], r[3] - b) for r in rects])


def fences(*runs):
    def garden(B):
        for pts, gates in runs: lowwall(B, pts, .55, BRICK.tone(.95), CAP, fence=.75, gates=gates)
    return garden


LONG = '<PwCwPwDwPwCwP>'; INNER = 'wBwP|wBw'


def northwest(make):
    B = make('courtNW'); P = [(-29.6, -22.7), (30.3, -22.7), (30.3, -.9), (23.4, -.9), (23.4, .8), (-5.2, .8), (-5.2, 20.6), (-12.1, 20.6), (-12.1, 23.), (-28.6, 23.), (-28.6, -1.2), (-29.6, -1.2)]
    def spec(a, b, na, nb, L):
        if nb < -.5: return LONG
        if na < -.5: return '<PwCw|w' if b < 0 else 'wCw|P>'
        if nb > .5 and b > 15: return '<Pw|P' if L > 12 else 'w|'
        if na > .5 and a > 25: return 'PwDwP>'
        return INNER if L > 14 else 'w|' if L > 5.5 else 'w'
    R = [(-30.2, -23.4, 31., -.2), (-29.4, -23.4, -4.5, 23.6)]
    return court(B, P, R, spec, Skin((160, 162, 163), 'shingle', 1), lambda a, b, na, nb: (nb > .5 and b < 5) or (na > .5 and a < 0),
                 fences(([(-29, -27.6), (30, -27.6)], [(9, 2.6), (30, 3), (50, 2.6)]), ([(-33.2, 22), (-33.2, -26)], [(11, 2.4), (36, 2.4)])))


def northeast(make):
    B = make('courtNE'); P = [(-17.2, -26.2), (17.1, -26.2), (17.1, 26.2), (-3.9, 26.2), (-3.9, 16.2), (-5.6, 16.2), (-5.6, -3.7), (-17.2, -3.7)]
    def spec(a, b, na, nb, L):
        if nb < -.5: return '<PwCw|P>'
        if na > .5: return LONG
        if nb > .5 and b > 20: return 'PwP>'
        if na < -.5 and a < -15: return '<PwDwP'
        return INNER if L > 14 else 'w|' if L > 5.5 else 'w'
    R = [(-18., -26.9, 17.8, -2.9), (-6.2, -26.9, 17.8, 26.9)]
    return court(B, P, R, spec, Skin((112, 97, 93), 'shingle', 3), lambda a, b, na, nb: (na < -.5 and a > -7) or (nb > .5 and b < 20),
                 fences(([(-17, -30.6), (17, -30.6)], [(9, 2.6), (26, 2.6)]), ([(21.4, -26), (21.4, 26)], [(12, 2.4), (30, 3), (44, 2.4)])))


def southwest(make):
    B = make('courtSW'); P = [(-30.7, -25.6), (-5.2, -25.6), (-5.2, 3.2), (3.2, 3.2), (3.2, .8), (21.5, .8), (21.5, -.7), (30.9, -.7), (30.9, 25.6), (-30., 25.6), (-30., 3.4), (-30.7, 3.4)]
    def spec(a, b, na, nb, L):
        if nb > .5: return LONG
        if na < -.5 and a > -20: return '.'
        if na < -.5: return '<PwCw|w' if b < 0 else 'wCw|P>'
        if nb < -.5 and b < -20: return 'PwCwP>'
        if na > .5 and a > 25: return '<PwDwP'
        return INNER if L > 14 else 'w|' if L > 5.5 else 'w'
    R = [(-31.4, -26.4, -4.4, 26.4), (-31.4, -.2, 31.7, 26.4)]
    return court(B, P, R, spec, Skin((110, 95, 95), 'shingle', 3), lambda a, b, na, nb: (nb < -.5 and b > -20) or (na > .5 and a < 25),
                 fences(([(30, 30.), (-30, 30.)], [(9, 2.6), (30, 3), (51, 2.6)]), ([(-34.4, 26), (-34.4, -25)], [(14, 2.4), (38, 2.4)])))


def southeast(make):
    B = make('courtSE'); P = [(-31.2, 5.8), (8.5, 4.6), (8.5, -28.4), (31.5, -28.4), (31.5, 26.8), (-29.8, 28.2)]
    def spec(a, b, na, nb, L):
        if nb > .5: return LONG
        if na > .5 and a > 25: return LONG
        if nb < -.5 and b < -20: return '<PwDwP'
        if na < -.5 and a < -20: return 'PwDwP>'
        return INNER if L > 14 else 'w|' if L > 5.5 else 'w'
    R = [(-32., 4.8, 32.3, 28.4), (7.8, -29.2, 32.3, 28.4)]
    return court(B, P, R, spec, Skin((114, 98, 92), 'shingle', 3), lambda a, b, na, nb: (nb < -.5 and b > 0) or (na < -.5 and a > 0),
                 fences(([(16.5, 32.0), (-29, 32.6)], [(15.5, 3), (36.5, 2.6)]), ([(35.9, -28), (35.9, 27)], [(12, 2.4), (32, 3), (46, 2.4)])))


# ------------------------------------------------------------ the long blocks on the Mall
WBRICK = Skin((158, 92, 70), 'brick'); BOARD = Skin((154, 154, 140), 'siding', 3); BROWN = Skin((74, 72, 70), 'timber'); WTRIM = Skin((226, 222, 212), 'plaster')
WES = style(skin=BOARD, base=(WBRICK, 5.7), nf=4, y0=.45, fh=2.95, frame=WTRIM, sill=None, trim=None, rail='picket', railskin=BROWN, slab=BROWN, depth=1.4, column=WBRICK, columntop=WTRIM, colw=.5, bay=None,
            bands=((6.0, 6.3, WTRIM),), door=Skin((70, 60, 54), 'timber'), canopy=BROWN, gap=.32, flatfrom=1, roofed=True, reveal=WTRIM, pipes=5, pipeskin=Skin((120, 96, 78), 'metal'))


KERB = Skin((150, 150, 144), 'shingle', 6)
def terrace(B, b0, b1, a=-27.2):
    """The gardens lie higher than the walk: two low grey walls with a clipped strip between them, a black fence and a tall hedge on the upper one."""
    from rows import clipped
    lowwall(B, [(a, b0), (a, b1)], .5, KERB, CAP.tone(.92)); clipped(B, b0 + .3, b1 - .3, a + .85, .8, .95, cross=True)
    lowwall(B, [(a + 1.8, b0), (a + 1.8, b1)], .62, KERB, CAP.tone(.92), fence=1.05); clipped(B, b0 + .3, b1 - .3, a + 2.75, 1.5, 1., cross=True)


def long_block(B, poly, specs, inner, garden, boxes, st=WES, top=12.25):
    p = Polygon(poly).buffer(-.6, join_style=2)
    found = shellwalls(B, p, specs, st, top, plain=inner)
    o = p.buffer(1.5, join_style=2); i = p.buffer(-3.2, join_style=2)
    # the edge of the roof rises towards the street: a shallow slope all round, gravel inside it
    lo, hi = top - .15, top + .75; R1, R2 = ring(o), ring(i)
    for a, b in edges(o): B.face([(a[0], hi - .42, a[1]), (b[0], hi - .42, b[1]), (b[0], hi, b[1]), (a[0], hi, a[1])], BROWN, where='both')
    B.sheet(o.difference(p.buffer(-.02, join_style=2)), hi - .42, BROWN.tone(1.25), up=False, where='near')
    for a, b in edges(p): W = Wall(B, a, b, top - .02, hi - .4, st.skin, far=False); W.done()
    roof = Skin((92, 88, 84), 'shingle', 3); near = o.buffer(-.02, join_style=2)
    r = ring(o); q = ring(i)
    if len(r) == len(q):
        k = min(range(len(q)), key=lambda k: math.dist(q[k], r[0]))
        for n in range(len(r)):
            a, b, c, d = r[n], r[(n + 1) % len(r)], q[(k + n + 1) % len(q)], q[(k + n) % len(q)]
            f = [(a[0], hi, a[1]), (b[0], hi, b[1]), (c[0], lo + .2, c[1]), (d[0], lo + .2, d[1])]; B.face(f, roof, where='both')
    B.sheet(i, lo + .2, Skin((150, 146, 138), 'roof'), cell=8, mottle=.13, where='near'); B.sheet(i, lo + .2, Skin((150, 146, 138), 'roof'), where='far')
    # parts of the roof stand a step higher
    for j, (a, b) in enumerate(edges(p)):
        L = math.dist(a, b); t = np.subtract(b, a) / L; m = np.array([-t[1], t[0]])
        for k in ([.17, .5, .83] if L > 40 else [.27, .73] if L > 20 else []):
            c = np.array(a) + t * L * k; q = [c - t * 4.6 + m * 1.35, c + t * 4.6 + m * 1.35, c + t * 4.6 - m * 5, c - t * 4.6 - m * 5]; eave(B, Polygon([tuple(v) for v in q]), hi + .5 + .05 * (j % 3), out=.3, thick=.62, skin=BROWN, soffit=BROWN.tone(1.25), top=roof, far=True)
    # braces under the eaves
    for a, b in edges(p):
        L = math.dist(a, b); n = max(1, int(L / 5.2)); t = np.subtract(b, a) / L; m = np.array([-t[1], t[0]])
        for j in range(n): s = np.array(a) + t * L * (j + .5) / n; B.beam((s[0], hi - 1.15, s[1]), (s[0] + m[0] * 1.0, hi - .44, s[1] + m[1] * 1.0), .1, .12, BROWN, skip='e')
    for a0, a1, b0, b1, h in boxes: plant(B, a0, a1, b0, b1, lo + .2, h, Skin((180, 176, 168), 'metal'))
    s = [w for w in spread(B, i, 12, 1.2) if all(not (x[0] - 1 < w[0] < x[1] + 1 and x[2] - 1 < w[1] < x[3] + 1) for x in boxes)]
    for w in s[:3]: unit(B, *w, lo + .2)
    vents(B, s[3:], lo + .2); garden(B); B.solid(ring(p.buffer(.35, join_style=2)))
    return B


def wes_north(make):
    B = make('wesN'); P = [(-25.2, -39.5), (25.2, -39.5), (25.2, 38.4), (.2, 38.4), (.2, -19.6), (-3.2, -19.6), (-3.2, -13.6), (-25.2, -13.6)]
    def spec(a, b, na, nb, L):
        if na > .5 and a > 20 or na < -.5 and a < 5 and b > 0: return 'wwCw|wwCwD' if na < 0 else 'wCww|C'
        if L > 20: return 'wCw|D' if nb > 0 else 'wwC|w'
        return 'w'
    def garden(B): lowwall(B, [(-26.5, -9), (-3.6, -9)], .8, WBRICK, CAP, gates=[(12, 2.6)]); lowwall(B, [(-3.6, -8.6), (-3.6, 38)], .8, WBRICK, CAP, gates=[(9, 2.4), (28, 2.6), (40, 2.4)]); terrace(B, -7.5, 37)
    return long_block(B, P, spec, lambda a, b, na, nb: False, garden, [(-12, -7, -28, -23.5, 1.5), (12, 17, 24, 29, 1.4)])


def wes_south(make):
    B = make('wesS'); P = [(-25.2, 16.2), (1.2, 16.2), (1.2, -35.7), (11.3, -35.7), (11.3, -41.2), (23.5, -41.2), (23.5, -1.2), (25.2, -1.2), (25.2, 41.2), (-25.2, 41.2)]
    def spec(a, b, na, nb, L):
        if na > .5 or na < -.5 and a < 5 and b < 0: return 'wwCw|D' if na < 0 else 'wCww|C'
        if L > 20: return 'wCw|D' if nb < 0 else 'wwC|w'
        return 'w'
    def garden(B): lowwall(B, [(-3.0, 11.6), (-3.0, -35)], .8, WBRICK, CAP, gates=[(9, 2.4), (24, 2.6), (38, 2.4)]); lowwall(B, [(-26.5, 11.9), (-3.2, 11.9)], .8, WBRICK, CAP, gates=[(12, 2.6)]); terrace(B, -34, 10.5)
    return long_block(B, P, spec, lambda a, b, na, nb: False, garden, [(-13, -8, 23, 27.5, 1.5), (13, 17, -28, -24, 1.3)])
