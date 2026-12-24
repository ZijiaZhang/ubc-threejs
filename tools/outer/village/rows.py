"""The simple houses of the village: small blocks, rows, the manor, the shell-shaped house, the chapel."""
from facade import *
from mixed import bushes, planter

CHARC = Skin((60, 60, 64), 'metal'); ROOF = Skin((150, 146, 138), 'roof'); WHITEF = Skin((230, 230, 224), 'plaster'); DARKE = Skin((62, 62, 64), 'metal')


def flat(B, p, y, out, thick, edge, soffit, boxes=(), n=6, roof=ROOF, parapet=0.):
    """A flat roof: a thin slab over the walls, or a parapet; plant rooms, vents."""
    if parapet: flat_roof(B, p, y - .1, roof, parapet=parapet, cope=edge, mottle=.16, cell=6); h = y - .1
    else: eave(B, p, y, out=out, thick=thick, skin=edge, soffit=soffit, top=roof, cell=6, mottle=.16); h = y + thick
    for b in boxes: plant(B, *b[:4], h, b[4], b[5] if len(b) > 5 else Skin((176, 174, 168), 'siding', 7), louvres=len(b) < 7)
    s = [w for w in spread(B, p, n, 1.) if all(not (x[0] - .8 < w[0] < x[1] + .8 and x[2] - .8 < w[1] < x[3] + .8) for x in boxes)]
    if s: unit(B, *s[0], h); vents(B, s[1:], h)


def simple(make, id, poly, specs, st, top, roof, plain=None, extra=None, inset=.0, grow=.05):
    B = make(id); p = Polygon(poly)
    if inset: p = p.buffer(-inset, join_style=2)
    B.bays = shellwalls(B, p, specs, st, top, plain=plain); roof(B, p)
    if extra: extra(B)
    B.solid(ring(p.buffer(grow, join_style=2))); return B


def side(n, s, e, w, *more):
    """specs by the side a wall looks to: north (-b), south, east (+a), west."""
    def f(a, b, na, nb, L):
        q = n if nb < -.5 else s if nb > .5 else e if na > 0 else w
        return q(a, b, L) if callable(q) else q if L > 3.4 else '1' if L > 2.2 and '1' in more else '.'
    return f


# ---------------------------------------------------------------- blocks on Allison Rd
def allk(make):
    R = Skin((150, 78, 62), 'brick'); st = style(skin=R, nf=4, y0=.2, fh=3., frame=WHITEF, sill=Skin((196, 188, 174), 'plaster'), rail='picket', railskin=BLACK, slab=Skin((190, 184, 172)), depth=1.6, gap=.2, bands=((3.1, 3.3, Skin((188, 178, 164), 'plaster')),), canopy=DARKE, base=(Skin((224, 224, 218), 'siding', 0), 2.72), pipes=3)
    P = [(-11.7, -11.4), (11.7, -11.4), (11.7, 11.4), (-11.7, 11.4)]
    return simple(make, 'allK', P, side('wwBBw', 'wBBww', 'wBBw', 'wBDBw'), st, 12.25, lambda B, p: flat(B, p, 12.25, .9, .28, DARKE, Skin((168, 160, 148), 'plaster'), [(-2.5, 2.8, -2.2, 1.6, 1.5)]))


PBRICK = Skin((230, 201, 160), 'brick'); GPAN = Skin((168, 169, 164), 'siding', 7); TRIMG = Skin((96, 103, 109), 'metal'); ROCK = Skin((186, 176, 158), 'shingle', 4); CAST = Skin((206, 198, 182), 'plaster')


def pavilion(W, s0, s1, st, top, out=.55, field=2.7):
    """A bay in grey panels between dark posts: a field of pale brick over three floors, tall white windows at its sides, four windows under the roof."""
    B = W.B; y = lambda f: st.y0 + st.fh * f
    for V in project(W, s0, s1, out, st.foot, top, GPAN):
        V.paint(0, V.L, -9, y(0) + .75, ROCK)
        if V.side: V.done(); continue
        L = V.L; m = L / 2; a, b = m - field / 2, m + field / 2; V.paint(a, b, y(0) + .75, y(3) - .25, PBRICK)
        for f in range(3):
            for u, v in ((.36, a - .24), (b + .24, L - .36)):
                window(V, u, v, y(f) + (.95 if f == 0 else .55), y(f) + 2.42, cols=1 if v - u < 1.35 else 2, rows=2, split=.27, frame=WHITE, depth=.12, sill=CAST if f == 0 else None, reveal=TRIMG)
            window(V, m - .55, m + .55, y(f) + .95, y(f) + 2.35, cols=1, frame=WHITE, depth=.12, sill=CAST, stain='auto' if B.rng.random() < .5 else None) if f % 2 == 0 or field > 3 else None
        w = (L - .9) / 4
        for i in range(4): window(V, .45 + w * i + .11, .45 + w * i + w - .11, y(3) + .25, y(3) + 2.45, cols=1, rows=2, split=.26, frame=WHITE, depth=.1, reveal=TRIMG)
        for x in (.0, L - .26): V.block(x, x + .26, y(0) + .75, top, 0, .07, TRIMG, 'flr')
        for x in (a - .1, b): V.block(x, x + .1, y(0) + .75, y(3) - .25, 0, .04, TRIMG, 'flr')
        for f in (1, 2, 3): V.block(.26, a - .1, y(f) - .27, y(f) - .05, 0, .06, TRIMG, 'ftb'); V.block(b + .1, L - .26, y(f) - .27, y(f) - .05, 0, .06, TRIMG, 'ftb')
        V.block(0, L, y(3) - .25, y(3) + .02, 0, .09, TRIMG, 'ftb'); V.block(0, L, y(0) + .68, y(0) + .8, 0, .06, CAST, 'ftb'); V.done()
    p = [tuple(W.p0 + W.t * q + W.n * d) for q, d in ((s0, -.6), (s1, -.6), (s1, out), (s0, out))]; return Polygon(p)


def allt(make):
    st = style(skin=GPAN, nf=4, y0=.35, fh=3., frame=WHITE, sill=CAST, top=None, base=(ROCK, .75), rail='clear', railskin=BLACK, slab=Skin((196, 195, 190)), depth=1.7, gap=.2, canopy=DARKE, foot=-1.6)
    P = [(-16., -15.4), (-5.8, -15.4), (-5.8, -10.4), (1.7, -10.4), (1.7, -14.5), (13.9, -14.5), (13.9, 15.5), (-16., 15.5)]; top = 12.1; B = make('allT'); p = Polygon(P); roofs = []
    SOF = Skin((158, 156, 148), 'plaster'); ROOFD = Skin((92, 90, 88), 'roof')
    for u, v in edges(P):
        W = Wall(B, u, v, st.foot, top, GPAN); m = ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2); n = W.n; L = W.L; y = lambda f: st.y0 + st.fh * f
        W.paint(0, L, -9, y(0) + .75, ROCK)
        def loggias(a, b, door=False):                               # balconies one over the other between two bays, a door and a window behind each
            c = (a + b) / 2
            for f in range(4):
                if f == 0 and door: entrance(W, c, 2.8, st, level(W, c), y(0)); continue
                w = min(1.5, (b - a - .5) * .44); q = 1 if f % 2 else -1; x = c + q * (w / 2 + .1); g = y(f) + .05
                window(W, x - w / 2, x + w / 2, g, y(f) + 2.4, cols=2, rows=2, split=.2, frame=WHITE, depth=.12, reveal=TRIMG); window(W, c - q * (w + .1) - .0 if q > 0 else c + .1, c - .1 if q > 0 else c + w + .1, y(f) + .5, y(f) + 2.4, cols=1, rows=2, split=.26, frame=WHITE, depth=.12, reveal=TRIMG)
                if f: balcony(W, a + .12, b - .12, y(f), st.depth, slab=st.slab, thick=.28, kind='clear', skin=BLACK)
            for x in (a + .02, b - .2): W.block(x, x + .18, y(1), top, 0, .06, TRIMG, 'flr')
        if n[0] < -.5 and m[0] < -10 or n[1] > .5:                         # Allison Rd and Toronto Rd: bays and balconies in turn
            west = n[0] < -.5; k = L / 5; w = k * 1.12; g = (L - 3 * w) / 2
            for i in range(3): roofs.append(pavilion(W, i * (w + g), i * (w + g) + w, st, top))
            loggias(w, w + g, door=west); loggias(2 * w + g, 2 * w + 2 * g, door=not west)
        elif n[0] > .5 and m[0] > 10: W.paint(L * .30, L * .70, y(0) + .75, y(3) - .15, PBRICK); facade(W, 'wwBwwBww', but(st, base=None, depth=1.5))
        elif L > 8: W.paint(1.2, L - 1.2, y(0) + .75, y(3) - .15, PBRICK); facade(W, 'Bww' if m[0] > 0 else 'wwB', but(st, base=None, depth=1.4))
        else: facade(W, 'ww' if L > 6 else 'w', but(st, base=None))
        W.block(0, L, top - .3, top, 0, .05, TRIMG, 'fb'); W.done()
    flat(B, p, top, 1.2, .24, DARKE, SOF, [(-3.4, 1.8, -2.8, 2.4, 1.9)], 8, roof=ROOFD)
    high = unary_union([r.buffer(1.35, join_style=2) for r in roofs])                 # the bays carry a second roof a hand above the first
    for r in ([high] if high.geom_type == 'Polygon' else high.geoms): eave(B, r, top + .35, out=.001, thick=.22, skin=DARKE, soffit=SOF, top=ROOFD, far=True); B.sheet(r, top + .35, SOF, up=False)
    for a in (3.2, 5.6): cube(B, a + .35, 17.4, .9)
    # a hedge as high as a man closes the gardens towards both streets, open at the doors
    clipped(B, -18.7, 2.7, 19.3, 1.75, 1.1); clipped(B, 6.9, 14.2, 19.3, 1.7, 1.1); clipped(B, -3.7, 19.85, -19.25, 1.75, 1.1, cross=True); clipped(B, -13.6, -8.2, -19.25, 1.7, 1.1, cross=True)
    B.solid(ring(p.buffer(.05, join_style=2))); return B


def cube(B, a, b, w=.95, h=None):
    """A clipped box cube beside a door: straight sides, edges a little round, light tips on top."""
    g = level_at(B, a, b) - .04; h = h or w * .95; e = w / 2; r = .09; c = Skin((62 + 8 * B.rng.random(), 86 + 8 * B.rng.random(), 44), 'leaf')
    F = lambda p, n, t: B.face(p, c, n=np.array([np.asarray(v, float) / np.linalg.norm(v) for v in n]), where='near', tone=t, plain=True); q = [(-e, e), (e, e), (e, -e), (-e, -e)]; d = .7071
    for i in range(4):
        u, v = q[i], q[(i + 1) % 4]; n = np.array([(v[1] - u[1]), 0, -(v[0] - u[0])], float) / w * -1; n = -n if n[0] * (u[0] + v[0]) + n[2] * (u[1] + v[1]) < 0 else n; k = (e - r) / e; cu, cv = np.array([u[0], 0, u[1]]) / e, np.array([v[0], 0, v[1]]) / e
        nu, nv = n * .8 + cu * .35, n * .8 + cv * .35; P = lambda z, y, f=1.: (a + z[0] * f, y, b + z[1] * f)
        F([P(u, g), P(v, g), P(v, g + h - r), P(u, g + h - r)], [nu, nv, nv, nu], [.55, .55, .95, .95])
        F([P(u, g + h - r), P(v, g + h - r), P(v, g + h, k), P(u, g + h, k)], [n * .6 + [0, .6, 0], n * .6 + [0, .6, 0], n * .2 + [0, .95, 0], n * .2 + [0, .95, 0]], [.98, .98, 1.1, 1.1])
    F([(a + x * (e - r) / e, g + h, b + z * (e - r) / e) for x, z in q], [[0, 1, 0]] * 4, [1.08, 1.12, 1.06, 1.1])


