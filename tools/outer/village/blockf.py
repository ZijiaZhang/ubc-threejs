"""The new quarter on University Boulevard: towers with white balcony slabs on a tan stone base, the shops, the low houses, the hall."""
from facade import *
from mixed import bushes, planter

STONE = Skin((212, 200, 176), 'shingle', 5); PANEL = Skin((226, 228, 226), 'siding', 7); PALE = Skin((208, 203, 192), 'siding', 7); CHAR = Skin((70, 71, 74), 'siding', 3); RED = Skin((142, 58, 54), 'siding', 7); SLABW = Skin((228, 229, 226), 'plaster')
MGREY = Skin((92, 95, 98), 'metal'); RIB = Skin((206, 208, 206), 'metal'); GL = Skin((168, 190, 196), 'metal', dirt=.2); MF = Skin((54, 57, 61), 'metal'); SOFW = Skin((206, 206, 202), 'plaster'); CANO = Skin((112, 126, 134), 'metal'); WOOD = Skin((172, 126, 88), 'timber'); COREN = Skin((190, 74, 46), 'timber')
SPAN = Skin((118, 125, 131), 'metal'); RAILG = Skin((104, 115, 121), 'glass')          # grey bands between the floors of a glazed front; clear rails, which mostly show the sky


def lite(W, a, b, y0, y1, n=2, split=None, d=.03, frame=MF, share=None):
    """A flat window before a painted wall, for the many floors high up. The page draws its frame and what hangs in it."""
    D = dress(W.B, 'home', lights=1 if n == 2 else 0, bars={1: 0, 2: 0, 3: 7}.get(n, 5), paint=paint_of(frame), lamp=lamp(W.B))
    if n == 1: D.lights = 3
    W.pane(a, b, y0, y1, d + .01, None, D); W.lay(a, b, y0, y1, Skin((46, 54, 60), 'glass'), D)


def balcony_l(B, a, b, sa, sb, la, lb, out, y, low):
    """A white slab round a corner of the house (corner a, b; sa, sb the outside), with clear rails."""
    P = sbox(min(a - sa * la, a + sa * out), min(b - sb * lb, b + sb * out), max(a - sa * la, a + sa * out), max(b - sb * lb, b + sb * out)); Q = P.difference(sbox(min(a, a - sa * 99), min(b, b - sb * 99), max(a, a - sa * 99), max(b, b - sb * 99)))
    B.sheet(Q, y, SLABW, where='near'); B.sheet(Q, y - .24, SOFW, up=False, where='near')
    for p, q in edges(Q):
        if min(abs(p[0] - a) + abs(q[0] - a), abs(p[1] - b) + abs(q[1] - b)) < .02: continue
        B.face([(p[0], y - .24, p[1]), (q[0], y - .24, q[1]), (q[0], y, q[1]), (p[0], y, p[1])], SLABW, where='near'); L = math.dist(p, q); t = np.subtract(q, p) / L; n = np.array([-t[1], t[0]]) * .07; u, v = np.array(p) - n, np.array(q) - n
        if low: B.beam((u[0], y + 1.04, u[1]), (v[0], y + 1.04, v[1]), .05, .045, MF, skip='eb'); [B.post(*(np.array(p) - n + t * L * k / max(1, round(L / 1.6))), y, y + 1.0, .04, MF, top=False) for k in range(max(1, round(L / 1.6)))]
        else: B.face([(u[0], y + 1.02, u[1]), (v[0], y + 1.02, v[1]), (v[0], y + 1.07, v[1]), (u[0], y + 1.07, u[1])], MF, where='near', plain=True)
        B.face([(u[0], y + .07, u[1]), (v[0], y + .07, v[1]), (v[0], y + 1.02, v[1]), (u[0], y + 1.02, u[1])], RAILG, where='near', plain=True)
        if L > out + .5: B.face([(p[0], y - .24, p[1]), (q[0], y - .24, q[1]), (q[0], y + .02, q[1]), (p[0], y + .02, p[1])], SLABW, where='far'); B.face([(p[0], y + .02, p[1]), (q[0], y + .02, q[1]), (q[0], y + 1.0, q[1]), (p[0], y + 1.0, p[1])], Skin(CHAR.rgb * .6 + GL.rgb * .25, 'plaster'), where='far')


