"""Rows and beds of large stones, clipped hedges and shrubs for walls.py. Plants are rows for the
site's bed plants (public/beds), hedges are leafy masses in the colours src/hedges.js knows."""
import numpy as np
import shapely as sh

GREY = ((0x8d, 0x8a, 0x82), (0x7b, 0x79, 0x73), (0x9a, 0x96, 0x8b), (0x70, 0x6d, 0x66), (0x86, 0x80, 0x74))
LEAF = ((0x41, 0x62, 0x35, 8), (0x38, 0x58, 0x2a, 8), (0x3a, 0x63, 0x37, 8), (0x40, 0x6b, 0x3a, 8))
# models of beds/index.json by what they stand for
PLANTS = dict(shrubs=(11, 15, 18, 20, 22, 24, 26), dense=(11, 20, 23, 17, 22), ivy=(16, 19, 13), tall=(17, 23, 32), reeds=(29,))


def ball(n=1):
    """corners and triangles of a divided icosahedron"""
    t = (1+5**.5)/2
    v = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], 'f8')
    f = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    for _ in range(n):
        e = np.sort(f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
        u, k = np.unique(e, axis=0, return_inverse=True)
        k = k.reshape(-1, 3)+len(v)
        v = np.r_[v, v[u].mean(1)]
        f = np.r_[np.c_[f[:, 0], k[:, 0], k[:, 2]], np.c_[f[:, 1], k[:, 1], k[:, 0]], np.c_[f[:, 2], k[:, 2], k[:, 1]], k]
    return v/np.linalg.norm(v, axis=1)[:, None], f


BALL = ball(1)


def boulder(S, x, y, z, size, rng, flat=.72, cut=False):
    """one stone, y = its middle; cut: squared block instead of a field stone"""
    v, f = BALL
    p = v.copy()
    for _ in range(9 if not cut else 0):                   # flat faces: cut off by random planes
        n = rng.normal(size=3)
        n /= np.linalg.norm(n)
        d = p@n
        m = rng.uniform(.62, .88)
        p -= np.maximum(d-m, 0)[:, None]*n*.85
    p *= size/2*np.array([rng.uniform(.95, 1.3), flat*rng.uniform(.85, 1.15), rng.uniform(.75, 1.)])
    a = rng.uniform(0, 2*np.pi)
    c, s = np.cos(a), np.sin(a)
    p = np.c_[p[:, 0]*c-p[:, 2]*s, p[:, 1], p[:, 0]*s+p[:, 2]*c]
    t = p[f]
    g = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    n = np.zeros_like(p)
    for k in range(3):
        np.add.at(n, f[:, k], g)
    n /= np.linalg.norm(n, axis=1)[:, None]+1e-9
    ink = np.array(GREY[rng.integers(len(GREY))])*rng.uniform(.88, 1.08)
    shade = np.clip(.62+.5*(p[:, 1]/np.ptp(p[:, 1])+.5), .6, 1.08)[:, None]*rng.uniform(.94, 1.05, (len(p), 1))
    S.mesh(p+[x, y, z], n, np.c_[np.clip(ink*shade, 0, 255), np.full(len(p), 4)], f)


def block(S, at, u, n, w, h, d, rng):
    """cut stone: front middle of the foot `at`, along u, front looks to n"""
    ink = np.array(GREY[rng.integers(3)])*rng.uniform(.9, 1.06)
    j = lambda k: rng.uniform(-k, k, 3)
    up = np.array([0, 1., 0])
    c = {(a, b, e): at+u*w/2*a+up*h*b-n*d*e+j(.018) for a in (-1, 1) for b in (0, 1) for e in (0, 1)}
    q = lambda *k: [c[i] for i in k]
    col = lambda lo, hi: np.c_[np.clip(ink*np.array([lo, lo, hi, hi])[:, None]*rng.uniform(.95, 1.05, (4, 1)), 0, 255), np.full(4, 4)]
    S.face(q((-1, 0, 0), (1, 0, 0), (1, 1, 0), (-1, 1, 0)), n+j(.06), col(.72, 1.))
    S.face(q((-1, 0, 1), (1, 0, 1), (1, 1, 1), (-1, 1, 1)), -n, col(.72, 1.))
    S.face(q((-1, 0, 0), (-1, 0, 1), (-1, 1, 1), (-1, 1, 0)), -u, col(.7, .95))
    S.face(q((1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)), u, col(.7, .95))
    S.face(q((-1, 1, 0), (1, 1, 0), (1, 1, 1), (-1, 1, 1)), up+j(.05), col(1.02, 1.02))


def row(S, line, ground, size, rows, rng, back=1):
    """field stones along a line, further rows behind and above the first; ground(x, z) -> level"""
    g, n = sh.LineString(line), 0
    for r in range(rows):
        s = rng.uniform(0, .3)
        while s < g.length:
            z = size*rng.uniform(.75, 1.25)
            p, q = (sh.get_coordinates(g.interpolate(min(max(s+e, 0), g.length)))[0] for e in (-.05, .05))
            d = (q-p)/max(np.linalg.norm(q-p), 1e-6)
            c = p+np.array([d[1], -d[0]])*back*(r*size*.62+rng.uniform(-.08, .08))
            y = float(ground(np.array([c[0]]), np.array([c[1]]))[0])
            if np.isfinite(y):
                boulder(S, c[0], y+z*(.2+.42*r), c[1], z, rng)
                n += 1
            s += z*rng.uniform(.86, 1.08)
    return n


def bed(S, polygon, ground, rng, sizes=(.35, .8), much=.8):
    """stones all over a slope"""
    b, done = polygon.bounds, []
    for _ in range(int(polygon.area*14)):
        x, z = rng.uniform(b[0], b[2]), rng.uniform(b[1], b[3])
        s = rng.uniform(*sizes)
        if not sh.contains_xy(polygon, x, z) or any((x-a)**2+(z-c)**2 < (much*(s+t)/2)**2 for a, c, t in done):
            continue
        y = float(ground(np.array([x]), np.array([z]))[0])
        if np.isfinite(y):
            boulder(S, x, y+.16*s, z, s, rng, .62)
            done.append((x, z, s))
    return len(done)


def hedge(S, line, ground, rng, width=.62, height=.85):
    """clipped hedge: rounded box, a little uneven. line: its middle on the plan"""
    g = sh.LineString(line)
    m = max(int(g.length/.45), 2)
    s = np.linspace(0, g.length, m+1)
    p = sh.get_coordinates(sh.line_interpolate_point(g, s))
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]+1e-9
    n = np.c_[d[:, 1], -d[:, 0]]
    y = ground(p[:, 0], p[:, 1])
    if not np.isfinite(y).any():
        return 0
    y = np.interp(s, s[np.isfinite(y)], y[np.isfinite(y)])
    # the top is cut level, but follows a slope
    k = np.polyfit(s, y, 1) if np.ptp(y) > .12 else [0, y.mean()]
    top = np.polyval(k, s)+height
    ring = np.array([(-.5, 0), (-.52, .45), (-.46, .9), (-.3, 1.), (0, 1.02), (.3, 1.), (.46, .9), (.52, .45), (.5, 0)])
    q = np.empty((m+1, len(ring), 3))
    for i, (o, h) in enumerate(ring):
        e = p+n*(o*width+rng.normal(0, .018, m+1))[:, None]
        q[:, i] = np.c_[e[:, 0], (y-.15)*(1-h)+top*h+rng.normal(0, .015, m+1), e[:, 1]]
    # rounded ends
    for e, i in ((0, 1), (-1, -2)):
        q[e] = q[e]*.72+q[e].mean(0)*.28
    for i in range(m):
        for j in range(len(ring)-1):
            col = LEAF[rng.integers(len(LEAF))]
            a, b, c, e = q[i, j], q[i+1, j], q[i+1, j+1], q[i, j+1]
            v = np.cross(b-a, e-a)
            out = (a+b+c+e)/4-(q[i].mean(0)+q[i+1].mean(0))/2
            S.quad(a, b, c, e, v*np.sign(v@out or 1), col)
    for e, s_ in ((0, -1), (-1, 1)):
        for j in range(1, len(ring)-2):
            S.fan3(q[e, 0], q[e, j], q[e, j+1], np.array([d[e, 0], 0, d[e, 1]])*s_, LEAF[0])
    return m