def clipped(B, a0, a1, b, h=1., d=.8, cross=False):
    """A long clipped hedge along a (cross: along b, at a = b): upright sides, a flat top with rounded edges, a little uneven. It follows the ground."""
    n = max(1, round((a1 - a0) / 2.2)); X = np.linspace(a0, a1, n + 1); r = .1; e = d / 2; c = Skin((64 + 8 * B.rng.random(), 77 + 8 * B.rng.random(), 40), 'leaf')
    prof = [(e, -.1), (e, h - r), (e - r, h), (r - e, h), (-e, h - r), (-e, -.1)]; nrm = [(1, .05), (1, .35), (.3, 1), (-.3, 1), (-1, .35), (-1, .05)]; ton = [.5, .95, 1.1, 1.1, .95, .5]
    G = [level_at(B, *((b, x) if cross else (x, b))) for x in X]; J = [.05 * (B.rng.random() - .5) for x in X]; at = lambda i, k: (X[i], G[i] + prof[k][1] + (J[i] if k in (1, 2, 3, 4) else 0), b + prof[k][0] + J[i] * (1 if prof[k][0] > 0 else -1))
    N = [np.array([0, v, u]) / math.hypot(u, v) for u, v in nrm]; turn = lambda q: [(v[2], v[1], v[0]) for v in q][::-1]
    def F(q, m, t, w='near'):
        if cross: q, m, t = turn(q), turn(m), t[::-1] if isinstance(t, list) else t          # the other way round, or the mirrored faces look inwards
        B.face(q, c, n=np.array(m, float), where=w, tone=t, plain=True)
    for i in range(n):
        for k in range(5): F([at(i, k), at(i + 1, k), at(i + 1, k + 1), at(i, k + 1)], [N[k], N[k], N[k + 1], N[k + 1]], [ton[k]] * 2 + [ton[k + 1]] * 2)
    for i, s in ((0, -1), (n, 1)): q = [at(i, k) for k in range(6)]; F(q[::-1] if s > 0 else q, [[s, .1, 0]] * 6, ton)
    B.fence(*[(b, v) if cross else (v, b) for v in (a0 + e, a1 - e)], e, h)
    for s in (1, -1): q = [(a0, G[0], b + s * e), (a1, G[-1], b + s * e), (a1, G[-1] + h, b + s * e), (a0, G[0] + h, b + s * e)]; F(q if s > 0 else q[::-1], [[0, 0, s]] * 4, [.6, .6, 1, 1], 'far')
    q = [(a0, G[0] + h, b + e), (a1, G[-1] + h, b + e), (a1, G[-1] + h, b - e), (a0, G[0] + h, b - e)]; F(q, [[0, 1, 0]] * 4, 1.05, 'far')


def level_at(B, a, b): return float(B.ground(np.array([a]), np.array([b]))[0])


# ---------------------------------------------------------------- rows on Kings Rd
YEL = Skin((212, 166, 104), 'brick'); GSID = Skin((170, 178, 182), 'siding', 0); DGREY = Skin((112, 116, 118), 'siding', 7); RBR = Skin((166, 94, 76), 'brick'); WG = Skin((234, 234, 230), 'plaster')


LAPG = Skin((172, 176, 174), 'siding', 1); GRP = Skin((160, 162, 158), 'siding', 7); STEELD = Skin((74, 72, 70), 'metal'); SLABG = Skin((198, 198, 192), 'plaster'); LEAFD = Skin((52, 54, 60), 'plaster', dirt=.4)


def stair_doors(W, m, g, y, brick, lead=2.55, fh=1.7):
    """Two dark doors side by side at the head of an outside stair, a steel roof on brackets over both, a small light above each."""
    B = W.B
    for k in (-1, 1):
        door(W, m + k * .72 - .5, m + k * .72 + .5, y + .02, y + 2.14, LEAFD, frame=STEELD, light=False, style='long', depth=.16)
        window(W, m + k * .72 - .48, m + k * .72 + .48, y + 2.68, y + 3.45, cols=1, frame=WG, depth=.12, sill=CAST)
        sconce(W, m + k * 1.42, y + 1.75, power=.2 if k > 0 else .0)
    canopy(W, m - 1.75, m + 1.75, y + 2.36, out=1.2, skin=STEELD, thick=.1, rods=False)
    for k in (-1.45, -.5, .5, 1.45): W.block(m + k - .035, m + k + .035, y + 2.24, y + 2.36, 0, 1.1, STEELD, 'flrb')
    steps(W, m - lead / 2, m + lead / 2, g, y, tread=.28, skin=Skin((172, 168, 158), 'plaster'), landing=1.25, rail_skin=STEELD); B.entry(W, m, y, g, lead)


def kings_n1(make):
    """Three floors: bays of pale brick on a foot of split blocks, each with a stair up to two doors, and between them deep balconies."""
    B = make('kingsN1'); a0, a1, b0, b1 = -21.4, 21.3, -7.6, 7.7; top = 9.05; F1, F2, F3 = .12, 3.0, 5.95; REC = 1.35
    bal, brk = 4.45, ((a1 - a0) - 4 * 4.45) / 3; x = a0; P = [(a0, b0), (a1, b0)]; front = []                     # the outline steps back at the balconies
    for i in range(7): w = brk if i % 2 else bal; front.append((x, x + w, i % 2 == 1)); x += w
    for u, v, out in front[::-1]: d = b1 if out else b1 - REC; P += [(v, d), (u, d)]
    for p, q in edges(P):
        L = math.dist(p, q); W = Wall(B, p, q, -1.7, top, LAPG); n = W.n; mb = (p[1] + q[1]) / 2; street = n[1] > .5
        if not street and L < 2: W.paint(0, L, -9, F2 - .42, ROCK); W.paint(0, L, F2 - .42, F3 + .12, PBRICK); W.done(); continue
        if street and mb > b1 - .1:                                                  # a brick bay
            W.paint(0, L, -9, F2 - .55, ROCK); W.paint(0, L, F2 - .55, F3 + .2, PBRICK); W.paint(0, L, F3 + .2, top, GRP); W.block(0, L, F2 - .62, F2 - .40, 0, .05, CAST, 'ftb'); m = L / 2
            for c in (1.42, L - 1.42):
                window(W, c - .92, c + .92, F1 + .62, F1 + 2.12, cols=2, frame=WG, depth=.14, sill=CAST, head=CAST, stain='auto' if B.rng.random() < .5 else None)
                window(W, c - .92, c + .92, F2 + .5, F2 + 2.42, cols=2, rows=2, split=.26, frame=WG, depth=.14, sill=CAST, stain='auto' if B.rng.random() < .5 else None)
            g = level(W, m); stair_doors(W, m, g, g + 1.42, PBRICK)
            for c in (L * .27, L * .73):                                             # two groups of three under the roof
                for k in (-1, 0, 1): window(W, c + k * 1.02 - .46, c + k * 1.02 + .46, F3 + .42, F3 + 2.55, cols=1, frame=WG, depth=.1, rows=2 if k else 1, split=.74)
            W.block(0, L, F3 + .1, F3 + .24, 0, .06, SLABG, 'ftb')
            for x_ in (0, L / 2 - .06, L - .12): W.quad(x_, x_ + .12, F3 + .24, top, .02, GRP.tone(.86))
            pipe(W, L - .25, level(W, L), top - .1, Skin((186, 184, 176), 'metal'), w=.08)
        elif street:                                                                 # the balconies between two bays
            W.paint(0, L, -9, F2 - .3, ROCK); m = L / 2
            window(W, .42, 2.5, F1 + .6, F1 + 2.2, cols=2, frame=WG, depth=.12, sill=CAST); door(W, L - 1.45, L - .45, F1, F1 + 2.12, Skin((226, 226, 220), 'plaster', dirt=.5), frame=WG, style='half'); g = level(W, L - 1)
            for f, Y in ((1, F2), (2, F3)):
                window(W, .4, 1.45, Y + .25, Y + 2.42, cols=1, rows=2, split=.26, frame=WG, depth=.1); window(W, 1.62, 2.67, Y + .25, Y + 2.42, cols=1, rows=2, split=.26, frame=WG, depth=.1); window(W, L - 1.45, L - .45, Y + .04, Y + 2.42, cols=1, rows=2, split=.2, frame=WG, depth=.1)
                e = .01; balcony(W, e, L - e, Y, REC + .62, slab=SLABG, thick=.34, kind='clear', skin=BLACK, sides=''); r = lambda s, d: tuple(W.p0 + W.t * s + W.n * d)
                for s_ in (e + .05, L - e - .05): rail(B, [r(s_, REC), r(s_, REC + .56)] if s_ < 1 else [r(s_, REC + .56), r(s_, REC)], Y, kind='clear', skin=BLACK)
                for s_, k in ((e, 'l'), (L - e, 'r')): W.block(s_, s_ + .001, Y - .34, Y, REC, REC + .62, SLABG, k) if k == 'l' else W.block(s_ - .001, s_, Y - .34, Y, REC, REC + .62, SLABG, k)
                B.box(*sorted((r(m, .1)[0] - .03, r(m, .1)[0] + .03)), Y, Y + 1.75, min(r(m, .1)[1], r(m, 1.2)[1]), max(r(m, .1)[1], r(m, 1.2)[1]), Skin((176, 186, 184), 'metal', dirt=.3), skip='b', where='near') if f == 1 and B.rng.random() < .7 else None
        elif n[1] < -.5: W.paint(0, L, -9, .55, ROCK); W.paint(0, L, F3 - .1, top, GRP); facade(W, 'wwB|ww', style(skin=PBRICK, nf=3, y0=F1, fh=2.93, frame=WG, sill=CAST, rail='clear', railskin=BLACK, slab=SLABG, depth=1.5, gap=.22, pipes=4)) if False else back_row(W, F1, F2, F3)
        else:
            W.paint(0, L, -9, F2 - .55, ROCK); W.block(0, L, F2 - .62, F2 - .45, 0, .05, CAST, 'ftb')
            for m in (L * .22, L * .55, L * .83):
                for Y, h in ((F1 + .7, 1.3), (F2 + .8, 1.4), (F3 + 1.1, .85)): window(W, m - .45, m + .45, Y, Y + h, cols=1, frame=WG, depth=.1, trim=WG) if B.rng.random() < .8 else None
        W.done()
    EDGE = Skin((196, 198, 194), 'metal'); SOF = Skin((172, 166, 152), 'plaster'); p = sbox(a0, b0, a1, b1); flat(B, p, top, .85, .2, EDGE, SOF, [(-9, -6, -1.5, 1.4, .9), (7, 10.5, -1.6, 1.5, .9)], 8)
    for u, v, out in front:
        if out: eave(B, sbox(u, b1 - 4., v, b1), top + .31, out=1.05, thick=.22, skin=EDGE, soffit=SOF, top=ROOF); cube(B, (u + v) / 2 - 2.05, b1 + 1.1, .95); cube(B, (u + v) / 2 + 2.05, b1 + 1.1, .95); cube(B, (u + v) / 2 - 1.95, b1 + 2.4, .8); cube(B, (u + v) / 2 + 1.95, b1 + 2.4, .8)
    C = [(u + v) / 2 for u, v, out in front if out]; D = [v - .95 for u, v, out in front if not out]                  # clipped hedges before the garden flats, open at the stairs and at the garden doors
    cut = sorted([(c - 2.6, c + 2.6) for c in C] + [(x - .75, x + .75) for x in D]); x = a0 + .3
    for u, v in cut + [(a1 - .3, a1)]:
        if u - x > 1.5: clipped(B, x, u, b1 + 2.7, 1. + .15 * B.rng.random())
        x = max(x, v)
    B.solid(ring(p.buffer(.05, join_style=2))); return B


def back_row(W, F1, F2, F3):
    """The side to the lane: brick with a door and a small balcony for every flat."""
    B = W.B; W.items = [(0., W.L, W.y0, W.y1, PBRICK, None)]; W.rough = list(W.items); W.paint(0, W.L, -9, F2 - .55, ROCK); W.paint(0, W.L, F3 - .1, W.y1, LAPG); n = round(W.L / 6.1); k = W.L / n
    for i in range(n):
        m = k * (i + .5); q = 1 if i % 2 else -1
        door(W, m - q * 1.6 - .5, m - q * 1.6 + .5, F1, F1 + 2.1, Skin((88, 92, 94), 'metal'), frame=WG, style='slot'); window(W, m + q * .2 - .8, m + q * .2 + .8, F1 + .8, F1 + 2.1, cols=2, frame=WG, depth=.12, sill=CAST)
        for Y in (F2, F3):
            window(W, m - q * 1.45 - .9, m - q * 1.45 + .9, Y + .05, Y + 2.35, cols=2, frame=WG, depth=.1); window(W, m + q * 1.2 - .7, m + q * 1.2 + .7, Y + .95, Y + 2.35, cols=2, frame=WG, depth=.12, sill=CAST, stain='auto' if B.rng.random() < .4 else None)
            balcony(W, m - q * 1.45 - 1.5, m - q * 1.45 + 1.5, Y, 1.35, slab=SLABG, thick=.24, kind='clear', skin=BLACK)
        if i: pipe(W, k * i, level(W, k * i), W.y1 - .1, Skin((186, 184, 176), 'metal'), w=.08)
        sconce(W, m - q * .95, F1 + 1.8, power=.14)