def high(B, w, d, nf, stone, skin, spec, corners, y0=.3, g=4.2, fh=2.95, plan=None, box=None, low=4, bal=(5.4, 5.4, 1.7)):
    """A tower. spec(side) -> letters: c dark glazing at the corner, p light panel with a window pair, q panel with a narrow window and an accent, g a dark glazed bay,
    m a balcony bay, b blank panel, d the way in, W a long front of glass with grey bands, C and K dark panels down to the ground (corner, narrow windows).
    stone: number of floors in stone; blank: letters that have none."""
    poly = plan or [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]; y = lambda f: y0 + (g + fh * (f - 1) if f else 0); top = y(nf); WD = dict(c=5.2, p=4.2, q=2.6, g=3.6, m=4.6, b=1.6, d=4.4, W=8.6, C=5.2, K=3.)
    for p, q in edges(poly):
        W = Wall(B, p, q, -1.8, top + .45, skin); s = spec(*W.n); k = W.L / sum(WD[c] for c in s); a = 0.
        for c in s:
            b = a + WD[c] * k; m = (a + b) / 2
            if c in 'cgm': W.paint(a, b, y(stone), top, CHAR)
            if c in 'CKW': W.paint(a, b, -9, top, SPAN if c == 'W' else CHAR)
            if c == 'q': W.paint(m - .55, m + .55, y(stone), top, skin.tone(.9))
            if c not in 'CKW': W.paint(a, b, -9, y(stone), STONE)
            for f in range(nf):
                Y = y(f); H = g if f == 0 else fh
                if f < stone and c not in 'CKW':
                    if c == 'd' and f == 0: shop(W, m - 1.9, m + 1.9, Y + .02, Y + 3.2, panes=4, frame=MF, base=0, door_at=(1, 2), transom=.6, depth=.5, sells=6, sheets=False); canopy(W, m - 2.6, m + 2.6, Y + 3.3, 2.2, MF, rods=False, under=WOOD); B.lantern(W.at(m, Y + 3., 1.3), .5); B.entry(W, m, Y, level(W, m), 4.); continue
                    if c == 'b': continue
                    t = Y + H - .75; v = 1.5 if c in 'pq' else 2.7
                    if f == 0 and c in 'gm': W.hole(m - 1.5, m + 1.5, Y, t, far=Skin((60, 58, 58), 'plaster')); W.reveal(m - 1.5, m + 1.5, Y, t, 1.1, STONE, 'lrtb'); W.quad(m - 1.5, m + 1.5, Y, t, -1.1, RED if c == 'g' else CHAR); W.quad(m - .5, m + .5, Y + .02, Y + 2.2, -1.07, MF); W.pane(m - .36, m + .36, Y + .4, Y + 2.05, -1.05, (70, 78, 82), (False, 2)); W.pane(m + .65, m + 1.3, Y + .4, t - .3, -1.05, (52, 60, 64), (False, 2)); canopy(W, m - 1.7, m + 1.7, t + .05, 1.1, CANO, rods=False, thick=.12); continue
                    window(W, m - v / 2, m + v / 2, Y + (.35 if f else .55), t, cols=2 if v < 2 else 3, rows=2, split=.72 if f else .3, frame=MF, depth=.2, reveal=STONE, stain='auto' if B.rng.random() < .3 else None)
                else:
                    n = {'c': 4, 'C': 4, 'W': 7, 'g': 3, 'm': 3, 'p': 2, 'd': 2, 'q': 1, 'K': 1}.get(c)
                    if n is None: continue
                    v = {'c': (b - a) - .5, 'C': (b - a) - .5, 'W': (b - a) - .3, 'g': (b - a) - .5, 'm': (b - a) - .8, 'p': 1.9, 'd': 1.9, 'q': .8, 'K': .9}[c]; lo = {'p': .75, 'd': .75, 'q': .75, 'K': 1.1}.get(c, .12); hi = Y + (3.2 if f == 0 else 2.55)
                    if c == 'W':
                        e = m + (.16 if B.rng.random() < .5 else -.16) * v; lite(W, m - v / 2, e - .04, Y + .08, hi, 4); lite(W, e + .04, m + v / 2, Y + .08, hi, 4); W.quad(m - v / 2, m + v / 2, Y + .92, Y + .98, .05, MF, where='near')
                    else: lite(W, m - v / 2, m + v / 2, Y + lo, hi, n, split=.95 if c in 'cg' else None)
                    if c == 'q' and f < 6 and (f + B.seed) % 3 == 0: W.quad(m - .55, m + .55, Y - .5, Y + .7, .06, RED); W.lay(m - .55, m + .55, Y - .5, Y + .7, RED)
                    if c == 'm': balcony(W, a + .2, b - .2, Y, 1.55, slab=SLABW, kind='glass', panel=RAILG, skin=MF, things=f < 7)
            if c not in 'cgmdCKW': W.quad(a, a + .05, y(stone), top, .014, skin.tone(.72), where='near')
            a = b
        for f in range(stone + 1, nf): W.quad(0, W.L, y(f) - .2, y(f) - .02, .045, SLABW, where='near')
        dark = [(sum(WD[c] for c in s[:i]) * k, sum(WD[c] for c in s[:i + 1]) * k) for i, c in enumerate(s) if c in 'CKW']; lo_, hi_ = max([v for u, v in dark if u < .1] + [0]), min([u for u, v in dark if v > W.L - .1] + [W.L])
        W.block(lo_, hi_, y(stone) - .18, y(stone) + .1, 0, .14, SLABW, 'ftb', where='near'); W.paint(0, W.L, top - .25, top + .45, SLABW); W.done()
    for (a, b, sa, sb, *first) in corners:
        for f in range(first[0] if first else stone, nf): balcony_l(B, a, b, sa, sb, bal[0], bal[1], bal[2], y(f), f < low)
        o = .5; B.sheet(sbox(min(a - sa * bal[0], a + sa * (bal[2] + o)), min(b - sb * bal[1], b + sb * (bal[2] + o)), max(a - sa * bal[0], a + sa * (bal[2] + o)), max(b - sb * bal[1], b + sb * (bal[2] + o))).difference(Polygon(poly).buffer(-.02)), top + .05, SOFW, up=False)
        B.box(min(a - sa * bal[0], a + sa * (bal[2] + o)), max(a - sa * bal[0], a + sa * (bal[2] + o)), top + .05, top + .3, min(b - sb * bal[1], b + sb * (bal[2] + o)), max(b - sb * bal[1], b + sb * (bal[2] + o)), SLABW, skip='b')
    P = Polygon(poly); flat_roof(B, P, top + .02, Skin((168, 163, 156), 'roof'), parapet=.42, thick=.25, cope=SLABW, mottle=.12)
    for q in box or (): plant(B, *q[:4], top + .02 + (q[5] if len(q) > 5 else 0), q[4], CHAR, cap=SLABW)
    s = [e for e in spread(B, P, 9, 1.6) if all(not (q[0] - 1 < e[0] < q[1] + 1 and q[2] - 1 < e[1] < q[3] + 1) for q in box or ())]
    for e in s[:3]: unit(B, *e, top)
    vents(B, s[3:], top); B.solid(ring(P.buffer(.05, join_style=2))); return top


def cedar(make):
    """The tall one: four floors in stone, pale panels and dark glazing, slabs round the corners."""
    B = make('bfTower', x=1335.5, z=199.5, turn=45.5); w, d = 27.5, 29.
    def spec(na, nb): return {(0, -1): 'cpgqpc', (1, 0): 'cpqgpc', (0, 1): 'Wmppc', (-1, 0): 'cqpdpqc'}[(round(na), round(nb))]
    high(B, w, d, 18, 4, PALE, spec, [(-w / 2, -d / 2, -1, -1), (w / 2, -d / 2, 1, -1), (w / 2, d / 2, 1, 1), (-w / 2, d / 2, -1, 1, 1)], fh=2.93, g=3.9, box=[(-8, 7.5, -7, 7, 3.4), (-4, 5, -4, 4.6, 2.0, 3.4)], bal=(5., 5., 1.5))
    for a0 in (-11, -3.5, 4.5): bushes(B, a0, a0 + 5, -d / 2 - 4.0, -d / 2 - 2.6, lev(B, a0 + 2.5, -d / 2 - 3.3), .9)
    return B


def lev(B, a, b): return float(B.ground(np.array([a]), np.array([b]))[0])


