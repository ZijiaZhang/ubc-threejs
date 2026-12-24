"""The ten house types and the garage. Each function receives a Builder whose
survey is done (A along the street, D deep, eave, ridge, form, axis measured in
2016) and adds roofs, walls, openings and trim. m is +1 or -1 and mirrors the
front, B.rng is seeded with the survey number."""
import math
from style import *


def trims(B, white=WHITE):
    k = jitter(B.rng, white, 3); return (*k, PLASTER)


def main_roof(B, d1=None, a0=None, a1=None, over=.5, **kw):
    """The measured roof; the front may stand back from the measured line."""
    a0 = -B.A / 2 if a0 is None else a0; a1 = B.A / 2 if a1 is None else a1; d1 = B.D / 2 if d1 is None else d1
    kw.setdefault('hipcap', B.capd if B.form == 'hip' else 0.)
    return B.body('main', a0, a1, -B.D / 2, d1, B.form, B.eave, B.ridge, B.axis, over, **kw)


def pitch(B): return (B.ridge - B.eave) / max(1., (B.D if B.axis == 'a' else B.A) / 2) if B.form != 'flat' else 0.


def rest(B, name='main', sizes=((1.1, 1.35),), every=3.3, sides=('right', 'left', 'back'), skip=(), **k):
    for s in sides: B.fill(name, s, sizes=sizes, every=every * (.86 if s == 'back' else 1.), chance=.9 if s == 'back' else .72, skip=skip, **k)
    if B.form == 'gable':
        for s in (('right', 'left') if B.axis == 'a' else ('front', 'back')): B.gable_window(name, s, *sizes[0], **k)


def stack_at(B, m, fin, w=.95, k=.65, up=1.1, end=True, **kw):
    """A chimney at the gable end (outside the wall) or through the roof."""
    b = B.house['main']; a0, a1, d0, d1 = b.local; o = b.over
    if end and B.axis == 'a' and B.form in ('gable', 'gambrel'):
        a = (a1 - o[RIGHT] + k / 2 - .05) if m > 0 else (a0 + o[LEFT] - k / 2 + .05); d = (d0 + d1) / 2 + B.rng.uniform(-.8, .3) * 1.2
        for q in B.house['main'].holes.get(RIGHT if m > 0 else LEFT, [])[:]:
            u = q['a'] + q['t'] * q['s']; v = float((u - B.fr.c) @ B.fr.f)
            if abs(v - d) < w / 2 + q['w'] / 2 + .25: B.house['main'].holes[RIGHT if m > 0 else LEFT].remove(q)
        wide = w * 1.55 if kw.pop('shoulder', True) else None
        B.stack(a, d, k, w, B.ridge + up, fin, **kw)
        if wide:
            y = B.F + 2.2 + B.rng.uniform(0, .6); B.extra.append(lambda soup, near_: near_ and soup.box(np.r_[B.fr.at(a - k / 2 if m > 0 else a - k / 2, d - wide / 2)[0], B.base, B.fr.at(a - k / 2, d - wide / 2)[1]][[0, 1, 2]], np.array([B.fr.r[0], 0, B.fr.r[1]]) * k, np.array([B.fr.f[0], 0, B.fr.f[1]]) * wide, (0, y - B.base, 0), fin, 'uUvVW'))
    else:
        a = m * B.A * B.rng.uniform(.12, .3) if B.axis == 'a' else B.rng.uniform(-.6, .6); d = B.rng.uniform(-.12, .05) * B.D if B.axis == 'a' else -m * B.D * .2
        B.stack(a, d, w, k, B.ridge + up * .8, fin, bottom=B.eave - .5, **kw)


# 1 ---------------------------------------------------------------------------
def stucco(B, m):
    r = B.rng; c = jitter(r, pick(r, STUCCO)); B.fascia = B.gutter = trims(B); B.soffit = shaded(B.fascia, .92); B.t = .2
    B.roof = Roofing(r, pick(r, ('asphalt', 'shake', 'tile'), (5, 3, 4)))
    B.storeys(B.eave, B.t); wall = ink(c, CLAD, 6); B.skin = Skin([(B.F - .1, ink(rgb(c, .82), CLAD, 6)), (1e4, wall)]); trim = trims(B, (228, 222, 208))
    B.sash = Sash((230, 228, 220), trim, .13, bars=(3, 1), kind='transom', sill=trim, depth=.08, glass=((56, 66, 72), (66, 76, 80)))
    A, D = B.A, B.D; back = min(1.7, max(.0, D * .12)) if D > 9.5 else 0.; p = pitch(B); two = B.n > 1
    main_roof(B, D / 2 - back, over=.6); f = D / 2 - back
    wa = float(np.clip(A * .37, 4.6, 6.8)); rise = min(wa / 2 * max(p, .3), max(.1, B.ridge - B.eave - .1)); a1 = m * (A / 2 - .25); a0 = a1 - m * wa
    front = A > 11 and back > .5
    if front:
        low = two and r.random() < .3; ev = B.floors[1] - .15 if low else B.eave - .14
        B.body('wing', a0, a1, -D * .1, D / 2, 'hip' if B.form != 'gable' or r.random() < .5 else 'gable', ev, ev + rise, 'd', .55)
        g = B.car(.62) and B.drive('wing', 'front', (a0 + a1) / 2, garage(ink(rgb((222, 218, 208)), CLAD, 0) if r.random() < .6 else (*rgb((116, 100, 86)), PLASTER), trim, casing=trim), min(4.9, wa - 1.6), 2.15)
        for i in range(B.n if not low else 1):
            if i == 0 and g: continue
            B.put('wing', 'front', (a0 + a1) / 2, B.head(i) - 1.5, 2.3, 1.5, kind='pair', bars=(2, 3))
        if not low and wa > 5: B.fill('wing', 'right' if m > 0 else 'left', sizes=((1., 1.4),), every=3.4, chance=.5)
    # Entry bay with a tall window over the double door
    e = (a0 - m * 2.1) if front else -m * A * .06 if A > 12 else m * (A / 2 - 2.5)
    if two and A > 10:
        B.body('entry', e - 1.55, e + 1.55, 0, f + .55, 'gable' if r.random() < .6 else 'hip', B.eave - .3, B.eave - .3 + min(1.55 * .55, B.ridge - B.eave), 'd', .35); host = 'entry'
    else: host = 'main'
    leaf = (*pick(r, ((112, 74, 48), (92, 54, 40), (58, 62, 60), (226, 222, 212))), PLASTER)
    o = B.entry(host, 'front', e, door(leaf, trim, trim, .12, 'lite', side=trim, double=False), 1.7, 2.15, 2.6, 1.5, (158, 152, 142, 0), rails=dict(finish=(38, 38, 38, 2)) if r.random() < .5 else None)
    if o and two: B.put(host, 'front', e, B.floors[1] + .35 if host == 'entry' else B.head(1) - 1.35, 1.35, 1.7 if host == 'entry' else 1.3, bars=(3, 3), kind='fixed')
    if o and r.random() < .55 and back > .5:
        y = B.F + 2.62; q = f + (.55 if host == 'entry' else 0); B.body('porch', e - 1.75, e + 1.75, q - .6, min(q + 1.5, D / 2 + .5), 'flat', y + .22, y + .22, solid=False, t=.3, under=True, roof=Roofing(r, 'felt'), fascia=trim, soffit=trim, gutter=None)
        for s in (-1, 1): B.extra.append(lambda soup, near_, s=s, y=y, q=q: column(soup, B.fr.at(e + s * 1.45, min(q + 1.2, D / 2 + .2)), B.F - .05, y - .05, .14, trim, near_))
        for s in (-1, 1): B.extra.append(lambda soup, near_, s=s, q=q: near_ and soup.box(np.r_[B.fr.at(e + s * 1.45 - .22, min(q + 1.2, D / 2 + .2) - .22)[0], B.gy(e, D / 2) - .4, B.fr.at(e + s * 1.45 - .22, min(q + 1.2, D / 2 + .2) - .22)[1]], np.array([B.fr.r[0], 0, B.fr.r[1]]) * .44, np.array([B.fr.f[0], 0, B.fr.f[1]]) * .44, (0, B.F - .04 - B.gy(e, D / 2) + .4, 0), trim, 'uUvVW'))
    # The open part of the front, with a bay that has its own little roof
    u0, u1 = B.range('main', 'front'); other = (e + 1.7, u1) if m > 0 else (u0, e - 1.7); u0, u1 = (u0, e - (1.9 if host == 'entry' else 1.3)) if m > 0 else (e + (1.9 if host == 'entry' else 1.3), u1); w = u1 - u0; c0 = (u0 + u1) / 2
    if not front and other[1] - other[0] > 1.7:
        for i in range(B.n): B.put('main', 'front', sum(other) / 2, B.head(i) - 1.5, min(2.1, other[1] - other[0] - .7), 1.5, kind='pair', bars=(2, 3))
    if w > 2.4:
        bay = w > 3.4 and B.D / 2 + .3 - f + .5 > .8 and r.random() < .6
        if bay:
            top = B.floors[0] + 2.45; bw = min(w - .6, 3.2); B.body('bay', c0 - bw / 2 - .15, c0 + bw / 2 + .15, f - 1.6, f - .6 + .95, 'hip', top + .1, top + .62, 'a', .15, roof=Roofing(r, 'metal') if r.random() < .5 else None, t=.12, gutter=None)
            B.put('bay', 'front', c0, B.F + .55, bw - .7, 1.62, kind='triple')
        for i in range(B.n):
            if bay and i == 0: continue
            n = 2 if w > 5 else 1
            for k in range(n): B.put('main', 'front', u0 + w * (k + .5) / n, B.head(i) - 1.5, min(2.2, w / n - .8), 1.5, kind='pair', bars=(2, 3)) or B.put('main', 'front', u0 + w * (k + .5) / n, B.head(i) - 1.2, min(1.4, w / n - .8), 1.2)
    rest(B, sizes=((1.4, 1.4), (1.1, 1.4), (1.8, 1.4)))
    if two:
        for b in ('main', 'wing', 'entry'):
            if b in B.house.index and not (b == 'wing' and front and low): B.belts(b, B.floors[1] - .3, .2, .045, trim)
    if r.random() < .3: B.corners('main', trim, .36, .03, quoin=.42)
    if r.random() < .72: stack_at(B, -m, ink(rgb(c, .97), CLAD, 6), 1.2, .8, .9, end=False)
    B.roofbits('main', 3, int(r.integers(0, 3))); B.spouts(B.gutter)