def bays_row(make, id, a0, a1, b0, b1, n, brick, front, top, high):
    """Garden flats below, houses above reached by long stairs: brick bays standing out, grey siding set back between them."""
    B = make(id); L = a1 - a0; k = L / n; wide = k * .64; F = DGREY.tone(.92)
    P = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]; f0 = .15; f1 = f0 + 2.55; fh = 2.9; ym = top - 2.75
    st = style(skin=GSID, nf=2, y0=f1, fh=fh, frame=WG, depth=1.4, rail='clear', railskin=BLACK, slab=Skin((176, 174, 168)), rows=2, trim=None, canopy=DARKE, door=Skin((44, 46, 50), 'timber'))
    for p, q in edges(P):
        W = Wall(B, p, q, -1.8, top, GSID); s_front = W.n[1] * front > .5
        W.paint(0, W.L, -9, f1 - .25, DGREY)
        if not s_front and abs(W.n[1]) > .5:                                   # garden side
            for i in range(2 * n):
                m = k / 2 * (i + .5)
                for f in range(4 if high else 3): y = f0 + (2.55 if f else 0) + fh * max(0, f - 1); window(W, m - .95, m + .95, y + (.05 if (i + f) % 3 == 0 and f < 2 else .85), y + 2.25, cols=2, frame=WG, depth=.11, sill=None if (i + f) % 3 == 0 and f < 2 else CAST, stain='auto' if B.rng.random() < .4 else None) if y + 2.4 < top else None
                if i % 3 == 1: balcony(W, m - 1.6, m + 1.6, f1, 1.4, kind='clear', skin=BLACK, slab=st.slab)
        elif not s_front:
            for m in (W.L * .3, W.L * .7):
                for f in range(4 if high else 3): y = f0 + (2.55 if f else 0) + fh * max(0, f - 1); window(W, m - .5, m + .5, y + 1., y + 2.2, cols=1, frame=WG, depth=.09) if y + 2.4 < top else None
        else:
            for i in range(n):
                s = k * i; e = s + wide if i % 2 == 0 or True else s; c = s + (k - wide) / 2 if n < 3 else s
                a, b = c + .1, c + wide
                for V in project(W, a, b, .9, -1.8, ym if high else top, brick):
                    V.paint(0, V.L, -9, f1 - .25, F); m = V.L / 2
                    if V.side: V.done(); continue
                    # garden flat: doors and small windows under a lintel
                    q = V.L
                    for x, w, dr in ((q * .14, 1.5, 0), (q * .41, .92, 1), (q * .58, .92, 1), (q * .85, 1.5, 0)): (door(V, x - w / 2, x + w / 2, f0, f0 + 2.05, st.door, frame=F, light=False) if dr else window(V, x - w / 2, x + w / 2, f0 + .55, f0 + 2.05, cols=2, frame=WG, depth=.12))
                    V.block(0, q, f1 - .3, f1 - .08, 0, .1, st.slab, 'ftlrb')
                    for x in (q * .27, q * .73): window(V, x - q * .18, x + q * .18, f1 + .75, f1 + 2.35, cols=3, rows=2, split=.3, frame=WG, depth=.14, sill=CAST, head=CAST, stain='auto' if B.rng.random() < .5 else None)
                    if high:
                        for x in (q * .27, q * .73): window(V, x - q * .17, x + q * .17, f1 + fh + .06, f1 + fh + 2.25, cols=[1, 1, 1.2], frame=WG, depth=.3, reveal=brick)
                        balcony(V, q * .06, q * .94, f1 + fh, .95, kind='clear', skin=BLACK, slab=st.slab, thick=.24)
                        V.quad(0, q, ym - .16, ym, .03, st.slab)
                    else: window(V, m - q * .3, m + q * .3, f1 + fh + .55, f1 + fh + 2.2, cols=4, frame=WG, depth=.12, sill=st.slab); V.quad(0, q, f1 + fh - .1, f1 + fh + .06, .03, st.slab)
                    V.done()
                if high:                                                        # the top floor sits back on the bay: a row of tall windows
                    B.sheet(Polygon([(W.at(a, 0, 0)[0], W.at(a, 0, 0)[2]), (W.at(b, 0, 0)[0], W.at(b, 0, 0)[2]), (W.at(b, 0, .9)[0], W.at(b, 0, .9)[2]), (W.at(a, 0, .9)[0], W.at(a, 0, .9)[2])]), ym, st.slab)
                    for j in range(6 if wide > 5 else 4): m = 6 if wide > 5 else 4; x = a + (b - a) * (j + .5) / m; window(W, x - (b - a) / m * .36, x + (b - a) / m * .36, ym + .5, ym + 2.2, cols=1, rows=1, frame=WG, depth=.1)
                # between the bays: the stairs up to two doors, a steel roof over them, small windows above
                g0_, g1_ = b, k * (i + 1) + .1
                if g1_ - g0_ > 2.2 and g1_ < L + .2:
                    m = (g0_ + g1_) / 2; y = f1
                    for x in (m - .62, m + .62): door(W, x - .48, x + .48, y + .02, y + 2.1, st.door, frame=STEELD, light=False, style='long'); sconce(W, x + (.72 if x > m else -.72), y + 1.8, power=.0); window(W, x - .5, x + .5, y + fh + .95, y + fh + 2.1, cols=1, frame=WG, depth=.09); (window(W, x - .5, x + .5, ym + 1., ym + 2.1, cols=1, frame=WG, depth=.09) if high else None)
                    canopy(W, g0_ + .1, g1_ - .2, y + 2.45, out=1.25, skin=DARKE, thick=.12); [W.B.beam(W.at(x, y + 2.52, 1.1), W.at(x, y + 3.5, .02), .035, .035, STEELD, skip='e') for x in (g0_ + .3, g1_ - .4)]; B.lantern(W.at(m, y + 2.2, .8), .25); B.entry(W, m, y, level(W, m), 2.5)
                    g = level(W, m); steps(W, m - 1.25, m + 1.25, g, y, tread=.27, skin=CONCRETE, landing=1.35, rail_skin=BLACK)
                    if W.isfar: B.face([W.at(m - 1.25, g, 5.), W.at(m + 1.25, g, 5.), W.at(m + 1.25, y, 1.3), W.at(m - 1.25, y, 1.3)], CONCRETE, where='far')
        W.done()
    p = Polygon(P); q = Polygon([(a0, b0 - (.9 if front < 0 else 0)), (a1, b0 - (.9 if front < 0 else 0)), (a1, b1 + (.9 if front > 0 else 0)), (a0, b1 + (.9 if front > 0 else 0))])
    flat(B, p if high else q, top, 1.0 if high else .8, .3, DARKE, Skin((150, 148, 142), 'plaster'), [(a0 + L * .2, a0 + L * .2 + 2.4, -1.2, 1.4, .8), (a0 + L * .7, a0 + L * .7 + 2.4, -1.2, 1.4, .8)], 8)
    if not high: B.sheet(q.difference(p), top, Skin((150, 148, 142), 'plaster'), up=False, where='near')
    for i in range(n):                                                             # a low clipped hedge before the small windows of every garden flat
        s = a1 - k * i if front < 0 else a0 + k * i; t = -1 if front < 0 else 1; f = (b0 - 2.35) if front < 0 else (b1 + 2.35)
        for u, v in ((.35, wide * .30), (wide * .70, wide - .1)): clipped(B, *sorted((s + t * u, s + t * v)), f, .75, .7)
    B.solid(ring(q)); return B


def kings_s1(make): return bays_row(make, 'kingsS1', -21.8, 21.7, -4.0, 4.6, 5, RBR, -1, 11.55, True)
def kings_s2(make): return bays_row(make, 'kingsS2', -22.7, 22.7, -6.8, 2.6, 5, YEL, -1, 8.65, False)