def plaza(B, a, bs, shelter):
    """In front of the way in: beds behind low walls of rusted steel with shrubs, a timber shelter with a table, blocks to sit on."""
    RUST = Skin((132, 72, 50), 'plaster', dirt=1.4); SOIL = Skin((62, 50, 40), 'plaster'); ROOFG = Skin((140, 144, 146), 'shake', 3); TIM = Skin((176, 124, 84), 'timber')
    for b0, b1, w in bs:
        r = w / 2; t = np.linspace(0, math.pi, 7); C = [(a + r * math.cos(v), b1 - r + r * math.sin(v)) for v in t] + [(a - r * math.cos(v), b0 + r - r * math.sin(v)) for v in t]; P = Polygon(C); y = max(lev(B, *q) for q in C) + .42
        for p, q in edges(C):
            g0, g1 = lev(B, *p), lev(B, *q); B.face([(p[0], g0 - .3, p[1]), (q[0], g1 - .3, q[1]), (q[0], y, q[1]), (p[0], y, p[1])], RUST, tone=[.75, .75, 1., 1.], where='near'); B.face([(p[0], g0 - .3, p[1]), (q[0], g1 - .3, q[1]), (q[0], y, q[1]), (p[0], y, p[1])], RUST, where='far')
        B.sheet(P.difference(P.buffer(-.1)), y, RUST, where='near'); B.sheet(P.buffer(-.1), y - .07, SOIL, where='near'); B.sheet(P, y, Skin((74, 84, 50), 'plaster'), where='far'); B.solid(ring(P))
        for s, h in ((-.42, .55), (.42, .8)):
            for k in np.arange(b0 + r * .7, b1 - r * .7 - 1.4, 1.75): bushes(B, a + s * w * .5 - .6, a + s * w * .5 + .6, k, k + 1.5, y - .08, h * (.7 + .7 * B.rng.random()))
    a0, b0 = shelter; g = lev(B, a0, b0); X, Z = 1.75, 1.35
    for sa in (-1, 1):
        for sb in (-1, 1): p = (a0 + sa * X, b0 + sb * Z); gp = lev(B, *p); B.post(*p, gp - .2, g + 2.35, .19, TIM, sides=4, where='both', top=False)
        B.beam((a0 + sa * X, g + 2.35, b0 - Z - .4), (a0 + sa * X, g + 2.35, b0 + Z + .4), .16, .24, TIM); B.face([(a0 + sa * X, g + 2.47, b0 - Z), (a0 + sa * X, g + 3.05, b0), (a0 + sa * X, g + 2.47, b0 + Z)][::sa], TIM)
        B.face([(a0 + sa * X, g + 2.47, b0 - Z), (a0 + sa * X, g + 3.05, b0), (a0 + sa * X, g + 2.47, b0 + Z)][::-sa], TIM)
    e = .45; zz, yy = Z + e, 3.12 - (Z + e) * .43
    for s in (-1, 1):
        q = [(a0 - X - e, g + 3.12, b0), (a0 + X + e, g + 3.12, b0), (a0 + X + e, g + yy, b0 + s * zz), (a0 - X - e, g + yy, b0 + s * zz)]; B.face(q[::-1] if s > 0 else q, ROOFG); B.face([(x, y - .07, z) for x, y, z in (q if s > 0 else q[::-1])], TIM, tone=.8)
        q = [(a0 - X - e, g + yy - .1, b0 + s * zz), (a0 + X + e, g + yy - .1, b0 + s * zz), (a0 + X + e, g + yy + .02, b0 + s * zz), (a0 - X - e, g + yy + .02, b0 + s * zz)]; B.face(q if s > 0 else q[::-1], MF, where='near')
    B.box(a0 - .9, a0 + .9, g + .71, g + .76, b0 - .36, b0 + .36, TIM, where='near')
    for s in (-1, 1): B.box(a0 - .9, a0 + .9, g + .41, g + .46, b0 + s * .72 - .13, b0 + s * .72 + .13, TIM, where='near'); B.beam((a0 + s * .6, g + .02, b0 - .7), (a0 + s * .6, g + .7, b0 + .1), .07, .09, TIM, skip='e'); B.beam((a0 + s * .6, g + .02, b0 + .7), (a0 + s * .6, g + .7, b0 - .1), .07, .09, TIM, skip='e')
    B.solid([(a0 - .9, b0 - .85), (a0 + .9, b0 - .85), (a0 + .9, b0 + .85), (a0 - .9, b0 + .85)])
    for b in (b0 - 6.5, b0 - 10.): gy = lev(B, a0 + 1., b); B.box(a0 + .75, a0 + 1.25, gy - .2, gy + .38, b - .9, b + .9, CONCRETE, skip='bt', where='near'); B.box(a0 + .72, a0 + 1.28, gy + .38, gy + .44, b - .85, b + .85, TIM, where='near'); B.solid([(a0 + .7, b - .9), (a0 + 1.3, b - .9), (a0 + 1.3, b + .9), (a0 + .7, b + .9)])


def boulevard(make):
    """The white one at the corner: two floors of stone, white panels with red marks, long slabs."""
    B = make('bfBlvd'); w, d = 28., 31.
    def spec(na, nb): return {(0, -1): 'cpmbKC', (1, 0): 'cqpqpgc', (0, 1): 'cpgqpc', (-1, 0): 'Cpmdpmc'}[(round(na), round(nb))]
    top = high(B, w, d, 12, 2, PANEL, spec, [(w / 2, -d / 2, 1, -1), (-w / 2, -d / 2, -1, -1), (w / 2, d / 2, 1, 1), (-w / 2, d / 2, -1, 1)], fh=3.0, g=4.3, box=[(-7, 5.5, -6, 6.5, 3.3), (6.2, 9, -2, 3, 2.4)], bal=(5.4, 5.4, 1.8))
    # the curved concrete wall with planting at the corner
    t = np.linspace(-.1, 1.15, 9); r = 13.; pts = [(w / 2 - 5.5 + r * math.sin(v), -d / 2 + 6.5 - r * math.cos(v)) for v in t]
    for p, q in zip(pts[:-1], pts[1:]):
        for s in (1, -1):
            n = np.array([(p[1] - q[1]), (q[0] - p[0])]) / math.dist(p, q) * -.16 * s; ga, gb = lev(B, *p), lev(B, *q); f = [(p[0] + n[0], ga - .4, p[1] + n[1]), (q[0] + n[0], gb - .4, q[1] + n[1]), (q[0] + n[0], gb + 1.05, q[1] + n[1]), (p[0] + n[0], ga + 1.05, p[1] + n[1])]; B.face(f if s < 0 else f[::-1], CONCRETE.tone(1.08), where='near')
        n = np.array([(p[1] - q[1]), (q[0] - p[0])]) / math.dist(p, q) * .16; f = [(p[0] + n[0], lev(B, *p) + 1.05, p[1] + n[1]), (q[0] + n[0], lev(B, *q) + 1.05, q[1] + n[1]), (q[0] - n[0], lev(B, *q) + 1.05, q[1] - n[1]), (p[0] - n[0], lev(B, *p) + 1.05, p[1] - n[1])]; nn = np.cross(np.subtract(f[1], f[0]), np.subtract(f[2], f[0])); B.face(f if nn[1] > 0 else f[::-1], CONCRETE, where='near')
        B.fence(p, q, .2, 1.05)
    for v in (.1, .4, .7, 1.): p = (w / 2 - 5.5 + (r - 1.3) * math.sin(v), -d / 2 + 6.5 - (r - 1.3) * math.cos(v)); bushes(B, p[0] - 1, p[0] + 1, p[1] - .6, p[1] + .6, lev(B, *p), .8)
    plaza(B, -19.8, ((-15.5, 1.2, 3.4), (6.6, 15., 3.)), (-28.5, 12.))
    return B