def shrubs(line, side, ground, rng, kind='shrubs', at=(.45,), step=.7, size=(.45, .9), keep=None):
    """bed plants along a line, `at` metres to its side"""
    out, g = [], sh.LineString(line)
    for o in at:
        s = rng.uniform(0, step)
        while s < g.length:
            p, q = (sh.get_coordinates(g.interpolate(min(max(s+e, 0), g.length)))[0] for e in (-.05, .05))
            d = (q-p)/max(np.linalg.norm(q-p), 1e-6)
            c = p+np.array([d[1], -d[0]])*side*(o+rng.uniform(-.14, .14))
            y = float(ground(c[:1], c[1:])[0])
            z = rng.uniform(*size)
            if np.isfinite(y) and (keep is None or keep(*c)):
                out.append(dict(model=int(rng.choice(PLANTS[kind])), x=float(c[0]), z=float(c[1]), y=y-.03, turn=float(rng.random()), size=[z, z*rng.uniform(.85, 1.15), z]))
            s += step*rng.uniform(.75, 1.3)
    return out


def bank(polygon, ground, rng, kind='shrubs', apart=.85, keep=None):
    """shrubs all over a slope"""
    b, out, done = polygon.bounds, [], []
    for _ in range(int(polygon.area*7)):
        x, z = rng.uniform(b[0], b[2]), rng.uniform(b[1], b[3])
        if not sh.contains_xy(polygon, x, z) or any((x-a)**2+(z-c)**2 < apart**2 for a, c in done) or keep is not None and not keep(x, z):
            continue
        y = float(ground(np.array([x]), np.array([z]))[0])
        if np.isfinite(y):
            s = rng.uniform(.6, 1.1)
            done.append((x, z))
            out.append(dict(model=int(rng.choice(PLANTS[kind])), x=x, z=z, y=y-.04, turn=float(rng.random()), size=[s, s*rng.uniform(.8, 1.1), s]))
    return out