# ---------------------------------------------------------------- two-floor rows
def row(make, id, poly, n, front, st, rects, pitch, skin, top=5.55, fascia=WHITE, more=None, flat_=None, over=.0):
    """n houses in a row. front(a, b, na, nb) says which walls have the doors."""
    B = make(id); p = Polygon(poly)
    for a, b in edges(p):
        W = Wall(B, a, b, -1.6, top, st.skin); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if st.top: W.paint(0, W.L, st.y0 + st.fh - .15, top, st.top[0])
        if st.base: W.paint(0, W.L, -9, st.y0 + st.base[1], st.base[0])
        for u, v, k in st.bands: W.quad(0, W.L, u, v, .03, k, where='near' if v - u < .16 else 'both')
        f = front(*m, *W.n)
        if f and W.L > 4: units(W, max(1, round(W.L / (sum(math.dist(*e) for e in edges(p) if front((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2, *Wall(B, *e, 0, 1, st.skin).n)) / n))), st, f)
        elif W.L > 2.4: facade(W, '1' if W.L < 4 else '1.|1' if W.L < 11 else 'wTw|w', but(st, base=None, top=None, bands=(), nf=2))
        W.done()
    if flat_: flat(B, p, top, *flat_)
    else: pitched(B, rects, pitch, top, skin, fascia=fascia, soffit=WHITEF, walls=p, thick=.18, gutter=Skin((206, 204, 198), 'metal'), old=.14)
    area = p.buffer(-.8)
    if not flat_:
        for a, b in spread(B, area, max(3, n), .6): h = top + pitch * roofdepth(rects, a, b); B.post(a, b, h - .2, h + .5, .13, GALV, sides=6) if B.rng.random() < .6 else B.box(a - .28, a + .28, h - .3, h + .75, b - .28, b + .28, Skin((150, 84, 66), 'brick'), skip='b', where='near')
    if more: more(B)
    B.solid(ring(p.buffer(.05, join_style=2))); return B


def roofdepth(rects, a, b): return max([min(a - r[0], r[2] - a, b - r[1], r[3] - b) for r in rects])


def units(W, n, st, kind):
    B = W.B; k = W.L / n; y = st.y0; pair = kind in ('canopy', 'shutter')
    for i in range(n):
        a = k * i; flip = (i % 2 == 0 and i + 1 < n) if pair else i % 2; X = lambda q: a + (k - q if flip else q); lo = lambda q, w: (X(q) - w / 2, X(q) + w / 2)
        c = [Skin((96, 52, 40), 'timber'), Skin((52, 68, 82), 'timber'), Skin((70, 84, 66), 'timber'), Skin((60, 56, 54), 'timber')][(i * 3 + B.seed) % 4] if st.door is None else st.door
        dx = .78 if pair else 1.15; m = X(dx)
        if pair:                                                      # two doors beside each other on one landing, one thin roof over both
            door(W, m - .47, m + .47, y + .02, y + 2.12, c, frame=st.frame, depth=.16, style='panel' if c.rgb.mean() > 200 else None); W.block(X(1.42) - .07, X(1.42) + .07, y + 1.68, y + 1.97, 0, .12, BLACK, 'flrtb'); porch_glass(W, X(1.42), y + 1.71, y + 1.92, .14)
            two = i % 2 == 0 and i + 1 < n; s0, s1 = (a + k - 1.65, a + k + 1.65) if two else (m - .85, m + .85); g = level(W, (s0 + s1) / 2)
            if two or i % 2 == 0: B.lantern(W.at((s0 + s1) / 2, y + 2.2, .8), .22); B.entry(W, (s0 + s1) / 2, y, g, s1 - s0)
            if two or i % 2 == 0: canopy(W, s0 - .35, s1 + .35, y + 2.42, 1.15, st.canopy, rods=False, thick=.13); (steps(W, s0, s1, g, y, tread=.29, skin=st.steps, landing=1.2, rail_skin=st.railskin, rails=y - g > .6) if y - g > .08 else None)
            if two and B.rng.random() < .7: planter(B, *(lambda q: (q[0] - .2, q[0] + .2, q[1] - .2, q[1] + .2))((W.p0 + W.t * (a + k) + W.n * .35)), .32, .4, y=y)
        else: stoop(W, m, but(st, door=c), level(W, X(1.1)), y, hood=True)
        w = min(2.2, k - 2.9); u = (k + dx + .9) / 2
        window(W, *lo(u, w), y + .75, y + 2.2, cols=[1, 1.4, 1], frame=st.frame, trim=st.trim, depth=st.win, sill=st.sill, stain='auto' if B.rng.random() < .4 else None)
        for q, w2 in ((dx + .25, 1.05), (u, min(1.7, w))):
            window(W, *lo(q, w2), y + st.fh + .85, y + st.fh + 2.2, cols=1 if w2 < 1.2 else 2, frame=st.frame, trim=st.trim, depth=st.win, sill=st.sill, stain='auto' if B.rng.random() < .4 else None)
            if kind == 'shutter' and w2 > 1.2:
                for d in (-1, 1): x = X(q) + d * (w2 / 2 + .3); W.block(x - .18, x + .18, y + st.fh + .8, y + st.fh + 2.25, 0, .05, WHITE, 'flr')
        if kind == 'canopy' and level(W, X(u)) + .1 < y - .75: window(W, *lo(u, 1.5), max(level(W, X(u)) + .1, y - 1.0), y - .32, cols=2, frame=st.frame, depth=.1)      # basement light
        if i % 2 == 0 and i: pipe(W, a, level(W, a), W.y1 - .1, Skin((196, 194, 186), 'metal'), w=.08)
        if not pair or i % 2: g = level(W, X(u)); q = W.p0 + W.t * X(u) + W.n * 1.3; bushes(B, q[0] - .65, q[0] + .65, q[1] - .6, q[1] + .6, g, .8 + .35 * B.rng.random())


def kings_n2(make):
    st = style(skin=Skin((196, 184, 164), 'siding', 6), top=(Skin((222, 218, 184), 'siding', 1), 1), nf=2, y0=.75, fh=2.75, frame=WHITE, trim=None, sill=WHITEF, canopy=Skin((226, 226, 230), 'plaster'), bands=((3.32, 3.44, WHITE),), door=Skin((232, 230, 224), 'plaster', dirt=.4), win=.08)
    return row(make, 'kingsN2', [(-15.5, -4.5), (15.5, -4.5), (15.5, 4.6), (-15.5, 4.6)], 6, lambda a, b, na, nb: 'shutter' if nb > .5 else '', st, [(-16.1, -5.1, 16.1, 5.2, 'gg')], .17, Skin((104, 100, 98), 'shingle', 2), top=5.75, fascia=Skin((198, 206, 214), 'metal'), more=lambda B: gable_ends(B, [(-16.1, -5.1, 16.1, 5.2, 'gg')], .17, 5.75, Skin((222, 218, 184), 'siding', 1), inset=.6))


def kings_l(make):
    st = style(skin=Skin((222, 214, 198), 'siding', 6), nf=2, y0=.75, fh=2.8, frame=WHITE, trim=Skin((150, 138, 120), 'plaster'), canopy=Skin((120, 98, 78), 'timber'), door=None, win=.07, bands=())
    P = [(-.6, -8.6), (10.1, -8.6), (10.1, 8.4), (-10.2, 8.4), (-10.2, .6), (-.6, .6)]; R = [(-1.2, -9.2, 10.7, 9.), (-10.8, .0, 10.7, 9.)]
    return row(make, 'kingsL', P, 4, lambda a, b, na, nb: 'hood' if nb > .5 or na > .5 else '', st, R, .2, Skin((92, 84, 78), 'shingle', 2), top=5.75)


def kings_c(make):
    st = style(skin=Skin((154, 160, 164), 'siding', 0), nf=2, y0=.45, fh=2.75, frame=WHITE, trim=WHITE, canopy=Skin((232, 232, 226), 'plaster'), door=Skin((168, 96, 58), 'timber'), win=.07, bands=((3.0, 3.2, WHITE),))
    return row(make, 'kingsC', [(-4.2, -15.1), (4.2, -15.1), (4.2, 15.1), (-4.2, 15.1)], 5, lambda a, b, na, nb: 'hood' if na > .5 else '', st, [(-4.8, -15.7, 4.8, 15.7, 'gg')], .24, Skin((84, 84, 86), 'shingle', 3), top=5.5, more=lambda B: gable_ends(B, [(-4.8, -15.7, 4.8, 15.7, 'gg')], .24, 5.5, Skin((154, 160, 164), 'siding', 0), inset=.6))


BRZ = Skin((124, 111, 98), 'metal'); STU = Skin((240, 238, 232), 'siding', 6); WDOOR = Skin((232, 231, 226), 'plaster', dirt=.4)


def toronto(make, id, P, n, y0=1.05, top=6.75):
    """White render with fine upright joints, taupe windows, pairs of white doors under a thin flat roof, three broad steps."""
    B = make(id); p = Polygon(P); y1 = y0 + 2.75; CAN = Skin((236, 234, 228), 'plaster')
    for a, b in edges(p):
        W = Wall(B, a, b, -1.6, top, STU); L = W.L
        if W.n[1] > .5:
            k = L / n
            for i in range(n):
                flip = i % 2 == 0 and i + 1 < n; X = lambda q: k * i + (k - q if flip else q); lo = lambda q, w: (X(q) - w / 2, X(q) + w / 2); u = (k + 1.35) / 2 + .15; w = min(2.3, k - 2.5)
                door(W, X(.74) - .47, X(.74) + .47, y0 + .02, y0 + 2.12, WDOOR, frame=BRZ, style='panel', depth=.12)
                window(W, *lo(u, w), y0 + .55, y0 + 2.2, cols=2, frame=BRZ, trim=BRZ, depth=.12, sill=BRZ, stain='auto' if B.rng.random() < .5 else None)
                window(W, *lo(u, w), y1 + .75, y1 + 2.2, cols=2, frame=BRZ, trim=BRZ, depth=.12, sill=BRZ, stain='auto' if B.rng.random() < .5 else None); window(W, *lo(.85, .95), y1 + .95, y1 + 2.2, cols=1, frame=BRZ, trim=BRZ, depth=.12, sill=BRZ)
                g = level(W, X(u))
                if g + .12 < y0 - .55: window(W, *lo(u, 1.4), max(g + .12, y0 - .95), y0 - .3, cols=2, frame=BRZ, depth=.1)
                if flip or i % 2 == 0:                                                 # one landing and one roof for two doors
                    e0, e1 = (k * (i + 1) - 1.5, k * (i + 1) + 1.5) if flip else (X(.74) - .9, X(.74) + .9); m = (e0 + e1) / 2; g = level(W, m)
                    W.block(e0 - .15, e1 + .15, y0 + 2.42, y0 + 2.56, 0, 1.05, CAN, 'flrtb'); W.quad(e0 - .15, e1 + .15, y0 + 2.5, y0 + 2.58, 1.062, BRZ); W.lay(e0, e1, y0 + 2.35, y0 + 2.7, CAN, d=.3)
                    sconce(W, m, y0 + 1.9, power=.22); B.entry(W, m, y0, g, e1 - e0)
                    if y0 - g > .08: steps(W, e0, e1, g, y0, tread=.3, skin=st_conc, landing=1.15, rail_skin=BLACK, rails=True)
                if i: W.quad(k * i - .008, k * i + .008, y0 - .3, top, .006, STU.tone(.72)); (pipe(W, k * i + .25, level(W, k * i), top - .1, Skin((206, 204, 196), 'metal'), w=.07) if i % 2 == 0 else None)
            W.quad(0, L, y1 - .1, y1 - .085, .006, STU.tone(.72))
        elif W.n[1] < -.5:                                                              # the garden side: a glazed door and a small deck for each
            k = L / n
            for i in range(n):
                m = k * (i + .5); window(W, m - 1.55, m + .35, y0 + .05, y0 + 2.15, cols=2, frame=BRZ, trim=BRZ, depth=.1); window(W, m + .95, m + 2.05, y0 + .9, y0 + 2.15, cols=1, frame=BRZ, trim=BRZ, depth=.1, sill=BRZ, stain='auto' if B.rng.random() < .4 else None)
                for x in (m - 1.1, m + 1.2): window(W, x - .75, x + .75, y1 + .85, y1 + 2.15, cols=2, frame=BRZ, trim=BRZ, depth=.1, sill=BRZ, stain='auto' if B.rng.random() < .4 else None)
                g = level(W, m - .6); W.block(m - 1.9, m + .7, min(g, y0) - .3, y0 - .02, 0, 1.9, Skin((132, 112, 90), 'timber'), 'flrt'); rail(B, [tuple(W.p0 + W.t * (m - 1.85) + W.n * .05), tuple(W.p0 + W.t * (m - 1.85) + W.n * 1.85), tuple(W.p0 + W.t * (m + .65) + W.n * 1.85)], y0, h=.95, kind='picket', skin=BLACK, gap=.2) if y0 - g > .5 else None
                if i: W.quad(k * i - .008, k * i + .008, y0 - .3, top, .006, STU.tone(.72))
        else:
            for m in (L * .3, L * .72):
                window(W, m - .5, m + .5, y0 + .95, y0 + 2.15, cols=1, frame=BRZ, trim=BRZ, depth=.1, sill=BRZ, stain='auto'); window(W, m - .5, m + .5, y1 + .95, y1 + 2.15, cols=1, frame=BRZ, trim=BRZ, depth=.1, sill=BRZ)
            W.quad(0, L, y1 - .1, y1 - .085, .006, STU.tone(.72))
        W.done()
    flat(B, p, top, .5, .22, Skin((126, 112, 98), 'timber'), WHITEF, (), 7, Skin((138, 132, 122), 'roof')); B.solid(ring(p.buffer(.05, join_style=2))); return B


st_conc = Skin((178, 174, 165), 'plaster')


def tor_n1(make): return toronto(make, 'torN1', [(-14.3, -4.1), (16.8, -4.1), (16.8, 4.1), (-14.3, 4.1)], 5, y0=1.15, top=6.75)
def tor_n2(make): return toronto(make, 'torN2', [(-17.2, -4.9), (19.3, -4.9), (19.3, 4.9), (-17.2, 4.9)], 6, y0=1.4, top=7.0)
def tor_n3(make): return toronto(make, 'torN3', [(-15.5, -4.8), (15.6, -4.8), (15.6, 4.7), (-15.5, 4.7)], 5, y0=1.35, top=6.95)


# ---------------------------------------------------------------- the manor
WST = Skin((234, 233, 227), 'siding', 6); ORN = Skin((243, 241, 235), 'plaster')
MAN = style(skin=WST, nf=3, y0=.55, fh=2.95, frame=ORN, trim=None, sill=ORN, win=.13, rail='picket', railskin=BLACK, slab=ORN, depth=1.2, gap=.22, door=Skin((60, 48, 40), 'timber'), canopy=ORN, steps=CONCRETE, rows=2, cols=3, wide=.86, base=(Skin((212, 208, 198), 'plaster'), .3))


def shell_crest(W, m, y, w=1.7):
    """A plaster fan with two scrolls over a window."""
    t = np.linspace(math.pi, 0, 6); c = lambda v, r: W.at(m + r * math.cos(v), y + .1 + r * .62 * math.sin(v), .07)
    W.B.face([c(v, w * .24) for v in t[::-1]], ORN, n=(W.n[0], 0, W.n[1]), where='near', tone=1.02)
    for s in (-1, 1): W.B.face([W.at(m + s * x, y + h, .06) for x, h in ([(w * .2, .1), (w * .62, .1), (w * .66, .22), (w * .4, .3), (w * .2, .36)] if s > 0 else [(w * .2, .1), (w * .2, .36), (w * .4, .3), (w * .66, .22), (w * .62, .1)])], ORN, n=(W.n[0], 0, W.n[1]), where='near')
    W.block(m - w * .7, m + w * .7, y + .02, y + .1, 0, .1, ORN, 'ftb')


def manor_walls(B, P, specs, top=9.15):
    for i, (p, q) in enumerate(edges(P)):
        L = math.dist(p, q); t = ((q[0] - p[0]) / L, (q[1] - p[1]) / L); m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        W = Wall(B, p, q, -1.4, top + .5, WST); spec = specs(*m, -t[1], t[0], L); facade(W, spec, MAN); W.block(0, L, top - .02, top + .16, 0, .09, ORN, 'ftb')
        if L > 6:
            for c, s0, s1 in bays(L, spec.strip('<>')):
                if c in 'wW' and B.rng.random() < .5: shell_crest(W, (s0 + s1) / 2, MAN.y0 + HEAD + .02)
                if c in 'DS':                                             # flat strips beside the tall window
                    for x in (s0 + .15, s1 - .15): W.block(x - .24, x + .24, -.4, top - .3, 0, .1, ORN, 'flr')
        W.done()


def manor_wing(make, id, P, f, boxes):
    B = make(id); manor_walls(B, P, f); flat(B, Polygon(P), 9.2, 0, 0, ORN, None, boxes, 6, parapet=.5); B.solid(P)
    a0, b0, a1, b1 = Polygon(P).bounds
    for a in np.arange(a0 + 1.5, a1 - 1.6, 3.1): bushes(B, a, a + 1.3, b1 + .9, b1 + 1.9, level_at(B, a + .6, b1 + 1.4), 1. + .5 * B.rng.random())
    for b in np.arange(b0 + 1., b0 + 9, 2.7): x = a1 + 1.4 if id == 'manorW' and False else (5. if id == 'manorW' else -4.); k = 1 if id == 'manorW' else -1; c = x + k * 1.5; bushes(B, c - .7, c + .7, b, b + 1.4, level_at(B, c, b + .7), 1.2 + .9 * B.rng.random())
    return B


def manor_w(make): return manor_wing(make, 'manorW', [(-10.5, -13.4), (5., -13.4), (5., -2.2), (10.5, -2.2), (10.5, 13.4), (-10.5, 13.4)], side(lambda a, b, L: 'WSW' if L > 9 else 'w', 'wwDww', lambda a, b, L: 'www' if L < 12 else '.', 'wwBwBww'), [(-3, .5, 2, 5.5, .8)])
def manor_e(make): return manor_wing(make, 'manorE', [(-4., -13.4), (9.6, -13.4), (9.6, 13.4), (-9.6, 13.4), (-9.6, -2.2), (-4., -2.2)], side(lambda a, b, L: 'WSW' if L > 9 else 'w', 'wwDww', 'wwBwBww', lambda a, b, L: 'www' if L < 12 else '.'), [(.5, 4, 2.5, 6, .8)])


def manor_m(make):
    """The middle: a doorway with a tall window over it, and a storey of glass set back on the roof under a low hipped roof."""
    B = make('manorM'); P = [(-12.45, -6.8), (14.45, -6.8), (14.45, 6.8), (-12.45, 6.8)]; S = Skin((86, 82, 80), 'shingle', 3); top = 9.15
    manor_walls(B, P, side('w1W', '1wWSWw1', '.', '.')) if False else None
    for p, q in edges(P):
        W = Wall(B, p, q, -1.4, top + .5, WST); L = W.L
        if abs(W.n[1]) > .5: facade(W, 'w1WDW1w' if W.n[1] < 0 else 'w1WSW1w', MAN)
        W.block(0, L, top - .02, top + .16, 0, .09, ORN, 'ftb')
        if W.n[1] < -.5:
            for x in (L / 2 - 2.5, L / 2 + 2.5): W.block(x - .28, x + .28, -.6, top - .3, 0, .13, ORN, 'flr'); shell_crest(W, x * 1. + (4.6 if x > L / 2 else -4.6), MAN.y0 + HEAD + .02)
        W.done()
    flat_roof(B, Polygon(P), top - .1, Skin((160, 154, 144), 'masonry'), parapet=.55, cope=ORN, mottle=.12)
    U = [(-10.5, -3.6), (10.5, -3.6), (10.5, 4.2), (-10.5, 4.2)]; st = but(MAN, nf=1, y0=top + .05, base=None, rows=1)
    for p, q in edges(U): W = Wall(B, p, q, top - .15, 12.0, WST); facade(W, 'TwTT.TTwT' if W.L > 12 else 'w', st); W.done()
    pitched(B, [(-11.5, -4.6, 11.5, 5.2)], .3, 12.0, S, fascia=ORN, soffit=ORN, walls=Polygon(U), gutter=ORN, old=.14)
    B.box(-3.2, 3.2, 12.0, 12.35, -6.4, -3.5, ORN); [B.post(a, -6.1, top, 12.0, .3, ORN, sides=8) for a in (-2.7, -1.2, 1.2, 2.7)]
    for a, b in (((-12.3, -6.5), (-3.3, -6.5)), ((3.3, -6.5), (14., -6.5))): slant(B, b, a, top + .45, top + .45, .75, BLACK, gap=.22)
    for a in (-8, 8): B.box(a - .5, a + .5, 12.5, 14.5, 1.6, 2.5, Skin((224, 221, 212), 'siding', 6), skip='b'); B.box(a - .6, a + .6, 14.5, 14.62, 1.5, 2.6, ORN, where='near')
    for a in (-12, -9.4, -6.6, -4.3, 4.3, 6.6, 9.4, 12): bushes(B, a - .6, a + .6, -9.0, -7.9, level_at(B, a, -8.4), .8 + .7 * B.rng.random())
    B.solid(P); return B


def lodge(make):
    """Dark stucco, white windows and thin white lines, a parapet with steps, a tiled porch and a tiled pent roof high on the front."""
    G = Skin((116, 116, 116), 'siding', 6); W_ = Skin((232, 231, 226), 'plaster'); TL = Skin((58, 58, 62), 'shake', 1); K = Skin((52, 52, 54), 'metal'); PO = Skin((196, 190, 178), 'plaster'); fh = 2.9; y0 = .45
    st = style(skin=G, nf=3, y0=y0, fh=fh, frame=WHITE, trim=W_, sill=W_, sillh=.9, rail='picket', railskin=BLACK, slab=Skin((120, 118, 114)), depth=1.3, canopy=K, pipes=4, base=(Skin((112, 110, 106), 'plaster'), -.1), bands=tuple((y0 + fh * f - .12, y0 + fh * f, W_) for f in (1, 2)), wide=.9, door=Skin((60, 44, 36), 'timber'))
    P = [(-5.8, -13.9), (5.8, -13.9), (5.8, 13.9), (-5.8, 13.9)]
    def more(B):
        for b in (-13.9, 13.9):                                             # the parapet rises at the corners and in the middle
            for a0, a1 in ((-5.8, -4.9), (-.9, .9), (4.9, 5.8)): B.box(a0, a1, 9.2, 9.75, b - .02 if b < 0 else b - .3, b + .3 if b < 0 else b + .02, G, skip='b'); B.box(a0 - .05, a1 + .05, 9.75, 9.84, b - .07 if b < 0 else b - .35, b + .35 if b < 0 else b + .07, K, skip='b', where='near')
        f = lambda a0, a1, y, h, out, b: B.face([(a0, y, b - out), (a0, y + h, b), (a1, y + h, b), (a1, y, b - out)], TL)
        f(-2.4, 2.4, 8.35, .55, .75, -13.92); B.box(-2.4, 2.4, 8.25, 8.35, -14.67, -13.92, K, skip='s', where='near')
        for a in (-2.1, -.7, .7, 2.1): B.box(a - .06, a + .06, 7.85, 8.25, -14.3, -13.92, K, skip='s', where='near')
        pitched(B, [(-2.25, -16.6, 2.25, -13.95)], .5, 3.5, TL, fascia=K, soffit=W_, gutter=K)
        for a in (-1.75, 1.75): g = level_at(B, a, -16.); B.box(a - .24, a + .24, g - .4, 3.5, -16.24, -15.76, PO, skip='bt'); B.box(a - .32, a + .32, g - .4, g + .35, -16.32, -15.68, PO.tone(.9), skip='b', where='near'); B.box(a - .32, a + .32, 3.2, 3.4, -16.32, -15.68, PO, where='near')
        for a in (-4.6, 3.6): bushes(B, a - .6, a + 1.2, -15.2, -14.3, level_at(B, a, -14.8), .9)
    return simple(make, 'lodge', P, side('wDw', 'w1w', 'wBw1wBw', 'wwBwBww'), st, 9.0, lambda B, p: flat(B, p, 9., 0, 0, K, None, [(-1.8, 1.6, -3, .4, 1.1)], 6, parapet=.35), extra=more)


def garages(make):
    st = style(skin=Skin((206, 196, 182), 'siding', 6), nf=1, y0=.1, fh=2.5, frame=WHITEF, trim=Skin((176, 168, 156), 'plaster'), gate=Skin((92, 92, 90), 'metal'))
    return simple(make, 'garages', [(-21.8, -3.2), (21.8, -3.2), (21.8, 3.4), (-21.8, 3.4)], side('.GGGGGGG,GGGGGGG.', '.', '1', '1'), st, 2.55, lambda B, p: flat(B, p, 2.55, .3, .2, Skin((116, 98, 82), 'timber'), WHITEF, (), 3))


# ---------------------------------------------------------------- two big houses on Dalhousie Rd
def big_house(make, id, w, d, ridge, top=6.75):
    G = Skin((78, 78, 80), 'shingle', 3); st = style(skin=Skin((232, 231, 225), 'siding', 6), nf=2, y0=1.25, fh=2.75, frame=WHITE, trim=ORN, sill=ORN, win=.09, rail='picket', railskin=BLACK, slab=ORN, depth=1.4, gap=.2, base=(Skin((190, 186, 176), 'plaster'), -.2), rows=2, door=Skin((78, 40, 34), 'timber'), canopy=ORN, foot=-1.5)
    R = [(-w / 2 - .6, -d / 2 - .6, w / 2 + .6, d / 2 + .6)]; pitch = (ridge - top) / (w / 2 + .6); g = [(-2.6, -d / 2 - 1.3, 2.6, 0, 'gg', .55)]
    def roof(B, p):
        pitched(B, R + g, pitch, top, G, fascia=ORN, soffit=ORN, walls=p, gutter=ORN, old=.14, cell=1); gable_ends(B, [(*g[0][:4], 'g ', .55)], pitch, top, st.skin, fascia=ORN, inset=1.2, side=.5)
        B.box(w * .2, w * .2 + 1., top + .6, ridge + .7, d * .2, d * .2 + .8, Skin((150, 86, 68), 'brick'), skip='b'); B.box(w * .2 - .08, w * .2 + 1.08, ridge + .7, ridge + .84, d * .2 - .08, d * .2 + .88, CONCRETE, where='near')
        for q in (-1, 1): # the porch
            B.post(q * 1.9, -d / 2 - 1.75, level_at(B, q * 1.9, -d / 2 - 1.7) - .2, 3.7, .28, ORN)
        B.box(-2.3, 2.3, 3.7, 4.0, -d / 2 - 2.05, -d / 2 - .02, ORN); rail(B, [(2.25, -d / 2 - .1), (2.25, -d / 2 - 2.), (-2.25, -d / 2 - 2.), (-2.25, -d / 2 - .1)], 4., h=.9, skin=BLACK, gap=.2)
        for a0 in (-w / 2 + .3, w / 2 - 2.6): bushes(B, a0, a0 + 2.3, -d / 2 - 1.5, -d / 2 - .4, level_at(B, a0 + 1, -d / 2 - 1.), 1.)
    return simple(make, id, [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)], side('wdw', 'wTw', 'w1wTw1w', 'w1ww1w'), st, top, roof)