SHOPS = [('GROCERY', 1), ('COFFEE', 0), ('DENTAL', 2), ('BAKERY', 0), ('PHO', 0), ('RAMEN', 4), ('BOOKS', 5)]


def shops_flats(make):
    """Two floors of stone to the boulevard and four floors of long balconies over them; behind, the shops under timber beams."""
    B = make('bfShops'); w, d = 46., 14.; y0 = .3; b0, b1 = -9.2, 4.8; ys = [y0, y0 + 3.9] + [y0 + 7.4 + 3.05 * i for i in range(5)]; top = ys[-1]
    P = [(-w / 2, b0), (w / 2, b0), (w / 2, b1), (-w / 2, b1)]; n = 10; k = w / n
    for p, q in edges(P):
        W = Wall(B, p, q, -1.7, top, CHAR); W.paint(0, W.L, -9, ys[2], STONE); L = W.L
        if abs(W.n[0]) > .5:
            W.paint(0, L, ys[2], top, RED if W.n[0] > 0 else PANEL); W.block(0, L, ys[2] - .1, ys[2] + .14, 0, .12, SLABW, 'flrtb'); W.lay(0, L, ys[2] - .1, ys[2] + .14, SLABW, d=.12)
            for m, v, n_ in ((L * .22, 1.1, 2), (L * .52, .45, 1), (L * .8, 1.1, 2)):          # windows one over the other in dark strips
                W.paint(m - v - .12, m + v + .12, ys[0] + .3, ys[1] + 2.8, MGREY); W.paint(m - v - .12, m + v + .12, ys[2] + .3, top - .35, MGREY)
                for f in range(6): (window(W, m - v, m + v, ys[f] + .55, ys[f] + 2.65, cols=n_, frame=MF, depth=.15) if f < 2 else lite(W, m - v, m + v, ys[f] + .5, ys[f] + 2.45, n_, d=.02))
        elif W.n[1] < 0:
            W.block(0, L, ys[2] - .1, ys[2] + .35, 0, .12, STEEL, 'ftb'); W.lay(0, L, ys[2] - .1, ys[2] + .35, STEEL, d=.12)
            for i in range(n):
                a, b = k * i, k * (i + 1); m = (a + b) / 2
                if i % 2 == 0:                                           # a dark field between two piers of stone, tall windows in it
                    W.paint(m - 1.95, m + 1.95, -9, ys[1] + 2.85, MGREY); W.block(m - 1.95, m + 1.95, -1., y0 + .5, 0, .06, STONE, 'ft')
                    for x in (m - .98, m + .98): window(W, x - .84, x + .84, y0 + .6, ys[1] + 2.75, cols=2, rows=4, frame=MF, depth=.12)
                else:                                                    # a deep doorway: red wall, canopy, gate, steps
                    x0, x1, t = m - 1.7, m + 1.7, 3.3; g = level(W, m); W.hole(x0, x1, y0, t, far=Skin((92, 48, 46), 'plaster')); W.reveal(x0, x1, y0, t, 1.5, STONE, 'lrtb'); W.quad(x0, x1, y0, t, -1.5, RED); W.quad(m - 1.2, m - .2, y0, y0 + 2.2, -1.47, MF); W.pane(m - 1.05, m - .35, y0 + .3, y0 + 2.05, -1.44, (74, 82, 86), (False, 3)); W.pane(m + .1, m + 1.3, y0 + .3, y0 + 2.6, -1.46, (52, 60, 64), (False, 3))
                    canopy(W, x0 - .15, x1 + .15, t + .08, 1.2, CANO, rods=False, thick=.12); window(W, m - 1.4, m + 1.4, ys[1] + .55, ys[1] + 2.75, cols=3, rows=1, frame=MF, depth=.2, reveal=STONE)
                    r = lambda s, v: tuple(W.p0 + W.t * s + W.n * v)
                    for u, v in ((x0, m - .65), (m + .65, x1)): slant(B, r(u, .05), r(v, .05), y0, y0, 1.15, BLACK, gap=.16)
                    B.entry(W, m, y0, g, 1.3)
                    if y0 - g > .1: steps(W, m - .65, m + .65, g, y0, tread=.3, landing=.9, rails=False)
                if i: W.quad(a - .04, a + .04, y0, ys[2] - .1, .016, STONE.tone(.7))
        else:
            for i in range(n):
                m = k * (i + .5); window(W, m - 1.2, m + 1.2, ys[1] + 1.3, ys[1] + 2.9, cols=3, frame=MF, depth=.15) if True else None
        if abs(W.n[1]) > .5:                                                # the four floors of flats: glazing, dark boxes, long slabs
            for f in range(2, 6):
                Y = ys[f]
                for i in range(n):
                    m = k * (i + .5); lite(W, m - 1.75, m + 1.2, Y + .08, Y + 2.5, 3, split=.9 if i % 2 else None)
                    if (i + f) % 2 == 0: W.quad(m + 1.35, m + 2.2, Y, Y + 2.7, .05, PANEL)
                for g_ in range(n // 2):                                       # one slab for two flats
                    a, b = 2 * k * g_ + .15, 2 * k * (g_ + 1) - .15; balcony(W, a, b, Y, 1.9 if W.n[1] < 0 else 1.5, slab=SLABW, kind='clear', skin=MF, thick=.26, soffit=SOFW, h=1.05); m = (a + b) / 2
                    B.beam(W.at(m, Y + .9, .05), W.at(m, Y + .9, 1.75 if W.n[1] < 0 else 1.35), .05, 1.75, PANEL.tone(.95), skip='b')
        W.done()
    pp = Polygon(P); eave(B, pp, top, out=2.0, thick=.3, skin=SLABW, soffit=SOFW, top=Skin((222, 222, 217), 'roof'), cell=7, mottle=.1)
    for i in range(5): a = -w / 2 + 4 + 9.2 * i; plant(B, a, a + 3.6, -5.4, -1.6, top + .3, 2.3, CHAR, cap=SLABW)
    for a in (-17, -7, 3, 13): unit(B, a + 1.2, 1.8, top + .3)
    # the shop floor behind: a wedge with an arcade of timber posts
    q = [(-23., 4.8), (23., 4.8), (31., 19.8), (17., 24.2)]
    c = lambda x, z: (((x - B.x) * B.c + (z - B.z) * B.s), (-(x - B.x) * B.s + (z - B.z) * B.c)); a, b_, e = c(1217, 92), c(1202, 122), c(1253, 148)
    W_ = [(-21., 4.8), (b_[0], b_[1]), (e[0], e[1]), (23., 4.8)]; inner = Polygon(W_).buffer(-2.6, join_style=2); inner = Polygon(list(inner.exterior.coords)).union(sbox(-18, 4.8, 21, 8)).simplify(.05); h = 4.9
    for p, q in edges(inner):
        W = Wall(B, p, q, -1.2, h - .3, CHAR); m_ = (p[1] + q[1]) / 2
        if m_ < 5: continue
        if W.L < 2.6: W.done(); continue
        z = max(1, round(W.L / 4.6)); s = W.L / z
        for i in range(z): shop(W, s * i + .25, s * (i + 1) - .25, y0 - .1, 3.7, panes=4, frame=MF, door_at=[1, 2, 1][i % 3], transom=.8, base=.2, depth=.15, sells=(g := next_word(B, SHOPS))[1], grid=0, outside=.45 * (i % 2 == 0)); sign(W, s * (i + .5), 3.86, g[0], .3, kind=('letters', 'box', 'letters')[i % 3], colour='white', back=('blue', 'green', 'black')[(i + int(abs(m_))) % 3])
        W.done()
    o = Polygon(W_); B.sheet(o.difference(sbox(-99, -99, 99, 4.8)), h + .32, Skin((170, 164, 154), 'masonry'), cell=8, mottle=.08, where='near'); B.sheet(o, h + .32, Skin((170, 164, 154), 'masonry'), where='far'); B.sheet(o.difference(inner.buffer(-.05)), h, WOOD, up=False)
    for p, q in edges(o):
        if (p[1] + q[1]) / 2 < 5: continue
        B.face([(p[0], h, p[1]), (q[0], h, q[1]), (q[0], h + .45, q[1]), (p[0], h + .45, p[1])], STEEL); L = math.dist(p, q); z = max(1, round(L / 4.)); t = np.subtract(q, p) / L; m = np.array([t[1], -t[0]])
        for i in range(z + 1):
            s = min(max(L * i / z, .5), L - .5); x = np.array(p) + t * s + m * .45; g = lev(B, *x); i % 2 and B.lantern((x[0] + m[0], h - .5, x[1] + m[1]), .3); B.box(x[0] - .16, x[0] + .16, g - .2, h - .35, x[1] - .16, x[1] + .16, WOOD, skip='tb', where='near'); B.box(x[0] - .22, x[0] + .22, g - .2, g + .25, x[1] - .22, x[1] + .22, CONCRETE, skip='b', where='near'); y = x + m * 2.6; B.beam((x[0], h - .2, x[1]), (y[0], h - .2, y[1]), .2, .36, WOOD, skip='e')
        u, v = np.array(p) + m * .45 + t * .3, np.array(q) + m * .45 - t * .3; B.beam((u[0], h - .22, u[1]), (v[0], h - .22, v[1]), .22, .4, WOOD)
        rail(B, [tuple(np.array(p) + m * .35 + t * .35), tuple(np.array(q) + m * .35 - t * .35)], h + .32, h=1.05, kind='clear', skin=MF)
    # a low curved wall of pale ribs at the corner of the two streets, no word on it
    v = np.linspace(math.radians(180 - 20), math.radians(270 + 10), 41); r = 4.2; pt = lambda t, k: (-26.6 + (r + k) * math.cos(t), -.4 + (r + k) * math.sin(t)); g0_ = min(lev(B, *pt(t, 0)) for t in v[::8]); hi = g0_ + 1.35
    for i in range(40):
        t0, t1 = v[i], v[i + 1]; k = .05 if i % 2 else 0.; mid = pt((t0 + t1) / 2, 0); nn = np.array([math.cos((t0 + t1) / 2), 0, math.sin((t0 + t1) / 2)]); lo = lev(B, *mid) - .4
        q = lambda t, d, y: (pt(t, d)[0], y, pt(t, d)[1])
        B.face([q(t1, k, lo), q(t0, k, lo), q(t0, k, hi), q(t1, k, hi)], RIB, n=nn, where='near'); B.face([q(t0, -.22, lo), q(t1, -.22, lo), q(t1, -.22, hi), q(t0, -.22, hi)], RIB, n=-nn, where='near')
        if k: [B.face(([q(t, 0, lo), q(t, k, lo), q(t, k, hi), q(t, 0, hi)])[::z], RIB.tone(.8), where='near') for t, z in ((t0, 1), (t1, -1))]
        if i % 5 == 0: u0, u1 = v[i], v[i + 5]; B.fence(pt(u1, -.1), pt(u0, -.1), .16, 1.3); B.face([q(u1, 0, g0_ - .3), q(u0, 0, g0_ - .3), q(u0, 0, hi), q(u1, 0, hi)], RIB, n=nn, where='far')
        B.face([q(t0, -.26, hi), q(t0, .09, hi), q(t1, .09, hi), q(t1, -.26, hi)][::-1], STEEL, n=(0, 1, 0), where='near')
    for a, b in ((-12, 10), (0, 12), (12, 15), (20, 12)): planter(B, a - 1.6, a + 1.6, b - .7, b + .7, .55, 1.0, y=h + .32) if o.buffer(-2).contains(Point(a, b)) else None
    B.solid(ring(pp)); B.solid(ring(inner)); return B


def low_house(B, w, d, nf, specs, y0=.3, fh=3.05, base=1, boxes=(), eave_=1.0, top_in=0.):
    """Three floors: stone below, white and dark above, a thin white roof."""
    P = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]; y = lambda f: y0 + fh * f; top = y(nf)
    for p, q in edges(P):
        W = Wall(B, p, q, -1.7, top, PANEL); s = specs(*W.n); WD = dict(p=4., g=3.8, q=2.2, m=4.6, b=1.2, r=1.); k = W.L / sum(WD[c] for c in s); a = 0.
        W.paint(0, W.L, -9, y(base) - .1, STONE)
        for c in s:
            b = a + WD[c] * k; m = (a + b) / 2
            if c in 'gm': W.paint(a, b, y(base) - .1, top, CHAR)
            if c == 'r': W.paint(a, b, y(base) - .1, top, RED)
            for f in range(nf):
                Y = y(f)
                if c in 'br': continue
                if f < base:
                    if c in 'gm':
                        g = level(W, m); W.hole(m - 1.4, m + 1.4, Y, Y + 2.6, far=Skin((66, 62, 62), 'plaster')); W.reveal(m - 1.4, m + 1.4, Y, Y + 2.6, .9, STONE, 'lrtb'); W.quad(m - 1.4, m + 1.4, Y, Y + 2.6, -.9, CHAR); W.quad(m - 1.1, m - .1, Y, Y + 2.15, -.87, RED if (int(m) + B.seed) % 2 else WOOD); W.pane(m + .15, m + 1.2, Y + .3, Y + 2.3, -.86, (54, 62, 66), (False, 3)); canopy(W, m - 1.5, m + 1.5, Y + 2.66, .8, CANO, rods=False, thick=.1)
                        B.entry(W, m, Y, g, 1.6)
                        if Y - g > .1: steps(W, m - .8, m + .8, g, Y, tread=.3, landing=.8, rails=False)
                    else: window(W, m - (.8 if c == 'p' else .45), m + (.8 if c == 'p' else .45), Y + .6, Y + 2.4, cols=2 if c == 'p' else 1, frame=MF, depth=.2, reveal=STONE, stain='auto' if B.rng.random() < .3 else None)
                else:
                    if c == 'm': window(W, m - 1.6, m + 1.6, Y + .06, Y + 2.5, cols=3, frame=MF, depth=.12); balcony(W, a + .2, b - .2, Y, 1.4, slab=SLABW, kind='clear', skin=MF)
                    elif c == 'g': window(W, m - 1.45, m + 1.45, Y + .15, Y + 2.5, cols=3, rows=2, split=.66, frame=MF, depth=.1)
                    else: window(W, m - (.95 if c == 'p' else .4), m + (.95 if c == 'p' else .4), Y + .7, Y + 2.4, cols=2 if c == 'p' else 1, frame=MF, depth=.1)
            a = b
        for f in range(base, nf): W.quad(0, W.L, y(f) - .14, y(f) - .02, .03, SLABW, where='near')
        W.done()
    p = Polygon(P); eave(B, p, top, out=eave_, thick=.24, skin=SLABW, soffit=SOFW, top=Skin((214, 213, 207), 'roof'), cell=6, mottle=.13)
    for q in boxes: plant(B, *q[:4], top + .24, q[4], q[5] if len(q) > 5 else CHAR, cap=SLABW, louvres=False); W = Wall(B, (q[0], q[3]), (q[1], q[3]), top + .24, top + .24 + q[4], CHAR, far=False, near=False); lite(W, .4, W.L - .4, top + .5, top + q[4] - .1, 2, d=.02)
    s = [e for e in spread(B, p, 8, 1.) if all(not (q[0] - .8 < e[0] < q[1] + .8 and q[2] - .8 < e[1] < q[3] + .8) for q in boxes)]; vents(B, s, top + .24); B.solid(ring(p.buffer(.05, join_style=2))); return top