# 2 ---------------------------------------------------------------------------
def colonial(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .18; white = trims(B); B.fascia = B.gutter = white; B.soffit = shaded(white, .93)
    B.roof = Roofing(r, pick(r, ('asphalt', 'shake'), (7, 3))); B.storeys(B.eave, B.t, knee=B.form == 'gable' and pitch(B) > .5)
    brick = r.random() < .16; c, look = pick(r, (((150, 164, 174), 0), ((232, 232, 226), 0), ((224, 214, 188), 6), ((188, 196, 190), 0), ((206, 204, 190), 2), ((128, 142, 150), 2), ((214, 206, 176), 0)), (4, 5, 3, 2, 2, 2, 2))
    if brick: c, wall = (142, 82, 66), (142, 82, 66, BRICK)
    else: c = jitter(r, c); wall = ink(c, CLAD, look)
    B.skin = Skin([(B.F - .16, (138, 134, 126, 0)), (1e4, wall)])
    shut = (*pick(r, ((36, 37, 40), (44, 58, 52), (52, 62, 78), (92, 40, 40), (62, 66, 70))), PLASTER) if r.random() < .75 else None
    n = 3 if A <= 13.2 else 5 if A < 18.5 else 7; w, h = (.95, 1.5) if n > 3 else (1.1, 1.5)
    B.sash = Sash((238, 238, 234), white, .1, bars=(3, 2, True) if r.random() < .6 else (3, 2, False), kind='hung', sill=white, shutters=shut, glass=((54, 62, 68), (64, 72, 76)))
    side = 0.
    if A > 16.5 and r.random() < .7: side = 3.9
    a0, a1 = (-A / 2 + (side if m > 0 else 0), A / 2 - (side if m < 0 else 0)); main_roof(B, a0=a0, a1=a1, over=(.4, .25, .4, .25) if B.form == 'gable' and B.axis == 'a' else .4)
    mid = (a0 + a1) / 2; u0, u1 = B.range('main', 'front'); L = u1 - u0
    if side:
        s0, s1 = (-A / 2, a0 + .6) if m > 0 else (a1 - .6, A / 2); top = B.F + 2.72
        B.body('side', s0, s1, -D * .34, D * .3, 'flat', top + .5, top + .5, over=0, parapet=.42, coping=white, roof=Roofing(r, 'felt'), t=.2)
        for q in ('front', 'back'): B.put('side', q, (s0 + s1) / 2 - m * .3, B.F + .7, 2.2, 1.5, kind='triple', shutters=False)
        B.fill('side', 'left' if m > 0 else 'right', floors=B.floors[:1], every=2.6, sizes=((1., 1.5),), shutters=False); B.belts('side', top - .1, .16, .06, white)
    x = [u0 + L * (i + .5) / n for i in range(n)]
    hood_w = 2.3
    o = B.entry('main', 'front', mid, door((*pick(r, ((122, 34, 34), (38, 40, 42), (44, 66, 58), (232, 230, 222), (110, 70, 44))), PLASTER), white, white, .16, 'six', side=white if n == 3 or L > 12 else None), 1.8 if n == 3 or L > 12 else 1.05, 2.15, 2.2, 1.4, pick(r, ((146, 92, 74, 7), (150, 146, 138, 0))), rails=dict(finish=(36, 36, 37, 2)) if r.random() < .5 else None)
    for i in range(B.n):
        for k, q in enumerate(x):
            if B.knee > .75: B.put('main', 'front', q, B.eave - B.t - .3 - .55, w, .55, kind='fixed', bars=(3, 1), shutters=False)   # eyebrow windows under the eave
            if i == 0 and abs(q - mid) < 1.6: continue
            B.put('main', 'front', q, B.head(i) - h, w, h) or B.put('main', 'front', q, B.head(i) - 1.05, w, 1.05)
    if o:
        y = B.F + 2.42; f = D / 2 - .4; kind = pick(r, ('gable', 'flat', 'hip')); B.body('hood', mid - hood_w / 2, mid + hood_w / 2, f - .4, f + .92, kind, y + .24, y + .24 + (0 if kind == 'flat' else .62), 'd', solid=False, t=.24, under=True, fascia=white, soffit=white, gutter=None, roof=Roofing(r, 'felt') if kind == 'flat' else None)
        for s in (-1, 1): B.extra.append(lambda soup, near_, s=s, y=y: column(soup, B.fr.at(mid + s * (hood_w / 2 - .22), f + .72), B.F - .02, y + .02, .1, white, near_))
        if kind == 'flat' and r.random() < .6: B.extra.append(lambda soup, near_, y=y: near_ and rail(soup, [np.r_[B.fr.at(mid + p * (hood_w / 2 - .08), f + q)[0], y + .24, B.fr.at(mid + p * (hood_w / 2 - .08), f + q)[1]] for p, q in ((-1, 0), (-1, .85), (1, .85), (1, 0))], white, True, .7))
    if B.form == 'gable' and B.axis == 'a' and B.ridge - B.eave > 2.3:
        k = 3 if L > 11 else 2; run = (B.ridge - B.eave) / (D / 2)
        for i in range(k):
            B.dormer(f'dormer{i}', mid + (i - (k - 1) / 2) * L / (k + .4), 1.7, D / 2 - 1.4, 1.42, 'gable', .62, .15, .12, ww=.82)
    rest(B, sizes=((w, h),), shutters=False)
    if not brick and look != 6: B.corners('main', white, .12)
    if not brick: B.belts('main', B.F - .2, .14, .035, white)
    B.belts('main', B.eave - B.t - .2 if B.form == 'hip' else B.floors[-1] - .22, .18, .035, white)
    if r.random() < .82: stack_at(B, m if not side else m, (142, 80, 66, BRICK), 1.15, .62, 1.1, pots=int(r.integers(1, 3)))
    B.roofbits('main', 2); B.spouts(B.gutter)


# 3 ---------------------------------------------------------------------------
def ranch(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .2; white = trims(B); B.fascia = B.gutter = white if r.random() < .75 else (*rgb((94, 78, 64)), PLASTER); B.soffit = shaded(white, .92)
    B.roof = Roofing(r, pick(r, ('asphalt', 'shake', 'felt') if B.form != 'flat' else ('felt',), (6, 4, 0) if B.form != 'flat' else None)); B.storeys(B.eave, B.t, rise=.4)
    c = jitter(r, pick(r, ((233, 233, 228), (138, 156, 170), (112, 92, 78), (204, 198, 180), (150, 158, 150), (226, 214, 176)), (6, 2, 3, 3, 2, 2))); look = pick(r, (1, 6, 3), (6, 3, 1)); base = pick(r, ((150, 92, 76, BRICK), ink((158, 142, 124), CLAD, 5), (172, 120, 96, BRICK), (222, 218, 208, BRICK)), (4, 3, 2, 2))
    sill = B.F + .78 if r.random() < .65 else B.F - .14; B.skin = Skin([(B.F - .14, (140, 136, 128, 0)), (sill, base), (1e4, ink(c, CLAD, look))]); plain = Skin([(B.F - .14, (140, 136, 128, 0)), (1e4, ink(c, CLAD, look))])
    fr = pick(r, ((236, 236, 232), (150, 150, 148), (88, 72, 60)), (6, 2, 2)); B.sash = Sash(fr, white if r.random() < .5 else None, .08, kind='pair', sill=white, depth=.07, glass=((58, 68, 74), (70, 80, 84)), shutters=None if (A * 100) % 1 < .62 else (*pick(np.random.default_rng(int(A * 1000)), ((64, 76, 84), (92, 40, 40), (52, 66, 54), (232, 230, 222))), PLASTER))
    deep = 1.9 if D > 10.5 and A > 12 else .8; ends = .8 if B.form == 'hip' else .6
    main_roof(B, over=(deep, ends, .7, ends) if B.axis == 'a' else (deep, .7, ends, .7)); u0, u1 = B.range('main', 'front'); f = D / 2
    e = m * A * r.uniform(-.02, .1); gar = False
    if deep > 1:
        w1 = float(np.clip(A * .34, 4.4, 7)); a1 = m * A / 2
        B.ghost('room', 'main', a1 - m * w1, a1, f - 3.2, f, (.75, ends, 0, ends) if (m > 0) else (.75, ends, 0, ends), B.skin); q = 'room'; ru = B.range('room', 'front') if False else (min(a1 - m * w1, a1) + (ends if m < 0 else ends), max(a1 - m * w1, a1) - (ends if m > 0 else ends))
        rc = (ru[0] + ru[1]) / 2; gar = B.car(.42) and B.drive('room', 'front', rc, garage(ink(rgb(c, 1.02), CLAD, 0) if r.random() < .5 else (*white[:3], 0), white, lights=r.random() < .5, casing=white), min(4.8, ru[1] - ru[0] - .5), 2.1)
        if not gar: B.put('room', 'front', rc, B.head() - 1.35, min(2.4, ru[1] - ru[0] - .7), 1.35, kind='picture')
        if r.random() < .8:
            other = -m * A / 2
            for i in range(3): x = other + m * (.5 + i * (abs(other) + e * m - .5) / 2.4); B.extra.append(lambda soup, near_, x=x: post(soup, B.fr.at(x, f - .35), B.gy(x, f - .35) - .3, float(B.house['main'].y(B.fr.at(x, f - .35))) - B.t - .01, .12, white, near_))
        e = a1 - m * (w1 + 1.1)
    leaf = (*pick(r, ((122, 34, 34), (52, 74, 92), (110, 70, 44), (232, 230, 222), (66, 92, 78))), PLASTER)
    o = B.entry('main', 'front', e, door(leaf, white, white, .09, pick(r, ('lite', 'slot', 'six')), side=white if r.random() < .6 else None), 1.65, 2.1, 2.2, 1.1, (152, 146, 136, 0))
    # A picture window and two smaller groups on the long front
    lo, hi = (u0, e - 1.2) if m > 0 else (e + 1.2, u1); w = hi - lo
    if w > 2.6: B.put('main', 'front', lo + w * (.62 if m > 0 else .38) if w < 9 else e - m * 4.4, B.head() - 1.6, min(3.0, w * .5), 1.6, kind='picture', sill=.1)
    if w > 5.6: B.put('main', 'front', lo + w * (.17 if m > 0 else .83) if w < 9 else e - m * 8., B.head() - 1.1, min(1.7, w * .24), 1.1)
    for q in np.arange(11.2, w - .6, 3.3): B.put('main', 'front', e - m * (q + 1.2), B.head() - 1.1, 1.5 if int(q) % 2 else 1.1, 1.1)
    if deep <= 1:
        lo, hi = (e + 1.2, u1) if m > 0 else (u0, e - 1.2); w = hi - lo
        if w > 2.2: B.put('main', 'front', (lo + hi) / 2, B.head() - 1.2, min(2.0, w * .5), 1.2)
    if B.n > 1:
        for q in np.arange(u0 + 1.6, u1 - 1, 3.3): B.put('main', 'front', q, B.head(1) - 1.2, 1.5, 1.2)
    rest(B, sizes=((1.5, 1.1), (1.1, 1.1), (1.9, 1.3)), every=3.6, shutters=False)
    paint = pick(r, ((226, 224, 218, BRICK), ink(rgb(c, .96), CLAD, 6), ink((150, 140, 126), CLAD, 5), (146, 86, 70, BRICK)), (4, 2, 2, 2))
    if r.random() < .45 and B.slab_stack(paint, r.uniform(1.5, 2.1), B.ridge + .45): pass
    elif r.random() < .8: stack_at(B, -m if gar else m * (1 if r.random() < .5 else -1), pick(r, ((222, 219, 210, BRICK), (146, 86, 70, BRICK), ink((150, 140, 126), CLAD, 5))), 1.5, .7, .75, shoulder=False)
    B.roofbits('main', 3, int(r.random() < .4)); B.spouts(B.gutter)


# 4 ---------------------------------------------------------------------------
def tudor(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .2; wood = (*pick(r, ((58, 44, 38), (48, 40, 36), (62, 84, 112), (74, 52, 40)), (6, 4, 1, 3)), TIMBER); B.fascia = shaded(wood, 1.05); B.soffit = shaded(wood, 1.3); B.gutter = (*rgb(wood[:3], 1.1), METAL)
    B.roof = Roofing(r, pick(r, ('shake', 'asphalt'), (5, 5))); B.storeys(B.eave, B.t, knee=True)
    plaster = ink(jitter(r, pick(r, ((226, 218, 200), (232, 224, 204), (214, 204, 184)))), CLAD, 6); low = pick(r, ((140, 82, 66, BRICK), (128, 74, 62, BRICK), ink((150, 142, 130), CLAD, 4), plaster), (5, 3, 2, 3))
    two = B.n > 1; split = B.floors[1] - .2 if two else B.F + 2.55; sill = B.F + .8 if not two and r.random() < .5 else split; B.skin = Skin([(B.F - .1, (120, 112, 104, 0)), (sill, low), (1e4, plaster)])
    fr = pick(r, ((44, 38, 34), (232, 228, 216)), (6, 4)); B.sash = Sash(fr, wood, .11, bars=(3, 5, True), kind='pair', sill=wood, depth=.09, fw=.05, glass=((52, 58, 60), (62, 66, 64)))
    back = .9 if D > 9 else 0.; steep = 1.12 if pitch(B) < .8 else 1.25; main_roof(B, D / 2 - back, over=(.4, .35, .4, .35), **(dict(clipped=min(1.1, (B.ridge - B.eave) * .3)) if B.form == 'gable' and r.random() < .35 and B.ridge - B.eave > 2.5 else {})); f = D / 2 - back

    def gable(name, a, w, d1, peak, inset_=0.):
        ev = max(peak - w / 2 * steep, B.F + 2.35 + B.t); b = B.body(name, a - w / 2, a + w / 2, -D * .05, d1, 'gable', ev, peak, 'd', (.35, .3, .1, .3), gutter=None if w < 4 else B.gutter)
        return ev, b
    top = B.ridge - .12; w1 = float(np.clip(A * .4, 4.4, 7.2)); a = m * (A / 2 - w1 / 2 - .3); ev, b = gable('gable', a, w1, D / 2, top)
    for i, y in enumerate(B.floors):
        h = 1.4; B.put('gable', 'front', a, min(y + 2.1, ev + (w1 / 2 - 1.3) * steep - .35 if i == B.n - 1 else 1e9) - h, 2.2 if i == 0 else 1.9, h, kind='triple' if i == 0 else 'pair', bars=(3, 5))
    peakw = B.put('gable', 'front', a, max(B.attic + .55, B.floors[-1] + 2.9), .7, .9, kind='fixed', bars=(3, 4)) or B.put('gable', 'front', a, B.floors[-1] + 2.75, .5, .6, kind='fixed', bars=(2, 3))
    second = A > 12.5
    if second:
        w2 = w1 * r.uniform(.55, .72); a2 = -m * (A / 2 - w2 / 2 - r.uniform(.6, 1.6)); pk = min(top - .3, B.eave + w2 / 2 * steep + .35); gable('gable2', a2, w2, f + r.uniform(.15, .5), pk)
        for i in range(B.n): B.put('gable2', 'front', a2, B.floors[i] + 2.05 - 1.3, min(1.5, w2 - 1.6), 1.3, bars=(3, 5)) or B.put('gable2', 'front', a2, B.floors[i] + .75, .85, 1.1, kind='fixed', bars=(3, 5))
    e = a - m * (w1 / 2 + 1.35); leaf = (*pick(r, ((92, 58, 38), (74, 46, 34), (112, 40, 36))), TIMBER)
    o = B.entry('main', 'front', e, door(leaf, wood, wood, .16, 'plank'), 1.05, 2.1, 2., 1.3, pick(r, ((140, 86, 70, BRICK), ink((146, 138, 128), CLAD, 5))))
    if o:
        y = B.F + 2.35; B.body('hood', e - 1.15, e + 1.15, f - .9, min(f + 1.0, D / 2 + .5), 'gable', y + .1, y + .1 + 1.15 * 1.05, 'd', solid=False, t=.16, under=True, gutter=None)
        for s in (-1, 1): B.extra.append(lambda soup, near_, s=s, y=y: post(soup, B.fr.at(e + s * .95, min(f + .75, D / 2 + .3)), B.F - .1, y + .2, .16, wood, near_, fr=B.fr))
    u0, u1 = B.range('main', 'front'); lo, hi = (u0, e - 1.3) if m > 0 else (e + 1.3, u1)
    if second: lo, hi = (max(lo, a2 + w2 / 2 + .2), hi) if m > 0 else (lo, min(hi, a2 - w2 / 2 - .2))
    if hi - lo > 1.6:
        for i in range(B.n): B.put('main', 'front', (lo + hi) / 2, B.head(i) - 1.35, min(2.2, hi - lo - .7), 1.35, kind='triple' if hi - lo > 3 else 'pair')
    rest(B, sizes=((1.5, 1.3), (1.2, 1.3)), every=3.4)
    if B.knee > .8 or (not two and B.form == 'gable' and B.axis == 'a' and B.ridge - B.eave > 3):
        run = pitch(B)
        for i, q in enumerate((lo + hi) / 2 + np.array([0.]) if hi - lo > 1.5 else []):
            B.dormer(f'dormer{i}', q, 1.95, f - 1.3, 1.25, 'gable', 1.0, .2, .13, ww=1.05, kind='pair')
    # Timber framing over the ground floor
    def frame(name, side, y0, top, every=.62):
        q, aa, t, n, l = B.house.wall(name, B.edge(name, side)); rows = [(-.1, y0 + .1, l + .1, y0 + .1)]; k = max(2, int(l / every)); hs = [h['rect'].bounds for h in B.house[name].holes.get(B.edge(name, side), [])]
        for i in range(k + 1):
            s = l * i / k; s = min(max(s, .07), l - .07); rows.append((s, y0, s, top))
        for y in (y0 + 1.0, y0 + 2.55):
            if y < top - .3: rows.append((-.1, y, l + .1, y))
        if l > 3 and top > y0 + 2:
            for s, z in ((.07, 1), (l - .07, -1)): rows.append((s, y0 + 1., s + z * 1.05, y0 + .12)); rows.append((s, y0 + 1.1, s + z * 1.05, y0 + 2.5))
        B.boards(name, side, rows, wood, .15, .03, far=side == 'front')
    y0 = split if two else (ev - .1 if ev > B.F + 2.4 else B.F + 2.55)
    frame('gable', 'front', y0, top + 1)
    if second: frame('gable2', 'front', y0, top + 1)
    if two: frame('main', 'front', y0, B.eave + 1); [frame('main', s, y0, B.ridge + 1, .75) for s in ('left', 'right')]
    elif B.form == 'gable' and B.axis == 'a': [frame('main', s, max(split, B.eave - B.t), B.ridge + 1, .75) for s in ('left', 'right')]
    if r.random() < .9: stack_at(B, -m, (136, 78, 64, BRICK), 1.25, .75, 1.3, pots=2)
    B.roofbits('main', 1); B.spouts(B.gutter, 3)


# 5 ---------------------------------------------------------------------------
def cottage(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .16; white = trims(B, (236, 232, 220)); B.fascia = white if r.random() < .6 else (*pick(r, ((92, 40, 38), (66, 54, 46), (54, 66, 62))), PLASTER); B.gutter = B.fascia; B.soffit = shaded(B.fascia, .93)
    B.roof = Roofing(r, 'asphalt', pick(r, ((112, 72, 66), None), (3, 6))) if r.random() < .62 else Roofing(r, 'shake'); B.storeys(B.eave, B.t, knee=True)
    c, look = pick(r, (((236, 222, 176), 6), ((214, 206, 190), 6), ((226, 220, 204), 6), ((112, 44, 42), 2), ((196, 202, 196), 2), ((224, 220, 206), 0)), (4, 4, 4, 3, 2, 2)); c = jitter(r, c); wall = ink(c, CLAD, look)
    B.skin = Skin([(B.F - .1, (134, 128, 118, 0)), (1e4, wall)]); shut = (*pick(r, ((66, 92, 96), (92, 40, 38), (58, 74, 58), (52, 54, 60))), PLASTER) if r.random() < .5 else None
    B.sash = Sash(pick(r, ((238, 236, 228), (60, 74, 70)), (8, 2)), white, .09, bars=(4, 2, True), kind='pair', sill=white, shutters=shut, glass=((56, 62, 64), (66, 72, 72)))
    kw = dict(clipped=min(1.3, (B.ridge - B.eave) * .28)) if B.form == 'gable' and r.random() < .45 and B.ridge - B.eave > 2 else {}
    main_roof(B, over=(.35, .2, .35, .2) if B.form == 'gable' and B.axis == 'a' else .32, **kw); f = D / 2 - .35; u0, u1 = B.range('main', 'front'); run = pitch(B); rise = B.ridge - B.eave
    # The entrance gablet, steep and a little in front
    a = m * r.uniform(.04, .2) * A; w = r.uniform(2.7, 3.5); peak = min(B.ridge - .25, B.F + 2.3 + w / 2 * 1.35 + (.5 if B.n > 1 else 0)); ev = max(peak - w / 2 * 1.35, B.F + 1.75)
    B.body('gablet', a - w / 2, a + w / 2, f - 2.2, D / 2 + .42, 'gable', ev, peak, 'd', (.16, .16, .1, .16), gutter=None)
    leaf = (*pick(r, ((92, 40, 38), (66, 92, 96), (110, 72, 46), (58, 74, 58), (206, 158, 60))), PLASTER); B.entry('gablet', 'front', a, door(leaf, white, white, .13, 'plank'), 1.0, 2.05, 2., 1.1, pick(r, ((142, 88, 72, BRICK), ink((146, 138, 128), CLAD, 5))))
    B.put('gablet', 'front', a, B.F + 2.55, .5, .6, kind='fixed', bars=(2, 2), shutters=False, margin=.05)
    for lo, hi in ((u0, a - w / 2 - .1), (a + w / 2 + .1, u1)):
        L = hi - lo; n = max(1, round(L / 3.4))
        if L < 1.7: continue
        for i in range(B.n):
            for k in range(n): B.put('main', 'front', lo + L * (k + .5) / n, B.head(i) - 1.3, min(1.7, L / n - 1.), 1.3) or B.put('main', 'front', lo + L * (k + .5) / n, B.head(i) - 1., min(1.1, L / n - .5), 1., shutters=False)
        if B.axis == 'a' and rise > 2.4 and L > 2.6:
            B.dormer(f'dormer{int(lo > a)}', (lo + hi) / 2, 1.95, f - 1.0, 1.25, pick(r, ('gable', 'shedf', 'hip')), .85, .17, .12, ww=1.08, kind='pair', bars=(2, 2))
    rest(B, sizes=((1.2, 1.25), (.9, 1.2)), every=3.4, shutters=False)
    if r.random() < .9: stack_at(B, -m if r.random() < .6 else m, pick(r, ((142, 80, 66, BRICK), wall if look == 6 else (150, 92, 78, BRICK), ink((150, 140, 126), CLAD, 4))), 1.15, .65, 1., pots=int(r.integers(1, 3)))
    if look != 6: B.corners('main', white, .1)
    B.roofbits('main', 1); B.spouts(B.gutter, 3)


# 6 ---------------------------------------------------------------------------
def midcentury(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .22; white = trims(B, (228, 226, 216)); B.fascia = white if r.random() < .6 else (*rgb((82, 66, 54)), TIMBER); B.gutter = B.fascia; B.soffit = (176, 142, 104, TIMBER) if r.random() < .6 else shaded(white, .9)
    B.roof = Roofing(r, pick(r, ('asphalt', 'shake', 'felt'), (6, 3, 1.5)) if B.form != 'flat' else 'felt'); B.storeys(B.eave, B.t, rise=.25)
    c, look = pick(r, (((236, 234, 216), 1), ((150, 158, 166), 3), ((146, 118, 90), 3), ((198, 196, 184), 6), ((116, 122, 116), 3), ((204, 178, 136), 1)), (4, 3, 3, 3, 2, 1)); c = jitter(r, c); up = ink(c, CLAD, look); low = pick(r, (ink((158, 142, 124), CLAD, 4), ink((150, 142, 132), CLAD, 5), (148, 92, 76, BRICK), ink((214, 210, 198), CLAD, 6)), (4, 3, 3, 3)); two = B.n > 1
    B.skin = Skin([(B.F - .1, (136, 132, 124, 0)), (B.floors[1] - .12 if two else B.F + r.choice([.0, .9]), low), (1e4, up)]); frame = pick(r, ((232, 232, 228), (120, 118, 114), (84, 66, 52)))
    B.sash = Sash(frame, None, kind='picture', depth=.08, sill=(*frame, PLASTER), glass=((56, 66, 72), (64, 76, 82))); wide = 1.0 if B.form != 'hip' else .8
    o_ = (1.2, .7, .9, .7) if B.axis == 'a' else (1.3, .8, .9, .8); main_roof(B, over=o_ if D > 8.5 else .6); u0, u1 = B.range('main', 'front'); L = u1 - u0; f = D / 2 - o_[0] if D > 8.5 else D / 2 - .6
    # A wall of glass on one half, a band on the other
    top = B.floors[-1]; e = -m * L * r.uniform(.02, .14); wg = min(L * .42, 6.4); gc = m * (L / 2 - wg / 2 - .5) + (u0 + u1) / 2; deck = top - B.gy(gc, D / 2 + 1) > 1.4
    high = B.head(B.n - 1)
    B.put('main', 'front', gc, top + .12, wg, high - top - .12 + (.2 if B.form == 'gable' and B.axis == 'd' else 0), kind='grid') or B.put('main', 'front', gc, top + .7, wg * .8, high - top - .7, kind='grid')
    if B.form == 'gable' and B.axis == 'd' and B.ridge - B.eave > .9:
        for s in (-1, 1): B.put('main', 'front', s * .95, high + .42, 1.5, .55, kind='fixed')
    lo, hi = (u0, e - 1.3) if m > 0 else (e + 1.3, u1); w = hi - lo
    for i in range(max(1, round(w / 6.5)) if w > 1.6 else 0): k = w / max(1, round(w / 6.5)); B.put('main', 'front', lo + k * (i + .5), high - (1.1 if i % 2 == 0 else 1.35), min(3.2, k - .8) * (1 if i % 2 == 0 else .62), 1.1 if i % 2 == 0 else 1.35, kind='picture')
    if deck:
        x0, x1 = (gc - wg / 2 - .3, gc + wg / 2 + .3); dk = (150, 118, 88, TIMBER); y = top - .02; d1 = min(f + 1.75, D / 2 + .5)
        def go(soup, near_):
            P = lambda a, d, y: np.array([B.fr.at(a, d)[0], y, B.fr.at(a, d)[1]]); soup.box(P(x0, f - .02, y - .26), P(x1, f, 0) - P(x0, f, 0), P(x0, d1, 0) - P(x0, f - .02, 0), (0, .26, 0), dk, 'uUVwW')
            rail(soup, [P(x0 + .05, f, y), P(x0 + .05, d1 - .05, y), P(x1 - .05, d1 - .05, y), P(x1 - .05, f, y)], white, near_, .98)
            for x in (x0 + .2, x1 - .2) + (((x0 + x1) / 2,) if near_ else ()): post(soup, B.fr.at(x, d1 - .2), B.gy(x, d1 - .2) - .3, y - .26, .14, dk, near_, fr=B.fr)
        B.extra.append(go)
    leaf = (*pick(r, ((196, 92, 46), (62, 92, 96), (110, 72, 46), (232, 230, 222), (140, 40, 36))), PLASTER); B.entry('main', 'front', e, door(leaf, (*frame, PLASTER), None, panels=pick(r, ('slot', 'six', 'lite')), side=(*frame, PLASTER)), 1.7, 2.1, 2.2, 1.2, (156, 150, 140, 0))
    if two:
        if not deck and B.car(.5): B.drive('main', 'front', gc, garage((*rgb(c, .96), PLASTER), (*frame, PLASTER), lights=False), min(4.8, wg - .4), 2.1) or B.put('main', 'front', gc, B.head(0) - 1.2, 2.6, 1.2)
        else: B.put('main', 'front', gc, B.head(0) - 1.25, min(3., wg * .7), 1.25)
        for i in range(max(1, round(w / 6.5)) if w > 1.6 else 0): k = w / max(1, round(w / 6.5)); B.put('main', 'front', lo + k * (i + .5), B.head(0) - 1.0, min(2., k - .8), 1.)
        B.belts('main', B.floors[1] - .24, .2, .05, B.fascia)
    rest(B, sizes=((1.8, 1.2), (1.3, 1.1), (2.2, 1.3)), every=4.)
    if r.random() < .35 and B.slab_stack(pick(r, (ink((150, 140, 126), CLAD, 5), (146, 88, 72, BRICK), (224, 220, 210, BRICK))), r.uniform(1.4, 1.9), B.ridge + .5): pass
    elif r.random() < .75: stack_at(B, m if r.random() < .5 else -m, pick(r, (ink((150, 140, 126), CLAD, 5), (146, 88, 72, BRICK), (224, 220, 210, BRICK))), 1.7, .75, .8, shoulder=False)
    B.roofbits('main', 3, int(r.integers(0, 3))); B.spouts(B.gutter, 3)


# 7 ---------------------------------------------------------------------------
def modern(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .32; B.roof = Roofing(r, 'felt'); dark = (*jitter(r, (46, 47, 50), 3), METAL); young = r.random() < .6
    c = jitter(r, pick(r, ((236, 236, 232), (176, 176, 172), (214, 210, 200), (232, 230, 222)))); wall = ink(c, CLAD, 6 if not young or r.random() < .5 else 7); cedar = ink((134, 94, 66), CLAD, 3) if r.random() < .6 else ink((112, 84, 64), CLAD, 1); stone = ink((130, 128, 124), CLAD, 5); black = ink((52, 54, 58), CLAD, 7)
    B.fascia = B.soffit = dark if young else trims(B); B.gutter = None; B.storeys(B.eave - (.35 if young else 0), .3 if young else B.t, tall=True, rise=.25); two = B.n > 1; edge = dark if young else trims(B)
    base = (128, 126, 122, 0); main = Skin([(B.F - .1, base), (1e4, wall)]); other = Skin([(B.F - .1, base), (1e4, pick(r, (cedar, stone, black), (5, 3, 2)))])
    fr = (44, 45, 47) if young else pick(r, ((226, 226, 222), (120, 116, 110))); B.sash = Sash(fr, None, kind='grid', depth=.12, fw=.06, sill=None, reveal=(*fr, METAL if young else PLASTER), glass=((50, 60, 68), (58, 72, 82))); f = D / 2
    if two and A > 9 and D > 8:
        y = B.floors[1] - .32; cut_ = r.uniform(.9, 1.7); a0, a1 = -A / 2, A / 2; sh = m * A * r.uniform(.12, .24)
        B.skin = main
        # The lower box stands back under the upper one on the drive side
        B.body('low', a0 + .02, a1 - .02, -D / 2 + .02, f - cut_, 'flat', y + .06, y + .06, over=0, t=.2, wall=other if r.random() < .6 else main, roof=B.roof)
        E = B.eave + (.2 if young else 0); B.body('main', a0, a1, -D / 2, f, 'flat', E, E, over=0, parapet=.35 if young else .12, coping=edge, base=y, belly=shaded(cedar if young else edge, .9), t=.3); B.house['main'].stands = False
        foot = (min(sh, -m * A / 2), max(sh, -m * A / 2)) if r.random() < .55 else None; host = 'low'; hf = f - cut_
        if foot: B.body('front', foot[0] + .4, foot[1] - .4, 0, f - .25, 'flat', y - .04, y - .04, over=0, t=.2, wall=other)
        w = A * .4; ac = 'main'; am = m * A * .24; tall_ = [B.eave - .75 if i == B.n - 1 else B.floors[i + 1] - .45 for i in range(B.n)]
        if r.random() < .6: ac = 'accent'; B.body('accent', am - w / 2 - .55, am + w / 2 + .55, f - 1.2, f + .42, 'flat', B.eave - (.55 if r.random() < .6 else -.3), B.eave - .3, over=0, base=y - .12, belly=shaded(edge, .9), t=.25, wall=Skin([(1e4, pick(r, (cedar, stone, black, wall), (5, 2, 3, 2)))]), parapet=.12, coping=edge); B.house['accent'].stands = False
        for i in range(1, B.n):
            low_ = B.floors[i] + (.2 if i == 1 or r.random() < .5 else .9); B.put(ac, 'front', am, low_, w, tall_[i] - low_, kind='grid') or B.put(ac, 'front', am, B.floors[i] + .9, w * .9, 1.1, kind='grid')
            slim = r.random() < .5; z = B.floors[i] + (.25 if slim else 1.)
            B.put('main', 'front', -m * A * .2, z, (.9 if slim else A * .24), tall_[i] - z, kind='grid') or B.put('main', 'front', -m * A * .2, B.floors[i] + .9, A * .2, 1.2, kind='pair')
            if A > 13: B.put('main', 'front', -m * A * .38, z, (.9 if slim else A * .1), tall_[i] - z, kind='grid')
        for i in (-1, 1): B.extra.append(lambda soup, near_, i=i: post(soup, B.fr.at(i * (A / 2 - .3), f - .3), B.gy(i * (A / 2 - .3), f - .3) - .3, y, .2 if young else .14, dark if young else edge, near_, fr=B.fr)) if not (foot and foot[0] - .5 < i * A / 2 < foot[1] + .5) else None
        gar = B.car(.7) and B.drive('low', 'front', m * A * .28, garage(ink((126, 90, 64), CLAD, 1) if r.random() < .5 else black, dark, rows=5, lights=False), min(5., A * .36), 2.2)
        if not gar: B.put('low', 'front', m * A * .28, B.F + .1, min(4.2, A * .34), 2.2, kind='grid')
        if foot: B.put('front', 'front', sum(foot) / 2, B.F + .12, min(4.5, foot[1] - foot[0] - 1.8), 2.15, kind='grid')
        e = 0 if not foot else (max(foot) + .7 if m > 0 else min(foot) - .7); B.entry('low', 'front', e, door(ink((112, 76, 52), CLAD, 3) if r.random() < .6 else (*rgb((52, 53, 56)), PLASTER), (*fr, METAL), None, panels='slot', side=(*fr, METAL)), 1.75, 2.25, 2.6, 1.6, (150, 149, 146, 0))
        for s in ('right', 'left', 'back'):
            B.fill('main', s, floors=B.floors[1:], sizes=((2.2, 1.5), (1.2, 1.6), (.7, 1.9)), every=3.6, chance=.75 if s != 'back' else 1.); B.fill('low', s, floors=B.floors[:1], sizes=((2.4, 2.) if s == 'back' else (1.4, 1.), (1., 1.6)), every=4., chance=.6 if s != 'back' else 1.)
        if r.random() < .5: B.extra.append(lambda soup, near_: soup.box(np.r_[B.fr.at(-1.6, -2)[0], B.eave - .5, B.fr.at(-1.6, -2)[1]], np.array([B.fr.r[0], 0, B.fr.r[1]]) * 3.2, np.array([B.fr.f[0], 0, B.fr.f[1]]) * 2.6, (0, 1.15, 0), (*rgb((92, 94, 96)), METAL), 'uUvVW'))
    else:
        B.skin = main if r.random() < .6 or young else other; over = r.uniform(.7, 1.3); B.fascia = edge; B.soffit = cedar if young else shaded(edge, .92); B.body('main', -A / 2, A / 2, -D / 2, f, 'flat', B.eave, B.eave, over=(over, .7, .5, .7), t=.34)
        u0, u1 = B.range('main', 'front'); L = u1 - u0; e = -m * L * .08; B.entry('main', 'front', e, door((*pick(r, ((196, 92, 46), (52, 54, 58), (112, 76, 52))), PLASTER), (*fr, PLASTER), None, panels='slot', side=(*fr, PLASTER)), 1.8, 2.15, 2.4, 1.3, (152, 150, 146, 0))
        for i, y in enumerate(B.floors):
            g = i == 0 and L > 13 and B.car(.5) and B.drive('main', 'front', m * L * .3, garage((*rgb(c, .95), PLASTER), (*fr, PLASTER), lights=False), 4.8, 2.1)
            if not g: B.put('main', 'front', m * L * .27, y + .15, L * .36, B.head(i) - y - .1, kind='grid') or B.put('main', 'front', m * L * .27, B.head(i) - 1.3, L * .3, 1.3, kind='grid')
            B.put('main', 'front', -m * L * .33, B.head(i) - 1.3, L * .22, 1.3, kind='pair')
        rest(B, sizes=((2.2, 1.3), (1.4, 1.2), (.8, 1.8)), every=3.8)
        if r.random() < .5: stack_at(B, m, pick(r, ((146, 88, 72, BRICK), stone)), 1.5, .7, 1.3, end=False)
    B.roofbits('main', 3, int(r.integers(1, 4)))


# 8 ---------------------------------------------------------------------------
def prairie(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .26; dark = (*jitter(r, (48, 49, 52), 3), METAL); B.fascia = (*rgb((52, 52, 54)), PLASTER); B.gutter = B.fascia; B.soffit = ink((138, 100, 72), CLAD, 3) if r.random() < .6 else (*rgb((206, 202, 192)), PLASTER)
    B.roof = Roofing(r, pick(r, ('metal', 'asphalt', 'tile'), (6, 3, 2)), age=r.uniform(0, .45)); B.storeys(B.eave, B.t, tall=True, rise=.35); two = B.n > 1
    st = ink(pick(r, ((148, 146, 140), (166, 156, 140), (120, 118, 114))), CLAD, 5); c = jitter(r, pick(r, ((190, 184, 172), (216, 210, 198), (150, 146, 138), (232, 228, 218)))); plaster = ink(c, CLAD, 6); B.skin = Skin([(B.F - .1, (128, 126, 120, 0)), (B.floors[1] - .15 if two and r.random() < .5 else B.F + .9, st), (1e4, plaster)]); stone = Skin([(1e4, st)])
    B.sash = Sash((40, 41, 43), None, kind='pair', depth=.11, fw=.06, sill=(*rgb((176, 172, 162)), PLASTER), glass=((46, 56, 64), (56, 68, 78))); back = min(1.8, D * .13) if D > 9 else 0; main_roof(B, D / 2 - back, over=.95 if min(A, D) > 9 else .7); f = D / 2 - back; p = max(.18, pitch(B))
    wa = float(np.clip(A * .4, 5., 7.4)); a1 = m * (A / 2 - .3); a0 = a1 - m * wa; ev = B.eave - (.55 if two else .12); wing = back > .6 and A > 11
    if wing:
        B.body('wing', a0, a1, -D * .05, D / 2, 'hip', ev, min(ev + wa / 2 * p, B.ridge - .15), 'd', .8); c1 = (a0 + a1) / 2
        g = B.drive('wing', 'front', c1, garage((*rgb((64, 58, 54)), PLASTER) if r.random() < .5 else ink((120, 86, 62), CLAD, 1), dark, rows=4, lights=True), min(5., wa - 1.9), 2.2)
        if two or not g:
            hi = min(B.head(B.n - 1), ev - B.t - .2); any(B.put('wing', 'front', c1, hi - q, wa * w, q, kind='grid') for q, w in ((1.6, .48), (1.3, .44), (1., .4), (.7, .36)))
        B.fill('wing', 'right' if m > 0 else 'left', sizes=((1.2, 1.4),), chance=.5)
    e = (a0 - m * 1.8) if wing else m * .4 if A > 11 else m * (A / 2 - 2.6)
    if two: B.body('tower', e - 1.7, e + 1.7, f - 3, f + .7, 'flat', B.eave + (.25 if p > .2 else -.5), B.eave + .25, over=0, wall=stone, parapet=.25, coping=B.fascia, roof=Roofing(r, 'felt')); host = 'tower'; B.put('tower', 'front', e, B.F + 2.75, 1.7, max(.8, B.head(1) - B.F - 2.75), kind='grid')
    else: host = 'main'
    B.entry(host, 'front', e, door(ink((108, 72, 48), CLAD, 3), dark, None, panels='slot', side=dark), 1.9, 2.3, 2.8, 1.8, (150, 147, 140, 0))
    lo, hi = B.range('main', 'front'); sides = [(lo, e - 1.8), (e + 1.8, hi)]; sides = sides if not wing else sides[:1] if m > 0 else sides[1:]
    for lo, hi in sides:
        w = hi - lo
        if w < 1.8: continue
        n = max(1, round(w / 4.6))
        for i in range(B.n):
            for k in range(n): B.put('main', 'front', lo + w * (k + .5) / n, (B.floors[i] + .25) if i == 0 else B.head(i) - 1.55, min(3.4, w / n - .8), 2.0 if i == 0 else 1.55, kind='grid') or B.put('main', 'front', lo + w * (k + .5) / n, B.head(i) - 1.3, min(2, w / n - .8), 1.3)
    rest(B, sizes=((2., 1.5), (1.2, 1.5), (.7, 1.8)), every=3.6)
    if two: B.belts('main', B.floors[1] - .28, .22, .05, (*rgb((186, 180, 168)), PLASTER))
    if r.random() < .6: stack_at(B, -m, st, 1.3, .8, .9, end=False)
    B.roofbits('main', 2, int(r.integers(0, 3))); B.spouts((*rgb((52, 52, 54)), METAL), 3)


# 9 ---------------------------------------------------------------------------
def craftsman(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .2; white = trims(B, (240, 240, 236)); B.fascia = B.gutter = white; B.soffit = shaded(white, .94); B.roof = Roofing(r, pick(r, ('asphalt', 'shake'), (7, 3)), age=r.uniform(.1, .7)); B.storeys(B.eave, B.t, knee=B.form == 'gable')
    c = jitter(r, pick(r, ((52, 66, 88), (128, 136, 142), (156, 137, 114), (92, 104, 96), (128, 66, 58), (188, 186, 172)), (4, 5, 4, 2, 1, 2))); two = B.n > 1; shingle = ink(c, CLAD, 2); lap = ink(rgb(c, 1.05), CLAD, 0); stone = ink(pick(r, ((140, 132, 122), (120, 114, 108))), CLAD, 4)
    B.skin = Skin([(B.F + .05, stone), (B.floors[1] - .15 if two else 1e4, lap if r.random() < .5 else shingle), (1e4, shingle)]); B.sash = Sash((240, 240, 236), white, .12, bars=(3, 1, False), kind='hung', sill=white, head=(white, .06, .06), glass=((54, 62, 68), (64, 74, 80)))
    porch = 2.0 if D > 10 else 1.4; f = D / 2 - porch; main_roof(B, f, over=.55); run = max(.45, pitch(B)); wa = float(np.clip(A * .42, 4.6, 6.6)); a = m * (A / 2 - wa / 2 - .35); peak = min(B.ridge - .15, B.eave + wa / 2 * .62)
    B.body('gable', a - wa / 2, a + wa / 2, -D * .05, D / 2 - .1, 'gable', peak - wa / 2 * .62, peak, 'd', (.5, .5, .1, .5))
    g = B.car(.45) and B.drive('gable', 'front', a, garage(white, white, rows=4, lights=True, casing=white), min(4.8, wa - 1.8), 2.15)
    for i in range(B.n):
        if i == 0 and g: continue
        B.put('gable', 'front', a, B.head(i) - 1.5, 2.5 if wa > 5.2 else 1.9, 1.5, kind='triple')
    top = B.head(B.n - 1); spare = peak - .62 * 1.1 - B.t - .3 - top
    B.put('gable', 'front', a, top + .45, 1.7, 1.25, kind='pair', bars=(3, 3)) if spare > 1.75 else None
    B.put('gable', 'front', a, max(top + .5, peak - 1.7), .7, .8, kind='fixed', bars=(2, 2))
    # The porch across the rest of the front
    lo, hi = (-A / 2 + .3, a - wa / 2 + .2) if m > 0 else (a + wa / 2 - .2, A / 2 - .3); w = hi - lo; y = B.F + 2.55; mid = (lo + hi) / 2; e = mid + m * w * .2
    dk = (120, 104, 90, TIMBER)
    if w > 3:
        B.body('porch', lo, hi, f - 1.1, D / 2 + .2, 'shedf', y + .15, y + .15 + .34 * (porch + 1.3), solid=False, t=.2, under=True, over=0)
        n = 3 if w > 5 else 2
        for i in range(n):
            x = lo + .4 + (w - .8) * i / (n - 1)
            def go(soup, near_, x=x):
                q = B.fr.at(x, D / 2 - .15); gy = B.g(*q); post(soup, q, gy - .3, B.F + .85, .52, stone, near_, fr=B.fr); post(soup, q, B.F + .85, y - .02, .26, white, near_, fr=B.fr)
            B.extra.append(go)
        P = lambda a, d, y: np.array([B.fr.at(a, d)[0], y, B.fr.at(a, d)[1]]); d1 = D / 2 + .05
        B.extra.append(lambda soup, near_: soup.box(P(lo + .1, f - .55, B.base), P(hi - .1, 0, 0) - P(lo + .1, 0, 0), P(0, d1, 0) - P(0, f - .55, 0), (0, B.F - .02 - B.base, 0), dk if False else (134, 124, 112, 0), 'uUVW'))
        B.ramps.append((P(mid, f - .6, B.F), P(mid, d1, B.F), w / 2 - .15)); B.clear.append(None)
        o = B.entry('main', 'front', e, door((*pick(r, ((122, 40, 36), (110, 72, 46), (44, 62, 66))), PLASTER), white, white, .13, 'lite', side=None), 1.05, 2.1, 1.7, d1 - (f - .55), (146, 142, 134, 0))
        for s0, s1 in ((lo + .4, e - .95), (e + .95, hi - .4)):
            if s1 - s0 > .6: B.extra.append(lambda soup, near_, s0=s0, s1=s1: rail(soup, [P(s0, D / 2 - .1, B.F), P(s1, D / 2 - .1, B.F)], white, near_, .85))
        B.put('main', 'front', mid - m * w * .24, B.F + .7, min(1.9, w * .34), 1.45, kind='pair', bars=(3, 3))
    else: B.entry('main', 'front', e, door((110, 72, 46, PLASTER), white, white, .13, 'lite'), 1.05, 2.1, 2., 1.2)
    if two:
        for q in ((lo + w * .27, lo + w * .73) if w > 4.4 else (mid,)): B.put('main', 'front', q, B.head(1) - 1.35, 1.15, 1.35)
    elif B.axis == 'a' and B.ridge - B.eave > 2.2 and w > 3:
        B.dormer('shed', mid, w * .64, f - 1.6, 1.2, 'shedf', 0, .32, .14, ww=min(2.6, w * .45), kind='triple')
    rest(B, sizes=((1.1, 1.4), (1.6, 1.3)), every=3.3); B.corners('main', white, .13); B.corners('gable', white, .13)
    for b in ('main', 'gable'): B.belts(b, (B.floors[1] - .3) if two else B.F, .22, .04, white)
    b = B.house['gable']; q = b.over[FRONT]                                   # brackets under the gable
    def brackets(soup, near_):
        if not near_: return
        for s in (-1, -.05, 1):
            x = a + s * (wa / 2 - .75); z = float(b.y(B.fr.at(x, D / 2 - .1 - q))) - b.t; P0 = B.fr.at(x - .06, D / 2 - .1 - q); u = np.array([B.fr.r[0], 0, B.fr.r[1]]) * .12; v = np.array([B.fr.f[0], 0, B.fr.f[1]]); soup.box((P0[0], z - .16, P0[1]), u, v * (q - .06), (0, .13, 0), white, 'uUVwW'); soup.box((P0[0], z - .7, P0[1]), u, v * .1, (0, .6, 0), white, 'uUVw')
    B.extra.append(brackets)
    if r.random() < .7: stack_at(B, -m, stone if r.random() < .6 else (142, 80, 66, BRICK), 1.1, .65, 1.)
    B.roofbits('main', 2, int(r.integers(0, 3))); B.spouts(B.gutter)


# 10 --------------------------------------------------------------------------
def villa(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .24; white = trims(B, (238, 236, 226)); B.fascia = B.gutter = white; B.soffit = shaded(white, .95); B.roof = Roofing(r, 'felt' if B.form == 'flat' else pick(r, ('tile', 'asphalt', 'shake'), (6, 3, 1)), (158, 102, 78) if r.random() < .35 and B.form != 'flat' else None); B.storeys(B.eave, B.t, tall=True, rise=.6); two = B.n > 1
    c = jitter(r, pick(r, ((232, 204, 142), (240, 238, 230), (214, 206, 190), (224, 202, 170)))); wall = ink(c, CLAD, 6); stone = ink((206, 198, 182), CLAD, 5); B.skin = Skin([(B.F + .35, stone), (1e4, wall)]); B.sash = Sash((236, 234, 226), white, .15, bars=(2, 4, True), kind='pair', sill=white, head=(white, .1, .1), glass=((54, 62, 66), (64, 72, 74)), depth=.12)
    back = 1.5 if D > 10 else 0.; f = D / 2 - back; flat = B.form == 'flat'
    if flat: B.body('main', -A / 2, A / 2, -D / 2, f, 'flat', B.eave + .3, B.eave + .3, over=0, parapet=.45, coping=white, t=.2)
    else: main_roof(B, f, over=.7)
    pw = float(np.clip(A * .3, 4.6, 7.)); q = .0 if flat else .6; h = B.eave - .1; rise = min(pw / 2 * .42, max(.6, B.ridge - B.eave - .1)); u0, u1 = B.range('main', 'front')
    if A > 11 and back:
        B.body('centre', -pw / 2, pw / 2, 0, D / 2 - .45, 'gable', h, h + rise, 'd', (.5, .4, .1, .4)); host = 'centre'; cf = D / 2 - .95
    else: host = 'main'; cf = f - q
    B.entry(host, 'front', 0, door((*pick(r, ((74, 50, 38), (232, 228, 216), (40, 44, 46))), PLASTER), white, white, .18, 'lite', side=white, double=True), 2.5, 2.4, 3.2, 1.7, (196, 190, 176, 0), rails=dict(finish=white))
    y = B.F + 2.85; o = B.body('porch', -1.9, 1.9, cf - .3, cf + 1.45, 'flat', y + .3, y + .3, solid=False, t=.34, under=True, roof=Roofing(r, 'felt'), fascia=white, soffit=white, gutter=None)
    for s in (-1, 1): B.extra.append(lambda soup, near_, s=s, y=y: column(soup, B.fr.at(s * 1.55, cf + 1.15), B.F - .3, y - .03, .17, white, near_))
    if two:
        P = lambda a, d: np.array([B.fr.at(a, d)[0], y + .3, B.fr.at(a, d)[1]]); B.extra.append(lambda soup, near_: rail(soup, [P(-1.8, cf), P(-1.8, cf + 1.35), P(1.8, cf + 1.35), P(1.8, cf)], white, near_, .85, gap=.2)); B.put(host, 'front', 0, y + .42, 1.6, max(1.2, min(2.1, B.head(1) - y - .4)), dry=None)
    for s in (-1, 1):
        lo, hi = (u0, -pw / 2) if s < 0 else (pw / 2, u1); L = hi - lo; n = max(1, round(L / 3.))
        for i in range(B.n):
            for k in range(n): B.put('main', 'front', lo + L * (k + .5) / n, B.head(i) - (1.85 if i == 0 else 1.5), 1.25, 1.85 if i == 0 else 1.5) or B.put('main', 'front', lo + L * (k + .5) / n, B.head(i) - 1.2, min(1., L / n - .5), 1.2)
    rest(B, sizes=((1.25, 1.6), (1.6, 1.5)), every=3.3 if B.n < 3 else 4.6)
    for b in ('main', 'centre'):
        if b in B.house.index:
            if two: B.belts(b, B.floors[1] - .3, .24, .07, white)
            B.belts(b, B.eave - (B.t if not flat else .4) - .24, .2, .09, white); B.corners(b, white, .4, .03, quoin=.46)
    if flat: T = lambda a, d: np.array([B.fr.at(a, d)[0], B.eave + .34, B.fr.at(a, d)[1]]); r.random() < .4 and B.extra.append(lambda soup, near_: rail(soup, [T(-A / 2 + .15, f - .15), T(A / 2 - .15, f - .15)], white, near_, .55, gap=.24))
    if r.random() < .6: stack_at(B, m, wall, 1.3, .85, .9, end=False)
    B.roofbits('main', 2, int(r.integers(0, 2))); B.spouts(B.gutter)


# garage, shed ----------------------------------------------------------------
def outbuilding(B, m):
    r = B.rng; A, D = B.A, B.D; B.t = .15; white = trims(B); B.fascia = B.gutter = white; B.soffit = shaded(white, .92); B.roof = Roofing(r, pick(r, ('asphalt', 'shake'), (7, 3)) if B.form != 'flat' else 'felt'); g = float(np.median(B.side['front'])); B.F = min(g + .08, B.eave - B.t - 2.2); B.floors = [B.F]; B.n = 1; B.knee = 0; B.attic = B.eave; B.eave = B.eave
    c, look = pick(r, (((226, 226, 220), 1), ((206, 192, 170), 6), ((150, 164, 174), 0), ((112, 92, 78), 3), ((196, 190, 176), 6), ((96, 100, 104), 1), ((214, 208, 190), 6)), (3, 4, 2, 1, 4, 2, 4)); B.skin = Skin([(B.F, (138, 134, 126, 0)), (1e4, ink(jitter(r, c), CLAD, look))]); B.sash = Sash((236, 236, 232), white, .08, bars=(2, 2, True), kind='fixed', sill=white); main_roof(B, over=.35)
    u0, u1 = B.range('main', 'front'); L = u1 - u0; leaf = (*jitter(r, pick(r, ((226, 224, 216), (150, 144, 132), (96, 74, 58)))), PLASTER)
    h = min(2.15, B.eave - B.t - B.F - .2)
    if h > 1.85:
        if L > 9 and r.random() < .5: [B.drive('main', 'front', s * L * .24, garage(leaf, white, lights=r.random() < .4, casing=white), min(2.7, L * .4), h) for s in (-1, 1)]
        else: B.drive('main', 'front', -m * .1 * L, garage(leaf, white, lights=r.random() < .4, casing=white), min(4.9, L - 1.6), h)
    for s in ('right', 'left', 'back'): B.fill('main', s, sizes=((.9, .9), (1.2, .8)), every=4.5, chance=.55, basement=False)
    B.spouts(B.gutter, 2)


TYPES = dict(garage=outbuilding, stucco=stucco, colonial=colonial, ranch=ranch, tudor=tudor, cottage=cottage, midcentury=midcentury, modern=modern, prairie=prairie, craftsman=craftsman, villa=villa)