def dal_h1(make): return big_house(make, 'dalH1', 12.2, 26.4, 9.0, 6.7)
def dal_h2(make): return big_house(make, 'dalH2', 14.4, 32.2, 9.9, 6.8)


def dal_w(make):
    """White, with a broad balcony all round the third floor and a set-back floor of glass under flat, far-reaching roofs."""
    S = Skin((230, 229, 224), 'siding', 6); C = Skin((186, 204, 206), 'metal', dirt=.3); st = style(skin=S, nf=2, y0=.7, fh=3.15, frame=WHITE, sill=WHITEF, win=.13, wide=1.1, cols=2, rail='glass', railskin=WHITEF, panel=C, slab=WHITEF, depth=1.5, canopy=WHITEF, base=(Skin((178, 174, 164), 'plaster'), -.1))
    up = but(st, nf=1, y0=7.05, base=None, sill=None, pipes=None); B = make('dalW'); Y = 7.0; UND = Skin((136, 128, 120), 'plaster')
    P = [(-10.3, -14.4), (10.4, -14.4), (10.4, -2.3), (2.7, -2.3), (2.7, 14.4), (-10.3, 14.4)]; U = [(-7.2, -11.6), (3.6, -11.6), (3.6, -2.2), (-7.2, -2.2)]
    for p, q in edges(P):
        W = Wall(B, p, q, -1.7, 10.2, S); n = W.n; L = W.L
        lo, hi = ('wnnwDw', 'TWnTT') if n[1] < -.5 else ('wnwnBwnw', 'TWTnTWT') if n[0] < -.5 else ('wTw', 'TT') if L < 14 else ('wnTwnw', 'TWTT')
        facade(W, lo, st); facade(W, hi, up)
        if n[1] < -.5:                                             # a white gable on two posts over the glass doors
            s = L * .75; g = level(W, s); r = lambda x, d: tuple(W.p0 + W.t * x + W.n * d)
            for x in (s - 1.9, s + 1.9): B.post(*r(x, 2.2), g - .2, 3.5, .2, WHITEF)
            for k in (-1, 1): B.beam(W.at(s + k * 2.3, 3.45, 1.2), W.at(s, 4.5, 1.2), 2.5, .14, WHITEF, skip='')
        W.done()
    for q, w in (((-11.9, -16.0, 10.4, -14.4), 'n'), ((-11.9, -14.4, -10.3, 14.4), 'w')):       # the broad balcony
        B.box(q[0], q[2], Y - .34, Y - .02, q[1], q[3], WHITEF, skip='be' if w == 'w' else 'bs'); B.sheet(sbox(*q), Y - .34, UND, up=False)
    rail(B, [(-11.8, 14.3), (-11.8, -15.9), (10.3, -15.9), (10.3, -14.5)][::-1], Y, h=1., kind='glass', skin=WHITEF, panel=C); rail(B, [(-10.35, 14.3), (-11.8, 14.3)], Y, h=1., kind='glass', skin=WHITEF, panel=C)
    eave(B, Polygon(P), 10.2, out=.9, thick=.42, skin=WHITEF, soffit=WHITEF, top=Skin((170, 166, 156), 'masonry'), cell=6, mottle=.1)
    for q0, q1 in edges(U): W = Wall(B, q0, q1, 10.5, 12.95, S); W.L > 3 and facade(W, 'T' if W.L < 6 else 'TTT' if W.L < 12 else 'TTnTT', but(st, nf=1, y0=10.65, fh=2.4, base=None, sill=None, pipes=None)); W.done()
    flat(B, Polygon(U), 12.95, 1.1, .32, WHITEF, UND, (), 3);
    for a, b in ((-7.2, 2.8), (1.4, 2.8), (-7.2, 8.), (1.4, 8.)): B.post(a, b, 10.6, 12.3, .14, WHITEF)
    for i in range(9): B.beam((-7.4 + i * 1.12, 12.2, 2.4), (-7.4 + i * 1.12, 12.2, 8.4), .08, .16, WHITEF)
    rail(B, [(9.9, -2.0), (9.9, -14.9), (-10.8, -14.9), (-10.8, 14.9), (3.2, 14.9)][::-1], 10.62, h=.95, kind='bars', skin=WHITEF)
    for a, b in ((8, -12), (8, -6), (-9, 11)): planter(B, a - .7, a + .7, b - .5, b + .5, .6, 1.1, y=10.62)
    for a in (-10.2, -1.9, 8.8): palm(B, a, -18.0)
    for a in (-8, 1.2, 3.4, 5.8): bushes(B, a, a + 1.9, -16.6, -15.2, level_at(B, a + 1, -16), 1.5 + .7 * B.rng.random())
    B.solid(P); return B