def acadia(make):
    B = make('bfAcadia'); w, d = 15.6, 44.; top = low_house(B, w, d, 3, lambda na, nb: 'gpqmpgqpmpgqp' if na < -.5 else 'mpgpmpgpmpg' if na > .5 else 'pgp' if nb < 0 else 'bpb', fh=3.35, boxes=[(-3., 1.8, -17 + 11. * i, -13 + 11. * i, 2.3) for i in range(4)], eave_=1.2)
    RP = Skin((172, 58, 48), 'siding', 7); CG = Skin((206, 217, 213), 'siding', 3); e = d / 2     # the red stair box at the corner, ribbed glass beside it
    B.box(-w / 2 - .45, -w / 2 + 5.2, -1., 13.4, e - 4.6, e + .5, RP, skip='b'); B.box(-w / 2 + 5.2, w / 2 + .3, 4.1, 10.55, e + .02, e + .35, CG, skip='nw')
    W = Wall(B, (-w / 2, e + .02), (w / 2, e + .02), 0, 13, RED, far=False, near=False); W.quad(5.3, w, -1., 4.1, .03, CHAR, where='both')
    for i in range(4): a = 5.6 + 2.45 * i; W.pane(a, a + 2.25, .45, 3.3, .045, (52, 58, 60), (False, 4)); W.block(a + 2.25, a + 2.45, 0, 3.4, 0, .1, WOOD, 'flr')
    canopy(W, 5.3, w + .6, 3.55, 2.4, STEEL, rods=False, under=WOOD)
    for a in np.arange(5.8, w + .3, 1.6): W.block(a - .07, a + .07, 3.3, 3.55, .1, 2.3, WOOD, 'flrb')
    words(W, 10.4, 4.6, 'CHICKEN', .5, Skin((172, 58, 48), 'plaster', dirt=0), d=.36)
    W.quad(1.2, 2.4, .1, 2.5, .53, MF); W.pane(1.3, 2.3, .2, 2.4, .56, (52, 58, 60), (False, 2))
    for b in np.arange(-20, 20, 5.6): lowwall(B, [(-w / 2 - 3.4, b + 3.8), (-w / 2 - 3.4, b)], .6, STONE, SLABW, fence=.55, step=6.)
    return B


BLOCK = Skin((204, 191, 167), 'siding', 7); EAVET = Skin((166, 96, 62), 'timber'); PAVE = Skin((172, 168, 158), 'masonry')


def cedar_hedge(B, a0, a1, b, h=2.75, step=.66):
    """A wall of narrow cedars that grew into each other, each a cone of leaves; a few are missing or shorter."""
    for i in range(int((a1 - a0) / step)):
        if B.rng.random() < .03: continue
        a = a0 + step * (i + .5); y = level_at(B, a, b); k = h * (.82 + .26 * B.rng.random()); r = .46 + .1 * B.rng.random(); ph = B.rng.random() * 6; m = 6
        c = Skin((52 + 14 * B.rng.random(), 76 + 18 * B.rng.random(), 40 + 8 * B.rng.random()), 'leaf'); u = ph + np.arange(m + 1) * 2 * math.pi / m
        R = [(r * .75, -.05), (r, k * .3), (r * .62, k * .72)]; at = lambda q, x, yy: (a + q * math.cos(x), y + yy, b + q * math.sin(x)); mid = np.array([a, y + k * .25, b]); nn = lambda q: np.array([(np.array(x) - mid) / np.linalg.norm(np.array(x) - mid) for x in q])
        for v in range(m):
            for l in range(2):
                q = [at(R[l][0], u[v + 1], R[l][1]), at(R[l][0], u[v], R[l][1]), at(R[l + 1][0], u[v], R[l + 1][1]), at(R[l + 1][0], u[v + 1], R[l + 1][1])]; B.face(q, c, n=nn(q), where='near', tone=[.55 + .27 * l] * 2 + [.82 + .2 * l] * 2, plain=True)
            q = [at(R[2][0], u[v + 1], R[2][1]), at(R[2][0], u[v], R[2][1]), (a, y + k, b)]; B.face(q, c, n=nn(q), where='near', tone=[1.02, 1.02, 1.12], plain=True)