def palm(B, a, b):
    """A windmill palm: a shaggy trunk and a round head of deeply cut fans on short stems, the old ones hanging."""
    g = level_at(B, a, b); T = Skin((112, 88, 62), 'timber'); h = 2.3 + .7 * B.rng.random(); B.post(a, b, g - .1, g + h * .5, .16, T, sides=6, top=False); B.post(a, b, g + h * .5, g + h, .25, T.tone(.85), sides=6)
    for i in range(17):
        t = i * 2.4 + B.rng.random() * .3; up = 1.25 - i / 7.2; c, s = math.cos(t), math.sin(t); u = np.array([c * math.cos(up), math.sin(up), s * math.cos(up)]); side = np.array([-s, 0, c]); stem = .38 + .16 * B.rng.random()
        o = np.array([a, g + h - .05, b]); q = o + u * stem; young = up > -.6; L = Skin((70 + 24 * B.rng.random(), 96 + 22 * B.rng.random(), 46), 'plaster', dirt=0) if young else Skin((128, 112, 70), 'plaster', dirt=0)
        w = side * .014; B.face([o - w, o + w, q + w, q - w], L, where='near', plain=True, tone=.7); R = .66 + .1 * B.rng.random(); at = lambda e, d: q + (u * math.cos(e) + side * math.sin(e)) * d - np.array([0, d * d * (.22 + .12 * abs(e)), 0])
        for e in np.linspace(-1.75, 1.75, 8):
            z = .97 + .1 * B.rng.random()
            for v in ([q, at(e - .2, R * .5), at(e, R)], [q, at(e, R), at(e + .2, R * .5)]): B.face(v, L, where='near', plain=True, tone=[.68 * z, 1.02 * z, 1.08 * z])


def dal_low(make):
    st = style(skin=Skin((230, 229, 224), 'siding', 6), nf=1, y0=.3, fh=3., frame=WHITEF, sill=None)
    return simple(make, 'dalWlow', [(-2.9, -8.6), (4.8, -8.6), (4.8, 8.6), (-4.8, 8.6), (-4.8, -1.3), (-2.9, -1.3)], side('w', 'ww', 'wTw', 'ww'), st, 3.35, lambda B, p: (flat(B, p, 3.35, 0, 0, WHITEF, None, (), 3, parapet=.3, roof=Skin((166, 160, 148), 'masonry')), rail(B, [(4.6, 8.4), (4.6, -8.4), (-2.7, -8.4)], 3.7, h=.8, kind='glass', skin=WHITEF)))


# ---------------------------------------------------------------- the house with the metal siding
def frat(make):
    """Two floors on Wesbrook Mall: pale ribbed metal above, brick at the foot, a slate-blue panel, a dark canopy over the entrance and one tall gridded window."""
    V = Skin((212, 217, 221), 'siding', 3); R = Skin((140, 72, 58), 'brick'); SL = Skin((72, 82, 98), 'siding', 7); EDGE = Skin((58, 60, 66), 'metal'); WOOD = Skin((138, 92, 58), 'siding', 3)
    B = make('fratW'); P = [(-5.1, -8.1), (5.1, -8.1), (5.1, 8.1), (-5.1, 8.1)]; T = 5.85
    for p, q in edges(P):
        W = Wall(B, p, q, -1.3, T, V); L = W.L; W.paint(0, L, -1.3, 1.25, R)
        w = lambda s, y, u=1.15, h=1.15, c=2: window(W, s, s + u, y, y + h, cols=c, frame=WHITEF, depth=.1)
        if W.n[0] < -.5:                                           # the street side, from the north end
            for s in (3.7, 6.2, 9.1, 11.3): w(s, 4.0, 1.25, 1.1)
            for s in (.35, 1.45): w(s, 1.3, 1.0, .55, 1)
            W.paint(2.75, 6.6, -1.3, 3.75, SL); W.block(2.75, 6.6, -1.3, 3.72, 0, .22, SL, 'flrt')
            g = level(W, 9.); y = max(.12, g + .04); x0, x1 = 6.8, 12.9
            W.hole(x0, x1, y, 2.85, far=Skin((92, 74, 58), 'plaster')); W.reveal(x0, x1, y, 2.85, 1.6, SL, 'lr'); W.quad(x0, x1, y, 2.85, -1.6, WOOD); W.block(x0, x1, y - .5, y, -1.6, .0, CONCRETE, 't'); W.block(x0, x1, 2.8, 2.9, -1.6, 0, WOOD, 'b')
            for s in (10.0, 11.0): W.block(s, s + .92, y, y + 2.15, -1.58, -1.54, WHITEF, 'f'); W.pane(s + .16, s + .76, y + .9, y + 2.0, -1.525, (52, 58, 62), (False, 2)); W.block(s + (.8 if s < 10.5 else .08), s + (.84 if s < 10.5 else .12), y + .9, y + 1.3, -1.54, -1.48, STEEL, 'flr')
            W.pane(12.05, 12.7, y + .3, y + 2.1, -1.57, (40, 46, 50), (False, 2)); W.pane(7.1, 9.2, y + 1.2, y + 2.3, -1.57, (40, 46, 50), (False, 5)); W.block(7.2, 9.3, y + .38, y + .46, -1.5, -1.05, WOOD, 'flrtb'); W.block(7.2, 9.3, y + .5, y + .9, -1.55, -1.5, WOOD, 'ft')
            for s in (7.3, 9.1): W.block(s, s + .1, y, y + .4, -1.45, -1.1, DARKE, 'flr')
            W.block(6.6, 13.9, 2.9, 3.75, 0, .95, SL.tone(.8), 'flrtb'); W.isfar and W.lay(6.6, 13.9, 2.9, 3.75, SL.tone(.8), d=.4); W.block(7.0, 7.16, y - .4, 2.9, .7, .86, SL, 'flrk')
            window(W, 13.75, 15.75, 1.3, 5.2, cols=4, rows=4, frame=WHITEF, depth=.12)
            B.lantern(W.at(10.9, y + 2.5, -.2), .3); B.entry(W, 10.9, y, g, 1.8)
            steps(W, 9.9, 12.0, g, y, tread=.3, landing=.3, rails=False) if y - g > .12 else None
        elif W.n[1] < -.5: w(1.6, 3.95); w(6.6, 3.95); w(3.8, 1.5, 1.6, 1.1)
        elif W.n[1] > .5: w(3.2, 3.95); w(7.2, 1.5, 1.2, 1.1)
        else: [w(s, 3.95) for s in (1.2, 4.4, 9.4, 13.2)]; door(W, 3.2, 4.15, .1, 2.2, SL, frame=WHITEF)
        W.done()
    flat(B, Polygon(P), T, .5, .3, EDGE, WHITEF, (), 5)
    for q0, q1 in edges(sbox(-2.6, 7.6, 3.4, 10.0)):
        W = Wall(B, q0, q1, -.8, 6.7, SL)
        if W.L > 5 and W.n[1] > 0: door(W, 2.6, 3.7, .1, 2.2, EDGE, frame=DARKE); window(W, 2.6, 3.7, 3.4, 5.2, cols=1, frame=DARKE)
        W.done()
    B.sheet(sbox(-2.8, 7.4, 3.6, 10.2), 6.7, EDGE)
    for b0 in (-7.9, -6.2): bushes(B, -6.6, -5.5, b0, b0 + 1.5, level_at(B, -6, b0), .8)
    for b0 in (4.2, 6.0): bushes(B, -6.5, -5.5, b0, b0 + 1.6, level_at(B, -6, b0), .7)
    B.solid(ring(Polygon(P).union(sbox(-2.6, 7.6, 3.4, 10.0)).buffer(.05, join_style=2))); return B


def frat_e(make):
    st = style(skin=Skin((216, 219, 220), 'siding', 3), nf=1, y0=.2, fh=3.2, frame=DARKE)
    return simple(make, 'fratE', [(-4., -4.1), (4., -4.1), (4., 4.1), (-4., 4.1)], side('w', 'T', '1', '1'), st, 4.05, lambda B, p: flat(B, p, 4.05, .3, .22, STEEL, WHITEF, (), 2))


# ---------------------------------------------------------------- Acadia Rd
GRAV = Skin((142, 94, 78), 'roof'); PEACH = Skin((225, 197, 178), 'siding', 6); ALU = Skin((214, 217, 214), 'metal'); BRF = Skin((68, 58, 52), 'metal')


def ac_n(make):
    st = style(skin=PEACH, nf=3, y0=.45, fh=2.85, frame=ALU, wide=1.12, sill=Skin((206, 176, 164), 'plaster'), rail='solid', railskin=PEACH.tone(.92), slab=Skin((190, 164, 142)), depth=1.35, canopy=Skin((120, 84, 66), 'timber'), pipes=3, bands=((6.0, 6.2, Skin((168, 132, 110), 'plaster')),))
    def roof(B, p): flat(B, p, 8.75, .45, .28, Skin((120, 88, 72), 'timber'), WHITEF, [(-3.5, -.5, .5, 3.4, .8)], 6, GRAV)
    P = [(-14.4, -1.8), (14.4, -1.8), (14.4, 12.2), (-14.4, 12.2)]
    def low(B):
        q = Polygon([(-13., -9.7), (13.2, -9.7), (13.2, -1.75), (-13., -1.75)])
        for a, b in edges(q):
            if (a[1] + b[1]) / 2 > -2: continue
            W = Wall(B, a, b, -1.6, 6.0, PEACH.tone(.97)); facade(W, 'wBwDwBw' if W.L > 12 else 'w1', but(st, nf=2, bands=())); W.done()
        flat(B, q, 6., .4, .26, Skin((120, 88, 72), 'timber'), WHITEF, (), 5, GRAV); B.solid(ring(q))
    return simple(make, 'acN', P, side('wwwwwww', 'wBwDwBw', 'wBw', 'wBw'), st, 8.75, roof, extra=low)


def ac_grey(make, id, P, f):
    D = Skin((112, 104, 96), 'siding', 6); st = style(skin=Skin((202, 190, 176), 'siding', 6), nf=2, y0=.55, fh=2.75, frame=WHITEF, sill=Skin((168, 158, 146), 'plaster'), rail='bars', railskin=BLACK, slab=Skin((150, 148, 142)), depth=1.3, canopy=D, bands=((2.95, 3.3, D),), pipes=3, wide=1.3, cols=3)
    return simple(make, id, P, f, st, 6.15, lambda B, p: flat(B, p, 6.15, .5, .2, Skin((62, 58, 56), 'metal'), WHITEF, (), 6, GRAV), extra=lambda B: (B.box(-9., -7.6, -1., 7.6, max(q[1] for q in P) - .02, max(q[1] for q in P) + .55, st.skin, skip='bn'), B.box(-9.05, -7.55, 7.6, 7.72, max(q[1] for q in P) - .1, max(q[1] for q in P) + .6, D, where='near')) if id == 'acM' else None)


def ac_m(make): return ac_grey(make, 'acM', [(-11.4, -6.9), (11.4, -6.9), (11.4, 6.9), (-11.4, 6.9)], side('WBWBW', 'WwDwW', 'w1w', 'w1w'))
def ac_s(make): return ac_grey(make, 'acS', [(-11.4, -7.8), (11.5, -7.8), (11.5, 5.3), (1.8, 5.3), (1.8, 7.7), (-11.4, 7.7)], side('WwBwW', lambda a, b, L: 'WW' if L > 9 else 'W', 'W1W', 'WDW'))