def terrace_row(B, w, d, front, back, gardens):
    """Houses in a row: two floors of big pale stone blocks, a dark shade roof over the garden doors, a set-back top floor of glass under stepped flat roofs with timber undersides."""
    P = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]; Y, Y1, Y2 = .3, 3.4, 6.5; n = max(2, round(w / 5.8)); k = w / n
    for p, q in edges(P):
        W = Wall(B, p, q, -1.7, Y2 + .12, BLOCK); L = W.L; long = abs(W.n[1]) > .5
        for i in range(n if long else 2):
            u = L / (n if long else 2); a = u * i; f = (lambda s: a + s * u) if i % 2 == 0 else (lambda s: a + u - s * u); m1, m2 = f(.36), f(.82)
            if long:
                g = level(W, m1); W.hole(m1 - 1.25, m1 + 1.25, Y, Y + 2.45, far=Skin((44, 50, 54), 'glass'), lamp=(la := lamp(B))); W.reveal(m1 - 1.25, m1 + 1.25, Y, Y + 2.45, .25, BLOCK, 'lrtb'); W.quad(m1 - 1.25, m1 + 1.25, Y, Y + 2.45, -.25, MF)
                for s in (-1.17, .04): W.pane(m1 + s, m1 + s + 1.13, Y + .1, Y + 2.36, -.22, (150, 158, 156) if B.rng.random() < .3 else (44, 50, 54), la)
                B.entry(W, m1, Y, g, 1.6, main=False)
                if Y - g > .1: steps(W, m1 - .9, m1 + .9, g, Y, tread=.32, landing=.9, rails=False)
                window(W, m2 - .55, m2 + .55, Y + .7, Y + 2.4, cols=1, frame=MF, depth=.16, reveal=BLOCK)
                W.block(a + .12, a + u - .12, 2.98, 3.14, 0, 1.05, MF, 'flrtb')
            window(W, m1 - 1.2, m1 + 1.2, Y1 + .65, Y1 + 2.45, cols=3 if long else 2, frame=MF, depth=.16, reveal=BLOCK, stain='auto' if i % 2 else None)
            if long: window(W, m2 - .5, m2 + .5, Y1 + .65, Y1 + 2.45, cols=1, frame=MF, depth=.16, reveal=BLOCK)
            if i and long: pipe(W, a, .2, Y2 - .2, MF) if i % 2 == 0 else None
        W.block(0, L, Y2 + .02, Y2 + .14, -.28, .05, MF, 'ft'); W.done()
    B.sheet(Polygon(P).buffer(-.02, join_style=2), Y2 - .15, PAVE); e = .14
    r = [(-w / 2 + e, -d / 2 + e), (w / 2 - e, -d / 2 + e), (w / 2 - e, d / 2 - e), (-w / 2 + e, d / 2 - e)]; rail(B, (r + r[:1])[::-1], Y2 + .13, h=.95, kind='clear', skin=MF)
    x0, x1, z0, z1 = -w / 2 + 1.5, w / 2 - 1.5, -d / 2 + back, d / 2 - front
    for p, q in edges(sbox(x0, z0, x1, z1)):
        W = Wall(B, p, q, Y2 - .2, 9.15, CHAR if abs(W_n(p, q)[1]) > .5 else BLOCK); m = max(1, round(W.L / 5.4)) if W.L > 5 else 0
        for i in range(m): c = W.L / m * (i + .5); window(W, c - 1.7, c + 1.7, Y2 - .1, Y2 + 2.25, cols=[1.2, 1, 1.2], frame=MF, flat=True, depth=.1)
        W.done()
    u = (x1 - x0) / n
    for i in range(n):
        h = 9.15 + (.6 if i % 2 else 0); q = sbox(x0 + u * i, z0, x0 + u * (i + 1), z1)
        if i % 2:
            for s, v in edges(q): W = Wall(B, s, v, 9.15, h, CHAR); W.n[1] ** 2 > .5 and W.L > 2 and lite(W, .5, W.L - .5, 9.42, h - .06, 3); W.done()
        eave(B, q, h, out=1.15 if i % 2 else .95, thick=.2, skin=MF, soffit=EAVET, top=Skin((198, 196, 188), 'roof'), cell=6, mottle=.12); vents(B, spread(B, q, 2, 1.), h + .2)
    for s in gardens:                                              # paved yards behind black fences and cedars
        b = s * (d / 2 + 3.9)
        for i in range(n):
            a = -w / 2 + k * i; c = a + k * (.36 if (i % 2 == 0) == (s < 0) else .64)
            for q0, q1 in (((a + .1, b), (c - .6, b)), ((c + .6, b), (a + k - .1, b))):
                if abs(q1[0] - q0[0]) > .5: gy = min(level_at(B, *q0), level_at(B, *q1)); rail(B, [q0, q1][::s], gy, h=1.05, kind='picket', skin=MF, gap=.17); B.fence(q0, q1, .12, 1.05)
        cedar_hedge(B, -w / 2 + 1, w / 2 - 1, b + s * .75)
    B.solid(ring(Polygon(P).buffer(.05, join_style=2)))


def level_at(B, a, b): return float(B.ground(np.array([a]), np.array([b]))[0])


def W_n(p, q): t = np.subtract(q, p) / math.dist(p, q); return -t[1], t[0]


def low_east(make):
    B = make('bfLowE'); terrace_row(B, 24., 18.4, 2.4, 2.4, ()); return B


def low_south(make):
    B = make('bfLowS'); terrace_row(B, 36.6, 11.2, 2.6, .9, (1,)); return B


def community(make):
    """Two white roofs that rise towards the plaza on timber, glass below them, a hall with metal siding behind."""
    B = make('bfCommunity'); V = Skin((204, 207, 206), 'siding', 3); GF = Skin((122, 134, 138), 'metal'); RW = Skin((226, 226, 222), 'roof')
    parts = [([(-23.6, -2.8), (-3.6, -7.8), (1.6, 13.6), (-23.6, 17.4)], V, (6.6, 8.6), 'hall'), ([(-3.4, -7.9), (7.6, -10.2), (18., -7.6), (16.8, 11.8), (1.7, 13.4)], V, (6.0, 8.4), 'mid'), ([(-2.2, -25.4), (11., -17.8), (7.4, -10.3), (-3.5, -8.)], GF, (6.4, 9.2), 'front')]
    allp = unary_union([Polygon(p).buffer(.5, join_style=2) for p, *_ in parts]).buffer(-.4, join_style=2)
    for poly, skin, (lo, hi), kind in parts:
        P = Polygon(poly); b0 = min(q[1] for q in poly); b1 = max(q[1] for q in poly); yy = lambda a, b, lo=lo, hi=hi, b0=b0, b1=b1: hi + (lo - hi) * (np.asarray(b, float) - b0) / (b1 - b0)
        rest = unary_union([Polygon(q).buffer(.3) for q, *_ in parts if q is not poly])
        for p, q in edges(poly):
            mid = Point((p[0] + q[0]) / 2, (p[1] + q[1]) / 2); y0_, y1_ = float(yy(*p)), float(yy(*q)); L = math.dist(p, q)
            W = Wall(B, p, q, -1.7, min(y0_, y1_), skin); inside = rest.contains(mid)
            if not inside:
                north = W.n[1] < -.4 or kind == 'mid' and W.n[0] > .6
                if kind != 'hall' and (north or kind == 'front') or kind == 'hall' and north:
                    z = max(1, round(L / 2.6)); s = L / z
                    for i in range(z):
                        for lo_, hi_ in ((.12, 2.7), (2.85, min(y0_, y1_) - .15)): W.pane(s * i + .09, s * (i + 1) - .09, lo_, hi_, .03, (58, 68, 72), (False, 2) if (i + int(L)) % 3 else (True, 2))
                        W.block(s * i - .05 if i else 0, s * i + .05, 0, min(y0_, y1_), 0, .14, GF, 'flr'); W.lay(s * i + .09, s * (i + 1) - .09, .12, min(y0_, y1_) - .15, Skin((58, 68, 72), 'glass'), (False, 2))
                    W.paint(0, L, 0, min(y0_, y1_), GF)
                    if L > 8: s = L * .5; W.quad(s - .95, s + .95, .02, 2.3, .06, MF); W.pane(s - .85, s - .04, .12, 2.2, .085, (66, 76, 80), (False, 2)); W.pane(s + .04, s + .85, .12, 2.2, .085, (66, 76, 80), (False, 2)); W.block(s - 1.6, s + 1.6, 2.4, 2.55, 0, 1.4, COREN, 'flrtb')
                else:
                    z = max(1, round(L / 6)); s = L / z
                    for i in range(z): m = s * (i + .5); window(W, m - 1.5, m + 1.5, 3.4 if i % 2 else .8, 4.9 if i % 2 else 2.9, cols=3, frame=MF, depth=.14, lit='office')
                    pipe(W, .4, 0, min(y0_, y1_) - .1)
                    if L > 15: door(W, L * .3, L * .3 + 1.1, .1, 2.2, Skin((104, 110, 114), 'metal'), frame=MF, light=False)
            W.done()
            top = max(y0_, y1_); f = [(p[0], min(y0_, y1_), p[1]), (q[0], min(y0_, y1_), q[1])] + ([(q[0], y1_, q[1])] if y1_ > y0_ else [(p[0], y0_, p[1])])
            if abs(y1_ - y0_) > .02: B.face(f, skin)
        o = P.buffer(1.7 if kind != 'hall' else .8, join_style=2)
        if kind == 'mid': o = unary_union([o, Polygon([(16., -7.6), (21.2, -8.6), (20.2, 13.4), (15., 13.4)])]).simplify(.05)
        B.sheet(o, lambda a, b: yy(a, b) + .42, RW, cell=9, mottle=.09, where='near'); B.sheet(o, lambda a, b: yy(a, b) + .42, RW, where='far'); B.sheet(o.difference(P.buffer(-.02)), lambda a, b: yy(a, b), WOOD, up=False)
        for p, q in edges(o): B.face([(p[0], float(yy(*p)), p[1]), (q[0], float(yy(*q)), q[1]), (q[0], float(yy(*q)) + .44, q[1]), (p[0], float(yy(*p)) + .44, p[1])], SLABW)
        for p, q in edges(P):
            L = math.dist(p, q); t = np.subtract(q, p) / L; n = np.array([-t[1], t[0]])
            if n[1] < -.3 and kind != 'hall':
                for s in np.arange(.8, L, 1.9): u = np.array(p) + t * s; v = u + n * 1.6; B.beam((u[0], float(yy(*u)) - .16, u[1]), (v[0], float(yy(*v)) - .1, v[1]), .14, .3, WOOD, skip='e')
    for i in range(6):                                             # the row of steel posts under the edge of the roof, with a laminated beam at each
        t = (i + .15) / 5.3; a, b = 20.6 - t, -8. + 20.9 * t; g = lev(B, a, b); h = float(8.4 + (6. - 8.4) * (b + 10.2) / 23.6); B.post(a, b, g - .3, h - .1, .2, RIB, sides=8, where='both', top=False); B.beam((17.4 - t, h - .2, b), (a + .5, h - .2, b), .2, .42, WOOD, skip='e')
    for a, b in ((-3.6, -26.3), (12.3, -19.2)): g = lev(B, a, b); B.post(a, b, g - .3, 4.4, .42, BLACK, sides=8, where='both', top=False); B.post(a, b, 4.4, 9.2, .36, SLABW, sides=8, where='both', top=False)
    # timber benches in front
    for x, z, r in ((-10., -12.5, .1), (-6.5, -16.5, -.3), (15, -14, .4)): g = lev(B, x, z); B.beam((x - 2.2, g + .24, z - r * 2), (x + 2.2, g + .24, z + r * 2), .7, .5, COREN, skip='b')
    for a, b in ((-18, 12), (-10, 8), (-14, 3)): unit(B, a, b, 7.6)
    B.solid(ring(allp.simplify(.05))); return B