# ---------------------------------------------------------------- the white house with round corners and a columned entrance
def round_corner(B, I, da, db, r, floors, top, skin, dark):
    """Round balconies in a corner that is cut out of the house. I: the inner corner, da and db: the way out."""
    t = np.linspace(0, math.pi / 2, 7); arc = [(I[0] + da * r * math.cos(v), I[1] + db * r * math.sin(v)) for v in t]; arc = arc if da * db > 0 else arc[::-1]; P = Polygon([I] + arc)
    for y in floors:
        B.sheet(P, y, skin); B.sheet(P, y - .2, skin, up=False, where='near')
        for u, v in zip(arc[:-1], arc[1:]):
            B.face([(v[0], y - .2, v[1]), (u[0], y - .2, u[1]), (u[0], y, u[1]), (v[0], y, v[1])], dark, where='near'); slant(B, (I[0] + (u[0] - I[0]) * .97, I[1] + (u[1] - I[1]) * .97), (I[0] + (v[0] - I[0]) * .97, I[1] + (v[1] - I[1]) * .97), y, y, .95, BLACK, gap=.24)
        for u, v in zip(arc[:-1:3], arc[3::3]): B.face([(v[0], y - .2, v[1]), (u[0], y - .2, u[1]), (u[0], y + .05, u[1]), (v[0], y + .05, v[1])], dark, where='far')
    B.sheet(P, top - .95, skin, up=False)
    for u, v, n0, n1, w in [(u, v, t[i], t[i + 1], 'near') for i, (u, v) in enumerate(zip(arc[:-1], arc[1:]))] + [(arc[0], arc[3], 0, 0, 'far'), (arc[3], arc[6], 0, 0, 'far')]:
        f = [(v[0], top - .95, v[1]), (u[0], top - .95, u[1]), (u[0], top + .6, u[1]), (v[0], top + .6, v[1])]; k = lambda q: ((q[0] - I[0]) / r, 0, (q[1] - I[1]) / r); B.face(f, skin, n=[k(v), k(u), k(u), k(v)], where=w)
    return P


def shell(make):
    B = make('shell'); S = Skin((236, 236, 233), 'siding', 6); T = Skin((240, 239, 235), 'plaster'); DK = Skin((92, 92, 94), 'plaster'); SILL = Skin((112, 60, 52), 'plaster'); y0 = 1.25; fh = 3.1; top = 10.95; D = Skin((66, 48, 42), 'timber')
    st = style(skin=S, nf=3, y0=y0, fh=fh, frame=ORN, trim=None, sill=SILL, win=.13, rail='bars', railskin=BLACK, slab=T, depth=1.3, canopy=T, rows=2, cols=3, wide=.95, door=D, base=(Skin((206, 202, 192), 'plaster'), -.35), pipes=5)
    P = Polygon([(-17., -20.9), (-9.1, -20.9), (-9.1, -13.6), (-2.8, -13.6), (-2.8, -1.7), (5.8, 6.9), (14.5, 6.9), (14.5, 15.8), (17.2, 15.8), (17.2, 20.9), (-17., 20.9)]); R = [((-12.8, -17.2), 1, -1, 3.7), ((-6., -10.4), 1, -1, 3.2), ((10.8, 10.6), 1, -1, 3.7)]
    Q = P.difference(unary_union([sbox(i[0], i[1] - r, i[0] + r + .01, i[1]) for i, _, _, r in R])); fl = [y0 + fh * f for f in (0, 1, 2)]; dome = []
    for p, q in edges(Q):
        W = Wall(B, p, q, -1.7, top + .55, S); L = W.L; n = W.n; m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2); diag = n[0] > .4 and n[1] < -.4; notch = any(abs(m[0] - i[0]) + abs(m[1] - i[1]) < r * .52 + .1 for i, _, _, r in R)
        if diag:                                                            # behind the columns: an arched door, a tall window over it, small windows beside
            facade(W, '1..1', st); c = L / 2; W.hole(c - 1.1, c + 1.1, y0, y0 + 2.7, far=D); W.reveal(c - 1.1, c + 1.1, y0, y0 + 2.7, .3, T, 'lrtb'); W.quad(c - 1.1, c + 1.1, y0, y0 + 2.7, -.3, D)
            for i in (-1, 0): W.pane(c + i * 1.0 + .14, c + i * 1.0 + .86, y0 + .5, y0 + 2.1, -.27, (52, 58, 62), (False, 3))
            W.pane(c - .8, c + .8, y0 + 2.22, y0 + 2.6, -.27, (52, 58, 62), (False, 3)); shell_crest(W, c, y0 + 2.75, 2.4); window(W, c - 1.35, c + 1.35, y0 + 3.6, y0 + 7.4, cols=4, rows=4, frame=ORN, depth=.14, lit=(False, 3))
        elif notch: facade(W, 'T', but(st, sill=None))
        else:
            spec = 'w' * max(1, round(L / 4.)) if n[1] < -.5 or n[0] > .5 else 'wWwwSwwWw' if n[0] < -.5 else 'wwW1wS1Www' if L > 20 else 'w'
            facade(W, spec if L > 2.4 else '.', but(st, flatfrom=1) if L > 20 else st)
            if L > 3.3 and (n[1] < -.5 or n[0] > .5):
                for c, s0, s1 in bays(L, spec): shell_crest(W, (s0 + s1) / 2, y0 + HEAD + .06, 1.5)
        W.quad(0, L, top - .1, top + .02, .05, T, where='near'); W.done()
    for i, a, b, r in R: dome.append(round_corner(B, i, a, b, r, fl, top, S, DK))
    # the round entrance porch: tall columns, a balcony on them, small columns and a round roof above
    c = (.7, 3.4); r = 5.0; axis = -math.pi / 4; k = np.linspace(axis - 1.45, axis + 1.45, 15); ar = lambda q, s: [(c[0] + q * math.cos(v), c[1] + q * math.sin(v)) for v in s]; h3 = y0 + 2 * fh + 1.35
    def disc(q, y, h, edge, soffit=True, top_=True):
        P_ = Polygon(ar(q, k) + [(c[0] - 3.3, c[1] - 2.6 - 3), (c[0] - 3.3, c[1] + 3.3), (c[0] + 5.6, c[1] + 3.3)]).convex_hull.intersection(Polygon([(-2.7, -1.7), (5.8, 6.85), (40, 6.85), (40, -40), (-2.7, -40)]).buffer(.0)); e = ar(q, k)
        if top_: B.sheet(P_, y, T)
        if soffit: B.sheet(P_, y - h, T, up=False)
        for i, (u, v) in enumerate(zip(e[:-1], e[1:])): n = [(math.cos(x), 0, math.sin(x)) for x in (k[i], k[i + 1], k[i + 1], k[i])]; B.face([(u[0], y - h, u[1]), (v[0], y - h, v[1]), (v[0], y, v[1]), (u[0], y, u[1])][::-1], edge, n=n[::-1], where='near')
        for u, v in zip(e[:-1:7], e[7::7]): B.face([(u[0], y - h, u[1]), (v[0], y - h, v[1]), (v[0], y, v[1]), (u[0], y, u[1])][::-1], edge, where='far')
        return P_
    g = min(level_at(B, *q) for q in ar(r, k)); disc(r, y0, y0 - g + .5, Skin((214, 210, 200), 'plaster'), soffit=False); disc(r, h3, .75, S)
    for v in (-1.2, -.72, -.24, .24, .72, 1.2): q = ar(r - .5, [axis + v])[0]; B.post(*q, y0, h3 - .7, .62, T, sides=10, where='near', top=False); B.post(*q, y0, h3 - .7, .6, T, sides=4, where='far', top=False); B.box(q[0] - .42, q[0] + .42, y0, y0 + .22, q[1] - .42, q[1] + .42, T, skip='b', where='near'); B.box(q[0] - .42, q[0] + .42, h3 - 1.0, h3 - .74, q[1] - .42, q[1] + .42, T, skip='t', where='near')
    e = ar(r - .12, k)
    for u, v in zip(e[:-1], e[1:]): slant(B, u, v, h3, h3, 1., BLACK, gap=.24)
    H = 13.9; disc(r - .9, H, 1.0, S)
    for v in (-1.2, -.72, -.24, .24, .72, 1.2): q = ar(r - 1.4, [axis + v])[0]; B.post(*q, h3, H - .95, .34, T, sides=8, top=False)
    f = (math.cos(axis), math.sin(axis)); t_ = (-f[1], f[0]); d0 = r * 1.; W = Wall(B, (c[0] + f[0] * d0 + t_[0] * 1.9 * -1, c[1] + f[1] * d0 - t_[1] * 1.9), (c[0] + f[0] * d0 + t_[0] * 1.9, c[1] + f[1] * d0 + t_[1] * 1.9), 0, 1, S, near=False, far=False)
    if W.n @ np.array(f) < 0: W = Wall(B, tuple(W.p0 + W.t * W.L), tuple(W.p0), 0, 1, S, near=False, far=False)
    B.entry(W, 1.9, y0, level(W, 1.9), 3.4); steps(W, .2, 3.6, level(W, 1.9), y0, d0=-.12, tread=.31, skin=CONCRETE, landing=.35)
    # roofs: the terrace, and a set-back floor in the middle
    A = unary_union([Q.buffer(.001)] + [x.buffer(.001) for x in dome]); flat_roof(B, A, top + .02, Skin((206, 204, 198), 'roof'), parapet=.55, cope=ORN, mottle=.12, cell=8)
    U = [(-13.2, -6.), (-4.4, -6.), (-4.4, .2), (3.2, 7.9), (10.2, 7.9), (10.2, 14.4), (4., 18.), (-7., 18.), (-13.2, 9.)]
    for a, b in edges(U): W = Wall(B, a, b, top - .1, 13.9, S); W.L > 3 and facade(W, 'T' * max(1, int(W.L / 4.4)), but(st, nf=1, y0=top + .1, base=None, sill=None, pipes=None)); W.done()
    flat_roof(B, Polygon(U), 13.9, Skin((206, 204, 198), 'roof'), parapet=.45, cope=ORN, mottle=.12); plant(B, -5, -.5, 7, 11, 13.92, 1.1, S, cap=T)
    # clipped bushes and the brick wall along the boulevard
    for a, b in ((-11, -22.5), (-7.4, -18.4), (-7.2, -15.6), (-1.2, -11.2), (-1., -7.8), (-.8, -4.8), (8.6, 5.2), (11.6, 5.2), (16.2, 8.6), (16.3, 12.6)): bushes(B, a - .75, a + .75, b - .75, b + .75, level_at(B, a, b), 1.2 + .8 * B.rng.random())
    q = lambda s: (-6.33 + .622 * s, -22.24 + .783 * s); lowwall(B, [q(-1), q(21)], .5, Skin((122, 70, 60), 'brick'), Skin((112, 66, 58), 'brick'), step=6.); lowwall(B, [q(25.5), q(36)], .5, Skin((122, 70, 60), 'brick'), Skin((112, 66, 58), 'brick'), step=6.)
    B.solid(ring(A.simplify(.1))); return B


# ---------------------------------------------------------------- the chapel
def chapel(make):
    """A square hall whose white roof edge swings up to the corners."""
    B = make('chapel'); S = Skin((236, 234, 227), 'siding', 6); E = Skin((240, 240, 236), 'plaster'); G = Skin((150, 150, 150), 'shake', 3); r = 14.2; c0 = (-1.5, 0.); n = 9
    # corners of the hall, turned by about 8 degrees towards the point at the back, as the height picture shows it
    C = [(-13.6, -9.0), (12.4, -9.0), (8.6, 17.6), (-10.6, 17.6)]; H = [10.9, 11.0, 7.9, 7.8]; low = [8.7, 9.2, 6.6, 9.0]; mid = 8.4
    side_h = lambda i, t: (H[i] * (1 - t) + H[(i + 1) % 4] * t) - (1 - (2 * t - 1) ** 2) * ((H[i] + H[(i + 1) % 4]) / 2 - low[i])
    P = lambda i, t, o=0.: (np.array(C[i]) * (1 - t) + np.array(C[(i + 1) % 4]) * t) * (1 + o) - np.array([0, 2.]) * o
    m = np.array([-.8, 4.2]); T = np.linspace(0, 1, n)
    for i in range(4):
        for a, b in zip(T[:-1], T[1:]):
            p, q = P(i, a), P(i, b); u, v = P(i, a, .055), P(i, b, .055); ya, yb = side_h(i, a), side_h(i, b)
            # the wall under the edge
            f = [(p[0], -1.4, p[1]), (q[0], -1.4, q[1]), (q[0], yb - .1, q[1]), (p[0], ya - .1, p[1])]; nn = np.cross(np.subtract(f[3], f[0]), np.subtract(f[1], f[0])); out = np.array([(p + q)[0] / 2 - m[0], (p + q)[1] / 2 - m[1]])
            k = Skin((96, 44, 116), 'siding', 6) if i == 2 and .25 < (a + b) / 2 < .5 else S
            f = f if nn[0] * out[0] + nn[2] * out[1] < 0 else f[::-1]
            B.face(f, k)
            g = [(u[0], ya - .28, u[1]), (v[0], yb - .28, v[1]), (v[0], yb + .22, v[1]), (u[0], ya + .22, u[1])]; nn = np.cross(np.subtract(g[1], g[0]), np.subtract(g[3], g[0])); g = g if nn[0] * out[0] + nn[2] * out[1] > 0 else g[::-1]; B.face(g, E)
            s = [(u[0], ya - .28, u[1]), (v[0], yb - .28, v[1]), (q[0], yb - .12, q[1]), (p[0], ya - .12, p[1])]; nn = np.cross(np.subtract(s[1], s[0]), np.subtract(s[2], s[0])); B.face(s if nn[1] < 0 else s[::-1], E, where='near', tone=.85)
            prev = [(u, ya + .22), (v, yb + .22)]                                      # the shell, in rings towards the middle
            for z in (.33, .66, 1.):
                hh = lambda w, y: (w * (1 - z) + m * z, y * (1 - z) + mid * z - .55 * math.sin(z * math.pi) * (y - mid) / 3)
                cur = [hh(np.asarray(u), ya + .22), hh(np.asarray(v), yb + .22)]
                w = [(prev[0][0][0], prev[0][1], prev[0][0][1]), (prev[1][0][0], prev[1][1], prev[1][0][1]), (cur[1][0][0], cur[1][1], cur[1][0][1]), (cur[0][0][0], cur[0][1], cur[0][0][1])]
                w = w[:3] if z == 1 else w; nn = np.cross(np.subtract(w[1], w[0]), np.subtract(w[2], w[0])); B.face(w if nn[1] > 0 else w[::-1], G, where='near', plain=True)
                prev = cur
        f = [(P(i, t, .055)[0], side_h(i, t) + .22, P(i, t, .055)[1]) for t in (0, .5, 1)] + [(m[0], mid, m[1])]
        for tri in ((0, 1, 3), (1, 2, 3)): w = [f[k] for k in tri]; nn = np.cross(np.subtract(w[1], w[0]), np.subtract(w[2], w[0])); B.face(w if nn[1] > 0 else w[::-1], G, where='far', plain=True)
    W = Wall(B, C[2], C[1], 3.4, 7.6, S, far=False, near=False); L = W.L
    for t in (.3, .42, .54, .66): W.pane(L * t, L * t + .5, 3.6, 6.4, .05, (92, 92, 130), (True, 1))
    V = Wall(B, C[3], C[2], 0, 7, S, far=False, near=False); L = V.L; m = L * .625      # the purple wall with its cross
    V.quad(m - .13, m + .13, 2.5, 5.3, .06, E, where='both'); V.quad(m - .8, m + .8, 4.0, 4.26, .065, E, where='both')
    for k in range(8): v = k * math.pi / 4; B.beam(V.at(m + .5 * math.cos(v), 4.13 + .5 * math.sin(v), .08), V.at(m + .5 * math.cos(v + math.pi / 4), 4.13 + .5 * math.sin(v + math.pi / 4), .08), .07, .07, E, skip='be')
    V.quad(L * .29 - .22, L * .29 + .22, .2, 5.9, .03, CHARC, where='both'); V.pane(L * .29 - .16, L * .29 + .16, .3, 5.8, .05, (58, 66, 80), (True, 1), 'both')
    B.solid(ring(C)); return B


def chapel_porch(make):
    """The low offices and halls round the chapel, with a slatted timber edge and long windows."""
    S = Skin((230, 227, 219), 'siding', 6); st = style(skin=S, nf=1, y0=-.1, fh=3., frame=DARKE, canopy=Skin((128, 96, 70), 'timber'), sill=None, base=(Skin((176, 170, 158), 'plaster'), .3), steps=CONCRETE)
    B = make('chapelPorch'); P = [(-22.4, -15.2), (-9.3, -15.2), (-9.3, -18.), (-3.6, -18.), (-3.6, -15.8), (1.8, -15.8), (1.8, -19.6), (8.4, -19.6), (8.4, -13.2), (22.5, -13.2), (22.5, 6.2), (18.8, 6.2), (18.8, 14.), (12.5, 14.), (12.5, 17.8), (9.1, 17.8), (9.1, 14.), (13.3, -9.6), (-14.2, -9.6), (-14.5, -1.1), (-22.4, -1.1)]
    def f(a, b, na, nb, L):
        if -14 < a < 13 and -10 < b < 17 and not nb > .9: return '.'
        return '1w' * int(L / 6.2) + ('D' if (nb < -.5 and L > 12 and a < 0) or (na > .5 and L > 15) else 'w') if L > 6 else 'w' if L > 3.4 else '.'
    shellwalls(B, Polygon(P), f, st, 3.05); flat(B, Polygon(P), 3.05, .45, .3, Skin((236, 236, 230), 'plaster'), WHITEF, [(15, 18, -6, -3, .9), (-19, -16.5, -9, -6.5, .9)], 8, Skin((158, 154, 146), 'roof'))
    B.solid(P); return B


# ---------------------------------------------------------------- the low shops at the west end
def shops_w(make):
    """One storey towards University Blvd: broad coloured sign boards along the edge of a flat canopy, the shop windows in its shade; a brick block at the west end."""
    B = make('shopsW'); S = Skin((204, 194, 172), 'siding', 6); BR = Skin((138, 66, 50), 'brick'); PAN = Skin((214, 212, 204), 'siding', 7); top = 3.75; UND = Skin((126, 96, 72), 'timber')
    F = dict(blue=Skin((44, 74, 132), 'metal'), orange=Skin((206, 92, 48), 'metal'), black=Skin((46, 46, 50), 'metal'), sand=Skin((196, 176, 142), 'metal'), red=Skin((150, 34, 40), 'metal'), green=Skin((58, 96, 74), 'metal'), grey=Skin((150, 150, 146), 'metal'))
    P = [(-23., -13.4), (-.8, -13.4), (-.8, -9.4), (14.6, -9.4), (14.6, -6.6), (23.1, -6.6), (23.1, 11.4), (18.5, 11.4), (18.5, 13.6), (-23., 13.6)]
    dark = lambda c: c.rgb @ (.3, .59, .11) < 140
    def board(W, a, b, c, word, out=1.7, size=.46):
        """The shade roof of one shop with its sign board."""
        W.block(a, b, 2.72, 3.72, out - .12, out, c, 'flrtbk'); W.block(a, b, 3.3, 3.42, 0, out - .12, UND, 'b'); W.block(a, b, 3.5, 3.6, 0, out - .1, Skin((150, 146, 138), 'roof'), 't')
        word_length(word, size) < b - a and words(W, (a + b) / 2, 3.0, word, size, glow('white' if dark(c) else 'black', dark(c)), d=out + .02)
        if W.isfar: W.lay(a, b, 2.72, 3.72, c, d=out)
    for p, q in edges(P):
        W = Wall(B, p, q, -1.4, top, S); L = W.L; m = (p[0] + q[0]) / 2; north = W.n[1] < -.5
        if L < 3.4: W.done(); continue
        if north and m < -2:                                       # from the left (+a): two shops, then the brick block
            for a, b, c, w, i in ((.0, 6.3, 'black', 'PIZZA', 0), (6.3, 12.6, 'sand', 'BURGERS', 1)):
                for k in range(2): s = a + 3.15 * k; shop(W, s + .2, s + 2.95, .05, 2.6, panes=2 + i, frame=[DARKE, STEEL][i], door_at=k if k else None, transom=.5, base=.4, depth=.25, outside=.42 * (k == 0))
                board(W, a, b - .04, F[c], w)
            W.paint(12.6, L, -1.4, top, BR)
            for s, w in ((14., 2.4), (17.6, 1.5)): shop(W, s, s + w, .6 if w > 2 else .05, 2.5, panes=2, frame=DARKE, transom=0, base=0, depth=.2, lit='office', door_at=1 if w < 2 else None)
            W.block(16.6, 21.2, 2.75, 3.35, 0, .14, F['red'], 'flrtb'); words(W, 18.9, 2.88, 'BANKING', .34, glow('white'), d=.16)
            if W.isfar: W.lay(16.6, 21.2, 2.75, 3.35, F['red'], d=.2)
            sconce(W, 13.2, 2.4); sconce(W, 21.7, 2.4)
        elif north and m < 14:                                     # one big shop and a small one
            for a, b, c, w, n in ((.0, 11.6, 'blue', 'PHARMACY', 4), (11.6, L, 'orange', 'SUSHI', 1)):
                k = (b - a) / n
                for i in range(n): shop(W, a + k * i + .2, a + k * (i + 1) - .2, .05, 2.6, panes=3, frame=[STEEL, DARKE][n == 1], door_at=1 if i == n - 1 else None, transom=.5, base=.45, depth=.25, outside=.42 * (i % 2 == 0))
                board(W, a, b - .04, F[c], w, size=.56 if n > 1 else .46)
        elif north:
            for i, (c, w) in enumerate((('green', 'CAFE'), ('grey', 'KEYS'))): s = L / 2 * i; shop(W, s + .25, s + L / 2 - .25, .05, 2.6, panes=3, frame=[WHITEF, STEEL][i], door_at=1 + i, transom=.5, base=.4, depth=.25, outside=.42); board(W, s, s + L / 2 - .04, F[c], w, out=1.4)
        elif W.n[0] < -.5:                                         # Western Pkwy: brick at the corner, then pale panels
            W.paint(0, 1.3, -1.4, top, BR); W.paint(1.3, L, .5, top, PAN); n = 5; o = 5.6; k = (L - o - .3) / n
            for i in range(n): shop(W, o + .3 + k * i, o + k * (i + 1) - .3, .05, 2.6, panes=3, frame=[STEEL, WHITEF, DARKE][i % 3], door_at=(i % 3) if i % 2 else None, transom=.5, base=.5, depth=.2, outside=.5 * (i % 2 == 0), lit='office' if i == n - 1 else 'shop')
            for i, (c, w) in enumerate((('sand', 'BAGELS'), ('blue', 'PHONES'), ('red', 'NOODLES'), ('grey', 'TAILOR'))): a, b = o + k * i + .5, o + k * (i + 1) - .5; W.block(a, b, 2.8, 3.45, 0, .16, F[c], 'flrtb'); words(W, (a + b) / 2, 2.94, w, .38, glow('white' if dark(F[c]) else 'black', dark(F[c])), d=.18); W.isfar and W.lay(a, b, 2.8, 3.45, F[c], d=.2)
            shop(W, 1.9, 5.3, .9, 2.6, panes=3, frame=STEEL, transom=0, base=0, depth=.15, lit='office'); awning(W, o + k * 1 + .3, o + k * 2 - .3, 2.75, drop=.6, out=1.2, skin=Skin((44, 98, 72), 'plaster'))
            for s in (1.5, 3.5):                                   # bins in slatted boxes
                W.block(s, s + 1.8, -.4, 1.3, .25, 1.15, Skin((112, 82, 64), 'siding', 3), 'flr'); W.block(s - .04, s + 1.84, 1.3, 1.36, .2, 1.2, STEEL, 'flrt')
        else:
            n = max(1, round(L / 6.4)); k = L / n; W.paint(0, L, -9, .85, Skin((168, 162, 150), 'shingle', 4)); W.block(0, L, .85, .93, 0, .05, CONCRETE, 'ftb')
            if L < 5: sconce(W, 1.2, 2.5, power=.2)                # the step in the front towards the boulevard is no yard
            for j in range(n if L > 5 else 0):                                     # one yard behind the other: door and bins, grille and duct, a loading door
                a = k * j; g = level(W, a + k / 2)
                if j % 2: W.paint(a, a + k, .93, top, PAN)
                if j: W.quad(a - .02, a + .02, .93, top - .15, .006, S.tone(.6)); pipe(W, a + .12, g, top - .1)
                if j % 3 == 0:
                    door(W, a + .7, a + 1.7, .05, 2.15, [Skin((120, 116, 108), 'metal'), Skin((74, 88, 98), 'metal')][j % 2], frame=STEEL, light=False, style='flat'); sconce(W, a + 1.2, 2.5, power=.2); W.block(a + .4, a + 2., 2.3, 2.36, 0, .8, STEEL, 'flrtb'); bins(W, a + 2.5, 2, g)
                elif j % 3 == 1: louvre(W, a + .8, a + 2.4, 1.8, 2.8); duct(W, a + 3.3, 1.9, top + 1.1); W.block(a + 4.2, a + 5.0, 1.1, 1.9, 0, .28, STEEL.tone(.9), 'flrt')
                else:
                    u, v = a + 1., a + min(3.8, k - .8); W.hole(u, v, .05, 2.75, far=GALV); W.reveal(u, v, .05, 2.75, .2, S, 'lrt')
                    for i in range(7): W.B.face([W.at(u, .05 + i * .386, -.2), W.at(v, .05 + i * .386, -.2), W.at(v, .05 + (i + 1) * .386, -.17), W.at(u, .05 + (i + 1) * .386, -.17)], GALV, where='near', tone=1.06 if i % 2 else .94)
                    shelter(W, u - .2, v + .2, 2.95, out=1.3)
        W.paint(0, L, 3.6, top, Skin((150, 146, 138), 'metal')); W.done()
    flat(B, Polygon(P), top, .12, .14, Skin((132, 130, 124), 'metal'), WHITEF, [(-20, -15.5, 2.5, 6, .6), (2.5, 6, 6.5, 10.5, 1.1), (-10, -7, -1, 1.5, .8), (12, 14.5, -2, .5, .9)], 14, Skin((168, 165, 158), 'roof'))
    for a, b in ((-18, 9), (-3, 4), (9, 8), (18, 2)): unit(B, a, b, top + .14, (2.2, 1.4, 1.2))
    B.solid(P); return B
