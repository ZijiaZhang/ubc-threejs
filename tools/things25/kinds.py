"""A mesh for every small thing of the list, from the words that describe it.

    import kinds
    t = kinds.make(cls, kind, length, width, count, seed, posts=None, path=None, radius=None, look=None)
    kinds.place(t, x, z, ground, angle)      # corners in web metres, every post on its own ground

make() returns None where no mesh shall stand; kinds.why(cls, kind) says the reason. Result:

vertices (n,3) metres, ground in the middle at the origin, x along the long side, front to +z, y up;
normals (n,3) and colours (n,4) as the object files have them (i1, u1 with the finish in the last
byte); indices (m,3); levels (m) 0 far, 1 fittings, 2 fine: the page's three meshes of props/;
footprint [[x, z] ..] around all, footprints one per piece; solid: blocks the walker; height.
Further: piece (n) and at (k,2): which piece a corner belongs to and where that piece stands; line
(n,2): the place whose ground carries the corner; plants: rows for the garden beds
(model, x, y, z, turn, size); lamps: [x, y, z, radius, type] as in finishes/street-lamps.json.

Shapes and finishes come from the pieces that the site has already (library.npz, take.py). Copies of
a kind differ in four ways only, chosen by `seed`, so that equal ones pack well.
"""
from pathlib import Path
import re

import numpy as np
import shapely as sh

from mesh import Mesh, along, arc, inset, rgb, rounded, tiers, unit

# finishes of pieces that stand on the campus
WOOD, WARM, CEDAR = (108, 104, 97, 5), (156, 124, 83, 0), (161, 126, 90, 5)
BLACK, FRAME, DARK, STEEL = (63, 64, 66, 0), (55, 61, 64, 0), (76, 82, 81, 2), (156, 160, 162, 2)
FLANGE, SHADE, BAND, LENS = (99, 106, 109, 2), (79, 79, 80, 0), (165, 165, 155, 0), (171, 165, 144, 0)
RUST = (67, 58, 44, 0)
BODY = (49, 54, 61, 2)                     # black paint of the posts that the site has
CONCRETE, PALE, STONE, GRANITE = (142, 141, 138, 4), (164, 162, 155, 4), (117, 116, 112, 4), (138, 136, 132, 4)
SOIL = (74, 62, 49, 4)
BOWL = (149, 140, 128, 4)                   # the bowls of flowers that the site has
NAVY, BLUE, RED, YELLOW, WHITE = (27, 44, 88, 0), (43, 101, 158, 0), (132, 44, 38, 0), (178, 143, 62, 0), (182, 180, 172, 0)
LEAVES = [(73, 95, 52, 0), (94, 108, 67, 0), (109, 126, 74, 0), (77, 97, 56, 0)]
GLASS = (78, 97, 110, 129)
TONE = (1., .94, 1.05, .98)
LEAN = ((0., 0.), (.7, -.4), (-.5, .9), (1.3, .6))

LIB = np.load(Path(__file__).resolve().parent/'library.npz')
_lib = {}


def lib(name):
    """a mesh of the library; q: number of the board, tube or plate a corner belongs to"""
    if name not in _lib:
        g = {k: LIB[f'{name}.{k}'] for k in 'pncitq'}
        g['p'], g['n'], g['c'], g['i'] = g['p']/8192., g['n']/127., g['c'].astype('f8'), g['i'].astype(int)
        _lib[name] = g
    return {k: v.copy() for k, v in _lib[name].items()}


# ---- words

def sizes(kind):
    """1.5 x 0.6 m, 1.4 by 1 m"""
    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:m\s*)?(?:x|by)\s*(\d+(?:\.\d+)?)\s*m\b', kind)
    return sorted((float(m[1]), float(m[2])), reverse=True) if m else None


def says(kind, words):
    """0.7 m wide, about 0.4 m high: a number before one of the words"""
    m = re.search(rf'(\d+(?:\.\d+)?)(?:\s*(?:-|to)\s*(\d+(?:\.\d+)?))?\s*m (?:{words})', kind)
    return None if not m else float(m[1]) if not m[2] else (float(m[1])+float(m[2]))/2


COMPASS = {w: k*45 for k, w in enumerate(('east', 'north-east', 'north', 'north-west', 'west', 'south-west', 'south', 'south-east'))}


def heading(kind):
    """(what, direction in degrees counter-clockwise from east) if the words name one"""
    w = r'((?:north|south)-(?:east|west)|north|south|east|west)\b'
    for what, pattern in (('back', rf'back to the [a-z ]*\(?{w}'), ('front', rf'(?:looking|open to the(?: road)?|with its front to the) \(?{w}'), ('arm', rf'arm to the {w}')):
        m = re.search(pattern, kind)
        if m:
            return what, COMPASS[m[1]]


def turn(kind, angle):
    """the measured direction (0 to 180) or that plus 180, so that back, front or arm lie as the words say"""
    h = heading(kind)
    if not h:
        return angle
    if h[0] == 'arm':
        return h[1]
    front = h[1]+(180 if h[0] == 'back' else 0)              # the front looks to angle - 90
    if angle is None:
        return (front+90) % 360
    return angle if np.cos(np.radians(angle-90-front)) >= 0 else (angle+180) % 360


def points(kind):
    """places x,z written into the words, in web metres"""
    return [(float(a), float(b)) for a, b in re.findall(r'(-?\d{1,4}(?:\.\d+)?)\s*[,/]\s*(-?\d{1,4}(?:\.\d+)?)(?![\d.]*\s*m)', kind)]


def local(pts, x, z, angle):
    """web places in the frame of a thing at x, z: what make() takes as posts or path"""
    a = np.radians(angle or 0.)
    q = np.asarray(pts, 'f8')[:, :2]-[x, z]
    return np.c_[q[:, 0]*np.cos(a)-q[:, 1]*np.sin(a), q[:, 0]*np.sin(a)+q[:, 1]*np.cos(a)]


def told(kind, count, x, z, angle, look=None):
    """posts for make() where the words give the place of every single one, or a chain goes to the next, else None"""
    if look and look.get('chain'):
        return local([look['chain']], x, z, angle).tolist()
    p = points(kind or '')
    return local(p, x, z, angle).tolist() if count and count > 1 and len(p) == count else None


# ---- helpers

def boards(ink, v, spread=.05):
    """every board its own tone, the sunlit edge worn"""
    def f(m):
        q = m['q']
        tone = 1+np.random.default_rng(100+v).normal(0, spread, q.max()+1)
        k = tone[q]
        z = m['p'][:, 2]
        k = k*np.where((z > z.max()-.03) & (m['n'][:, 1] > .5), 1.13, 1.)
        wood = (m['c'][:, 3] == 5) | (np.abs(m['c'][:, :3]-ink['from'][:3]).sum(1) < 30) if 'from' in ink else m['c'][:, 3] == 5
        c = m['c'].copy()
        if 'to' in ink:
            c[wood] = ink['to']
        c[wood] = rgb(c[wood], (k*TONE[v])[wood][:, None])
        m['c'] = c
        return m
    return f


def longer(m, length, hold=.35):
    """stretch to a length without bending the ends"""
    x = m['p'][:, 0]
    now = np.ptp(x)
    if length and abs(length-now) > .01:
        k = np.clip(x/(hold*now), -1, 1)
        m['p'][:, 0] = x+k*(length-now)/2
    return m


def block(M, length, width, height, ink, v=0, bevel=.02, mid=(0., 0.), deep=.12, ring=None, turn=0.):
    q = rounded(length, width, .01, 1) if ring is None else np.asarray(ring)
    if turn:
        a = np.radians(turn)
        q = q@np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    M.prism(q+np.asarray(mid), -deep, height, rgb(ink, TONE[v]), rgb(ink, TONE[v]*1.05), bevel, rgb(ink, TONE[v]*.76))


def wall(M, line, width, height, ink, v, every=2.2, deep=.25):
    """a low wall of cast blocks along a line, each a little different, with joints between them"""
    r = np.random.default_rng(7+v)
    p, s = along(line, .75)
    n = max(int(round(s[-1]/every)), 1)
    cut = np.linspace(0, s[-1], n+1)
    w, b, gap = width/2, .018, .004
    at = lambda t: np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]
    for a, e in zip(cut[:-1], cut[1:]):
        t = np.r_[a+(gap if a else 0), s[(s > a+.1) & (s < e-.1)], e-(gap if e < s[-1] else 0)]
        M.next(*at([(a+e)/2])[0])
        k = r.normal(1, .03)*TONE[v]
        side, foot, top, edge = rgb(ink, k*.95), rgb(ink, k*.72), rgb(ink, k*1.03), rgb(ink, k*1.12)
        M.sweep(at(t), [(-w, -deep), (-w, .07), (-w, height-b), (-w+b, height), (w-b, height), (w, height-b), (w, .07), (w, -deep)],
                [(foot, foot), (foot, side), (side, edge), (top, top), (edge, side), (side, foot), (foot, foot)], tone=r.normal(1, .03, len(t)))


def clump(M, x, z, y, a, b, h, v, k=0):
    """a low shrub: the colours are those the page gives leaves to"""
    r = np.random.default_rng(31*v+k)
    n = 7
    ink = LEAVES[(v+k) % 4]
    ring = np.arange(n)*2*np.pi/n+r.random()
    rows = []
    for f, g in ((.86, 0.), (1., .38), (.72, .82)):
        q = f*r.normal(1, .1, n)
        rows.append(np.c_[x+a*q*np.cos(ring), np.full(n, y+h*g)*1., z+b*q*np.sin(ring)])
    top = np.array([[x, y+h, z]])
    P = np.concatenate(rows+[top])
    N = unit((P-[x, y+.1*h, z])/[a, h, b])
    s = np.arange(n)
    e = (s+1) % n
    f = np.concatenate([np.r_[np.c_[j*n+s, j*n+e, j*n+n+e], np.c_[j*n+s, j*n+n+e, j*n+n+s]] for j in range(2)]+[np.c_[2*n+s, 2*n+e, np.full(n, 3*n)]])
    M.add(P, N, ink, f)


def tub(M, ring, height, thick, ink, v, plants=1., level=.06, tall=.34, deep=.12, side_=True):
    """a trough over a convex outline, with soil and shrubs; plants: share of the soil that is covered"""
    q = np.asarray(ring, 'f8')
    if ((q[:, 0]*np.roll(q[:, 1], -1)-np.roll(q[:, 0], -1)*q[:, 1]).sum()) > 0:
        q = q[::-1]
    i = inset(q, thick)
    k, m = TONE[v], len(q)
    side, foot, rim = rgb(ink, k*.96), rgb(ink, k*.74), rgb(ink, k*1.08)
    round_ = m > 9
    n = unit(q-q.mean(0))
    for j in range(m):
        e = (j+1) % m
        P = lambda r, y, o: [r[o, 0], y, r[o, 1]]
        for (y0, c0), (y1, c1) in (((-deep, foot), (.08, foot)), ((.08, foot), (height, side))) if side_ else ():
            if round_:
                M.add([P(q, y0, j), P(q, y0, e), P(q, y1, e), P(q, y1, j)], [[n[o, 0], 0, n[o, 1]] for o in (j, e, e, j)], [c0, c0, c1, c1], [[0, 1, 2], [0, 2, 3]])
            else:
                M.quad(P(q, y0, j), P(q, y0, e), P(q, y1, e), P(q, y1, j), [c0, c0, c1, c1])
        M.quad(P(q, height, j), P(q, height, e), P(i, height, e), P(i, height, j), rim)
        M.quad(P(i, height, j), P(i, height, e), P(i, height-level, e), P(i, height-level, j), rgb(ink, k*.6))
    f = np.c_[np.zeros(m-2, int), np.arange(1, m-1), np.arange(2, m)]
    M.add(np.c_[i[:, 0], np.full(m, height-level), i[:, 1]], [0, 1, 0], rgb(SOIL, k), f)
    if not plants:
        return []
    # low green mounds, and in them the plants of the garden beds
    r = np.random.default_rng(50+v)
    lo, hi = i.min(0), i.max(0)
    soil, out, bed = height-level, [], sh.Polygon(i)

    def grid(step, bed):
        a, b = hi-lo
        nx, nz = max(int(round(a/step)), 1), max(int(round(b/step)), 1)
        for u in range(nx):
            for w in range(nz):
                q = lo+[a*(u+.5)/nx, b*(w+.5)/nz]+r.normal(0, .08*step, 2)
                if r.random() <= plants and bed.contains(sh.Point(q)):
                    yield q
    wide = float(np.clip(min(hi-lo)*.9, .26, .8))
    for k_, (x, z) in enumerate(grid(wide, bed.buffer(-.2*wide))):
        clump(M, x, z, soil-.04, wide*.42, wide*.4, tall*.42, v, k_)
    step = float(np.clip(min(hi-lo)*.8, .24, .4))
    low = r.choice((15, 22, 30, 31, 29), 2, replace=False)
    for x, z in grid(step, bed.buffer(-.45*step)):
        kind = r.random()
        m, size = (int(low[0]), 1.1) if kind < .45 else (int(low[1]), 1.05) if kind < .75 else (int(r.choice((18, 24, 35))), .8) if kind < .92 else (int(r.choice((7, 9, 10))), .33)
        size *= step*r.uniform(.9, 1.15)
        out.append((m, float(x), float(soil-.03+(.1 if m in (7, 9, 10) else 0)), float(z), float(r.random()), (size, size*tall/.34*r.uniform(1.05, 1.35), size)))
    return out


def deck(M, length, width, height, ink, v, board=.14, mid=(0., 0.), under=SHADE):
    """boards on a frame: gaps show the dark below"""
    r = np.random.default_rng(3+v)
    n = max(int(round(width/board)), 2)
    x, z = mid
    k = TONE[v]
    for a, b, c in ((height*.0-.1, height*.34, .8), (height*.34, height*.67, .92), (height*.67, height-.03, .98)):
        M.box((x, (a+b)/2, z), (length-.03, b-a-.008, width-.03), rgb(ink, k*c), skip='bt')
    M.box((x, height-.035, z), (length-.03, .01, width-.03), under, skip='blrfk')
    w = width/n
    for j in range(n):
        t = rgb(ink, k*r.normal(1.04, .06))
        zz = z-width/2+w*(j+.5)
        edge = 1.1 if j == n-1 else 1.
        M.box((x, height-.016, zz), (length, .032, w-.008), rgb(t, .85), skip='b' if j in (0, n-1) else 'bfk', top=t, front=rgb(t, edge))


def table(M, r, height, ink, foot=BLACK, square=False, mid=(0., 0.)):
    k = 4 if square else 12
    s = np.pi/4 if square else 0.
    M.turned([(r, height-.03), (r, height)], ink, k, mid, start=s, flat=square)
    M.tube([[mid[0], 0, mid[1]], [mid[0], height-.02, mid[1]]], .028, foot, 6, caps=False)
    M.turned([(.23, -.02), (.23, .02), (.05, .045)], foot, 8, mid, cap=False)


def chair(M, x, z, look, ink, legs, v):
    """a light chair looking to `look` (degrees counter-clockwise from east)"""
    C = Mesh()
    C.box((0, .445, 0), (.42, .022, .41), ink, front=rgb(ink, 1.1), skip='')
    for s in (-1, 1):
        C.tube([[s*.19, 0, .19], [s*.19, .44, .17]], .011, legs, 4, caps=False)
        C.tube([[s*.19, 0, -.22], [s*.19, .44, -.19], [s*.185, .83, -.26]], .011, legs, 4, caps=False)
    for y in (.6, .76):
        C.box((0, y, -.225-.17*(y-.5)), (.39, .1, .016), ink, skip='')
    M.merge(C, (x, 0, z), look+90)


def hoop(M, x, z, turned, v, square=False, wide=.62, high=.86, r=.024, corner=None, plates=True, bar=None):
    """one steel hoop; turned: degrees from the row, 90 stands square to it; bar: height of a level bar in it"""
    H = Mesh()
    c = corner or (.13 if square else wide/2)
    a = np.radians(np.linspace(180, 90, 4 if square else 5))
    left = np.c_[-wide/2+c+c*np.cos(a), high-c+c*np.sin(a)]
    top = np.r_[[[-wide/2, -.12]], left, (left[::-1] if wide-2*c > 1e-3 else left[:-1][::-1])*[-1, 1], [[wide/2, -.12]]]
    H.tube(np.c_[top[:, 0], top[:, 1], np.zeros(len(top))], r, rgb(STEEL, TONE[v]), 6, caps=False)
    if bar:
        H.tube([[-wide/2, bar, 0], [wide/2, bar, 0]], r*.8, rgb(STEEL, TONE[v]*.97), 6, caps=False)
    if plates:
        for s in (-1, 1):
            H.turned([(.062, -.02), (.062, .014)], rgb(FLANGE, TONE[v]), 7, (s*wide/2, 0.))
    M.merge(H, (x, 0, z), turned, tilt=LEAN[v] if v == 3 else (0., 0.))


def comb(M, length, v, high=.86, mid=0.):
    """a rack: rails with upright bars between them, on two feet"""
    s, f = rgb(STEEL, TONE[v]*1.04), rgb(FLANGE, TONE[v])
    h = length/2
    M.tube([[-h, -.02, mid], [-h, high, mid], [h, high, mid], [h, -.02, mid]], .024, s, 6)
    M.tube([[-h, .13, mid], [h, .13, mid]], .018, s, 5, caps=False)
    n = max(int(round(length/.2)), 3)
    for x in np.linspace(-h, h, n+1)[1:-1]:
        M.tube([[x, .13, mid], [x, high, mid]], .009, s, 4, caps=False)
    for x in (-h, h):
        M.box((x, .015, mid), (.06, .05, .56), f, skip='b')


def rail(M, length, v, high=.78, mid=0.):
    """a rail on two feet with loops on both sides"""
    s = rgb(STEEL, TONE[v]*1.04)
    h = length/2
    M.tube([[-h, high, mid], [h, high, mid]], .03, s, 7)
    for x in (-h*.8, h*.8):
        M.tube([[x, 0, mid], [x, high, mid]], .028, s, 6, caps=False)
        M.box((x, .012, mid), (.07, .045, .6), rgb(FLANGE, TONE[v]), skip='b')
    n = max(int(round(length/.38)), 3)
    for k, x in enumerate(np.linspace(-h+.12, h-.12, n)):
        o = .3*(-1)**k
        M.tube([[x, high, mid], [x, high-.06, mid+o*.6], [x, high-.3, mid+o], [x, high-.42, mid+o*.35]], .011, s, 5, caps=False)


def post(M, x, z, style, v, high=None):
    P = Mesh()
    k = TONE[v]
    ink = lambda *c: [rgb(q, k) for q in c]
    if style == 'steel':
        h = high or .85
        P.turned([(.095, -.1), (.095, .012), (.082, .02), (.08, h-.1), (.082, h-.1), (.082, h-.055), (.08, h-.055), (.078, h-.01), (.066, h)],
                 ink(DARK, DARK, BODY, BODY, BAND, BODY, BODY, rgb(BODY, 1.25)), 10)
    elif style == 'slim':
        h = high or .92
        P.turned([(.045, -.1), (.045, h-.13), (.047, h-.13), (.047, h-.08), (.045, h-.08), (.044, h-.006), (.036, h)],
                 ink(BODY, BODY, BAND, BODY, BODY, rgb(BODY, 1.25)), 8)
        P.turned([(.07, -.02), (.07, .012), (.046, .02)], rgb(DARK, k), 8, cap=False)
    elif style == 'large':
        h = high or .95
        P.turned([(.14, -.1), (.14, .1), (.12, .13), (.115, h-.2), (.118, h-.19), (.118, h-.13), (.115, h-.12), (.105, h-.05), (.062, h-.008), (0., h)],
                 ink(BODY, DARK, BODY, BODY, BAND, BODY, BODY, BODY, rgb(BODY, 1.25)), 12, cap=False)
    elif style == 'light':
        h = high or .8
        P.turned([(.11, -.1), (.11, .02), (.075, .025), (.072, h-.16), (.06, h-.155), (.06, h-.06), (.085, h-.055), (.085, h-.012), (.06, h)],
                 ink(STONE, STONE, DARK, DARK, LENS, DARK, (150, 153, 150, 2), (168, 170, 166, 2)), 9)
    elif style == 'wood':
        h = high or .62
        a = (107, 83, 62, 5)
        P.turned([(.125, -.12), (.125, .06), (.122, h-.03), (.095, h)], [(rgb(a, k*.7), rgb(a, k*.8)), (rgb(a, k*.8), rgb(a, k)), rgb(a, k*1.18)], 4, start=np.pi/4, flat=True)
    elif style == 'concrete':
        h = high or .6
        P.turned([(.16, -.12), (.16, .06), (.15, h-.04), (.115, h)], [(rgb(CONCRETE, k*.72),)*2, (rgb(CONCRETE, k*.76), rgb(CONCRETE, k)), rgb(CONCRETE, k*1.1)], 10)
    t = LEAN[v] if style != 'wood' else tuple(1.8*q for q in LEAN[v])
    M.merge(P, (x, 0, z), 20*v if style == 'wood' else 0, t)


def stone(M, x, z, a, seed, ink=None, b=None, h=None):
    """a boulder a (by b) metres that shows h of its height. Sizes go in steps and tone, moss and
    proportions belong to the shape: many stones, few different ones, small files"""
    r = np.random.default_rng(1000+seed)
    a = max(round(a, 1), .3)
    j = int(r.choice((0, 7, 10, 11)) if a > 1.5 else r.integers(0, 10))
    free = b is None
    b = a*(.74, .9)[j % 2] if free else b
    h = a*(.44, .5, .57)[j % 3] if h is None else h
    m = lib(f'stone{j}')
    f = np.array([a, h/.74, b])/np.ptp(m['p'], axis=0)
    m['p'], m['n'] = m['p']*f, unit(m['n']/f)
    m['p'][:, 1] -= .26*h/.74
    y, up = m['p'][:, 1], m['n'][:, 1]
    c = rgb(m['c'], .8 if j > 9 else 1.) if ink is None else np.tile(np.asarray(ink, 'f8'), (len(y), 1))
    c = rgb(c, ((.74+.3*np.clip(y/max(.3*h, .05), 0, 1))*(1+.05*up)*TONE[j % 4])[:, None])
    if j % 5 < 2:                                              # moss on the shaded side
        moss = (m['n'][:, 2] < -.15) & (up > .05) & (y < .8*h)
        c[moss, :3] = .55*c[moss, :3]+.45*np.array([84, 92, 58])
    m['c'] = c
    M.put(m, (x, 0, z), 90*int(r.integers(0, 2)) if free else 0)


def sheet(M, p, ink, n=None):
    """cloth: a grid of points (rows, columns, 3), seen from both sides"""
    R, C = p.shape[:2]
    q = p.reshape(-1, 3)
    u, w = np.gradient(p, axis=1), np.gradient(p, axis=0)
    N = unit(np.cross(u, w)).reshape(-1, 3)
    k = np.arange(R*C).reshape(R, C)
    a, b, c, d = (k[:-1, :-1].ravel(), k[:-1, 1:].ravel(), k[1:, 1:].ravel(), k[1:, :-1].ravel())
    M.add(q, N, np.broadcast_to(np.asarray(ink, 'f8'), p.shape[:2]+(4,)).reshape(-1, 4), np.r_[np.c_[a, b, c], np.c_[a, c, d]])


# ---- classes. Every function gets the mesh to fill, the words and the numbers, and returns
# (solid, extra) or None if nothing shall stand

def grey(kind, v):
    """wood: as light as the photo shows it, weathered where the words say so, and one in eight"""
    return WOOD if v == 3 or re.search('grey|dark|weathered', kind) else CEDAR


def bench(M, kind, L, W, count, v, seed, posts, path, radius):
    s = sizes(kind)
    L = round(L, 1)
    deep = W or says(kind, 'wide|deep') or (s[1] if s else None)
    what = re.split(r'\b(?:on|at|beside|along|against|near|between|behind|below|in (?:a|the|front))\b', kind)[0]
    wood = re.search('wood|timber|slat|deck|cedar', what)
    if re.search('grandstand|bleacher', kind):
        return bleacher(M, kind, L, W, v)
    if re.search('round concrete stool', kind):
        return stools(M, [(0., 0.)], says(kind, r'(?=$|wide)') or .6, v)
    if 'lounger' in kind:
        lounger(M, 0, 0, L or 1.8, deep or .65, v)
        return True, {}
    if 'double bench' in kind:
        return double(M, line(L, path, radius), v)
    if re.search('table with', kind):
        return picnic(M, kind, L, W, count, v, seed, posts, path, radius)
    if re.search('curved timber', kind):
        return ribs(M, line(L, path, radius or 14.), deep or .8, v)
    if re.search('curved seat steps|seat wall|low stone wall|stone bench of the row', kind) or path is not None:
        return seatwall(M, kind, L, W, count, v, seed, posts, path, radius)
    if 'wedge' in kind:
        w = deep or 1.3
        a, b = L/2, w/2
        q = np.array([(-a, -b), (a, -b), (a, .1-b+.45), (-a, b)])
        block(M, 0, 0, .43, rgb(CEDAR, .86), v, .025, ring=q)
        return True, {}
    if re.search('cube seat', kind):
        block(M, L, L, .42, WOOD if v % 2 else STONE, v)
        return True, {}
    if re.search('platform|seat block|bench block|wide wooden|block without back', kind) and wood or 'platform' in kind:
        w = deep or (L if 'square' in kind else 1.1 if 'wide' in kind else .75)
        deck(M, L, w, says(kind, 'high') or .43, grey(kind, v), v)
        return True, {}
    if 'timber bench with concrete ends' in kind:
        for x in (-1, 1):
            block(M, .16, .5, .44, CONCRETE, v, .012, (x*(L/2-.08), 0.))
        for j in range(4):
            M.box((0, .425, -.18+.12*j), (L-.32, .05, .105), rgb(grey(kind, v), 1.05-.04*j), skip='')
        return True, {}
    if re.search('stone|concrete|slab', what) and not re.search('slat', what):
        w = min(deep or .5, 2.8)
        ink = STONE if 'stone' in what and 'concrete' not in what else PALE if re.search('light|pale|white', what) else CONCRETE
        if re.search('block|large|low slab', what) or L > 4.5:
            block(M, L, w, says(kind, 'high') or .43, ink, v)
        else:                                                   # a slab on two feet
            for x in (-1, 1):
                block(M, .26, w-.1, .33, rgb(ink, .9), v, 0., (x*(L/2-.42), 0.))
            M.prism(rounded(L, w, .012, 1), .325, .45, rgb(ink, TONE[v]), rgb(ink, TONE[v]*1.05), .015)
        if 'with back' in kind:
            M.box((0, .66, -w/2+.06), (L-.04, .44, .1), rgb(ink, TONE[v]), turn=lean(-8), front=rgb(ink, 1.1), skip='')
        return True, {}
    if re.search('without back|backless|low bench|short bench|red bench|two halves', kind):
        ink = {'to': RED} if 'red' in what else {'to': PALE[:3]+(5,)} if 'light' in what else {'to': WOOD}
        if deep and deep > .7 or v == 3 and L < 3.2:
            m = longer(lib('timber'), L)
            if deep:
                m['p'][:, 2] *= deep/np.ptp(m['p'][:, 2])
            M.put(boards(ink, v)(m))
        else:
            n = 2 if 'two' in kind or L > 3.6 else 1
            for j in range(n):
                M.put(boards(ink, v)(longer(lib('slats'), L/n-(.04 if n > 1 else 0))), ((j-(n-1)/2)*L/n, 0, 0))
        return True, {}
    # with a back
    warm = re.search(r'wooden|timber', what)
    name = 'bench_metal' if 'metal' in what else 'bench_pale' if re.search('light|slat', what) or not warm and v == 3 else 'bench'
    m = longer(lib(name), min(max(L or 1.85, 1.3), 3.))
    ink = {'from': np.array([145, 139, 128])} if name == 'bench_pale' else {'to': rgb(CEDAR, .86)} if warm and grey(kind, v) == CEDAR else {}
    M.put(boards(ink, v)(m), scale=1.)
    return True, {}


def lean(a):
    a = np.radians(a)
    return np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])


def line(L, path, radius, bow=1.):
    if path is not None and len(path):
        return path if np.ndim(path[0]) > 1 else [path]
    return [arc(L, radius) if radius else np.array([(-L/2, 0.), (L/2, 0.)])]


def stools(M, at, d, v):
    for k, (x, z) in enumerate(at):
        M.next(x, z)
        c = rgb(CONCRETE, TONE[(v+k) % 4]*1.04)
        M.turned([(d/2-.02, -.08), (d/2-.02, .05), (d/2, .4), (d/2-.025, .44)], [(rgb(c, .72), rgb(c, .8)), (rgb(c, .8), c), rgb(c, 1.1)], 14, (x, z))
    return True, {}


def lounger(M, x, z, L, W, v):
    ink, k = WOOD if v % 2 else CEDAR, TONE[v]
    B = Mesh()
    for s in (-1, 1):
        B.box((0, .2, s*(W/2-.03)), (L*.94, .09, .045), rgb(ink, k*.8), skip='')
        for e in (-1, 1):
            B.box((e*L*.42, .08, s*(W/2-.03)), (.06, .22, .05), rgb(ink, k*.75), skip='bt')
    n = int(L/.11)
    flat = L*.62
    for j in range(n):
        d = (j+.5)*L/n
        up = max(d-flat, 0.)
        a = np.radians(32 if up else 0)
        T = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        B.box((-L/2+min(d, flat)+up*np.cos(a), .26+up*np.sin(a), 0), (L/n-.012, .022, W), rgb(ink, k*(1.06-.05*(j % 3))), T, skip='b')
    M.merge(B, (x, 0, z))


def ribs(M, lines, w, v):
    """a curved bench: ribs of timber across a low wall"""
    r = np.random.default_rng(v)
    for q in lines:
        p, s = along(q, .8)
        for a in np.arange(0, s[-1]-.4, 2.2):
            t = np.linspace(a, min(a+2.2, s[-1]) if s[-1]-a-2.2 > .4 else s[-1], 4)
            c = np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]
            M.next(*c[1:3].mean(0))
            f = rgb(CONCRETE, .8*TONE[v])
            M.sweep(c, [(-w/2+.08, -.2), (-w/2+.08, .38), (w/2-.08, .38), (w/2-.08, -.2)], [(rgb(f, .8), f), (f, f), (f, rgb(f, .8))])
            n = max(int(round((t[-1]-t[0])/.115)), 1)
            for j in range(n):
                g = t[0]+(j+.5)*(t[-1]-t[0])/n
                m = np.array([np.interp(g, s, p[:, 0]), np.interp(g, s, p[:, 1])])
                d = unit(np.array([np.interp(g+.05, s, p[:, 0])-np.interp(g-.05, s, p[:, 0]), np.interp(g+.05, s, p[:, 1])-np.interp(g-.05, s, p[:, 1])]))
                T = np.array([[d[0], 0, -d[1]], [0, 1, 0], [d[1], 0, d[0]]])
                M.box((m[0], .41, m[1]), ((t[-1]-t[0])/n-.014, .05, w), rgb(CEDAR, TONE[v]*r.normal(.95, .06)), T, skip='blr')
    return True, {}


def double(M, lines, v, ink=None, frame=FRAME):
    """a long bench with a back in the middle and seats on both sides, a frame with arms every 1.9 m"""
    r = np.random.default_rng(v)
    ink = rgb(CEDAR if v % 2 else WOOD, TONE[v]) if ink is None else ink
    for q in lines:
        p, s = along(q, .64)
        at = lambda t: np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]
        n = max(int(round(s[-1]/1.9)), 1)
        cut = np.linspace(0, s[-1], n+1)

        def plank(t, a, b, y0, y1):
            c = rgb(ink, r.normal(1, .05))
            M.sweep(at(t), [(a, y0), (a, y1), (b, y1), (b, y0)], [(rgb(c, .85), rgb(c, 1.08)), (c, c), (rgb(c, 1.08), rgb(c, .85))])
        for a, e in zip(cut[:-1], cut[1:]):
            M.next(*at([(a+e)/2])[0])
            t = np.linspace(a+.012, e-.012, 4)
            for o in (-1, 1):
                for j in range(3):
                    u, w = sorted((o*(.13+.14*j), o*(.26+.14*j)))
                    plank(t, u, w, .4, .44)
            for y in (.56, .72):
                plank(t, -.022, .022, y, y+.12)
        for a in cut:
            x, z = at([a])[0]
            d = unit(at([min(a+.1, s[-1])])[0]-at([max(a-.1, 0)])[0])
            T = np.array([[d[0], 0, -d[1]], [0, 1, 0], [d[1], 0, d[0]]])
            M.next(x, z)
            put = lambda u, y, w, size: M.box((x-d[1]*w+d[0]*u, y, z+d[0]*w+d[1]*u), size, frame, T, skip='')
            put(0, .375, 0, (.05, .05, 1.06))
            put(0, .4, 0, (.045, .96, .04))
            for o in (-1, 1):
                put(0, .17, o*.42, (.045, .5, .045))
                put(0, .63, o*.27, (.05, .03, .5))
                put(0, .5, o*.5, (.04, .24, .04))
    return True, {}


def seatwall(M, kind, L, W, count, v, seed, posts, path, radius):
    s = sizes(kind)
    w = W or says(kind, 'wide|deep') or (s[1] if s else None) or .5
    h = says(kind, 'high') or .43
    ink = PALE if re.search('white|light', kind) else STONE if 'stone' in kind else CONCRETE
    if 'round concrete seat' in kind:
        d = L or 1.3
        c = rgb(ink, TONE[v])
        M.turned([(d/2-.02, -.12), (d/2-.02, .06), (d/2, h-.03), (d/2-.03, h)], [(rgb(c, .72), rgb(c, .76)), (rgb(c, .76), c), rgb(c, 1.1)], 24)
        return True, {}
    if 'platform' in kind:
        if 'timber' in kind:
            deck(M, L, W or 1.6, h, CEDAR, v)
        else:
            block(M, L, s[1] if s else L, h, ink, v)
            for x, z in ((1, 1), (-1, 1), (-1, -1), (1, -1)):   # small lights in the corners
                a, b = L/2-.3, (s[1] if s else L)/2-.3
                M.box((x*a, h+.002, z*b), (.12, .008, .12), DARK)
        return True, {}
    if 'slab on the wall' in kind:
        for x in np.arange(-L/2+1.1, L/2, 2.2):
            e = min(x+1.1, L/2)
            M.prism(rounded(e-x+1.1-.008, w, .012, 1)+[(x-1.1+e)/2, 0.], h-.12, h, rgb(ink, TONE[v]), rgb(ink, TONE[v]*1.06), .012)
        M.box((0, h/2-.12, 0), (L-.2, h, w-.25), rgb(CONCRETE, .8), skip='bt')
        return True, {}
    if 'three concrete seat blocks' in kind:
        q = arc(L, radius or 9., 12) if path is None else np.asarray(path)
        p, t = along(q, .4)
        for j in range(3):
            g = np.linspace(j*t[-1]/3+.12, (j+1)*t[-1]/3-.12, 4)
            wall(M, np.c_[np.interp(g, t, p[:, 0]), np.interp(g, t, p[:, 1])], w, h, ink, (v+j) % 4, 9.)
        return True, {}
    if L and L < 5 and path is None and radius is None and re.search('block', kind):
        block(M, L, w, h, ink, v, .02)
        return True, {}
    if radius is None and 'curved' in kind:
        radius = 1.6*L
    for q in line(L, path, radius):
        wall(M, q, w, h, ink, v)
    return True, {}


def bleacher(M, kind, L, W, v):
    s = sizes(kind)
    d = W or (s[1] if s else None) or says(kind, 'wide') or 2.6
    m = re.search(r'(\w+) rows', kind)
    n = dict(three=3, four=4, five=5, six=6).get(m[1] if m else '', max(int(round(d/.55)), 3))
    seat = WHITE if 'white' in kind else (170, 173, 174, 2)
    go = d/n
    for j in range(n):
        z, y = d/2-go*(j+.35), .42+.3*j
        M.box((0, y, z), (L, .05, .26), rgb(seat, 1-.02*(j % 3)), front=rgb(seat, 1.06), skip='')
        if j:
            M.box((0, y-.3, z+.28), (L, .035, .24), rgb(seat, .84), skip='')
    k = max(int(round(L/1.9)), 1)
    for x in np.linspace(-L/2+.25, L/2-.25, k+1):
        M.tube([[x, .02, d/2-.05], [x, .3*n, -d/2+.05]], .026, STEEL, 5, caps=False)
        M.tube([[x, .02, d/2-.05], [x, .02, -d/2+.05], [x, .3*n+.1, -d/2+.05]], .026, STEEL, 5, caps=False)
        for j in range(n):
            z = d/2-go*(j+.35)
            M.tube([[x, .02, z], [x, .4+.3*j, z]], .02, STEEL, 4, caps=False)
    return True, {}


def rack(M, kind, L, W, count, v, seed, posts, path, radius):
    n = int(count or 1)
    if 'wide hoops' in kind:
        w = W or 2.
        for z in (-1, 1):
            M.box((0, .03, z*w/2), (L+.3, .08, .06), rgb(STEEL, .9), skip='b')
        for j, x in enumerate(np.linspace(-L/2, L/2, n)):
            hoop(M, x, 0., 90, 0, True, w, .75, .026, .16, False)
        return True, {}
    if re.search('rail', kind):
        rail(M, L, v)
        return True, {}
    if re.search('two slanted|field of', kind):
        d = 1.9 if 'field' in kind else 1.1
        for z in (-d/2, d/2):
            M.next(0, z)
            comb(M, L, v, mid=z)
        return True, {}
    m = re.search(r'racks of (\d+(?:\.\d+)?) m, each across the row', kind)
    if m:
        w = float(m[1])
        for x, z in posts if posts is not None and len(posts) else [(x, 0.) for x in np.linspace(-L/2+.4, L/2-.4, n)]:
            C = Mesh()
            comb(C, w, v)
            M.next(x, z)
            M.merge(C, (x, 0, z), 90)
        return True, {}
    if n == 1 and L < 3.2 or re.search('rack frame|upright bars|triangle', kind):
        comb(M, L, v)
        return True, {}
    if n == 1:
        n = int(round(L/.75))+1
    way = [0.]*n
    if posts is not None and len(posts):
        at = [q[:2] for q in posts]
        way = [0.]*len(at)
    elif path is not None and len(path):
        p, s = along(path, 1.)
        t = np.linspace(0, s[-1], n)
        at = np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]
        d = np.c_[np.interp(t+.4, s, p[:, 0])-np.interp(t-.4, s, p[:, 0]), np.interp(t+.4, s, p[:, 1])-np.interp(t-.4, s, p[:, 1])]
        way = 5*np.rint(np.degrees(np.arctan2(-d[:, 1], d[:, 0]))/5)
    else:
        at = [(x, 0.) for x in np.linspace(-L/2, L/2, n)]
    gap = L/max(len(at)-1, 1)
    behind = re.search('one behind the other|each across the row, at', kind)
    square = bool(re.search('ring|bright tops|white', kind)) or not behind and v == 2
    wide = min(.62, .78*gap) if behind and gap < 1 else .5 if square else .62
    bent = int(np.random.default_rng(seed).integers(0, len(at))) if len(at) > 4 else -1
    for k, ((x, z), w) in enumerate(zip(at, way)):              # one of a long row leans
        M.next(x, z)
        hoop(M, x, z, w+(0 if behind else 90), 3 if k == bent else v % 3, square, wide)
    return True, {}


def bollards(M, kind, L, W, count, v, seed, posts, path, radius):
    style = ('light' if re.search('bright top|bollard light|white top|light post', kind) else 'large' if re.search('thick|large', kind) else
             'wood' if re.search(r'low posts|wood', kind) else 'concrete' if 'concrete' in kind else 'slim' if re.search('slim|thin', kind) else 'steel')
    if posts is not None and len(posts):
        at = [q[:2] for q in posts]
    elif (count or 1) > 1 and L:
        at = [(x, 0.) for x in np.linspace(-L/2, L/2, int(count))]
    else:
        at = [(0., 0.)]
    m = re.search(r'(0\.\d+) m\b(?!,? apart)', kind)
    high = .72 if 'short posts' in kind else float(m[1]) if m and style in ('steel', 'light') and .55 < float(m[1]) < 1.1 else None
    r = np.random.default_rng(seed)
    kinds_ = r.choice(4, len(at), p=(.4, .27, .23, .1))
    for (x, z), k in zip(at, kinds_):
        M.next(x, z)
        post(M, x, z, style, int(k), high)
    if 'chain' in kind:
        for (a, b), (c, d) in zip(at[:-1], at[1:]):
            t = np.linspace(0, 1, 5)
            M.next((a+c)/2, (b+d)/2)
            M.tube(np.c_[a+(c-a)*t, .74-.22*(1-(2*t-1)**2), b+(d-b)*t], .012, DARK, 4, caps=False)
    return True, dict(round=len(at) == 1 and style != 'wood')


def picnic(M, kind, L, W, count, v, seed, posts, path, radius):
    L = round(L or 1.9, 1)
    ink = (RED if 'red' in kind else WHITE if 'white' in kind else YELLOW if 'yellow' in kind else None)
    if re.search('separate benches|long bench|on the west side|bench on one side|1 m deep', kind) and L > 1.9:
        c = ink or grey(kind, v)
        w = 1.0 if '1 m deep' in kind else .8
        r = np.random.default_rng(v)
        for j in range(5):
            M.box((0, .735, (j-2)*w/5), (L, .04, w/5-.01), rgb(c, TONE[v]*r.normal(1.02, .05)), skip='b')
        side = (1,) if re.search('on the west side|one side', kind) else (-1, 1)
        for s in side:
            for j in (-1, 1):
                M.box((0, .435, s*(w/2+.36)+j*.08), (L, .04, .15), rgb(c, TONE[v]*r.normal(1.02, .05)), front=rgb(c, 1.12), skip='b')
        for x in np.linspace(-L/2+.3, L/2-.3, max(int(round(L/1.9)), 1)+1):
            for z, y, d in [(0, .715, w-.15)]+[(s*(w/2+.36), .415, .3) for s in side]:
                for o in (-1, 1):
                    M.box((x, y/2-.03, z+o*(d/2-.04)), (.06, y+.06, .06), FRAME, skip='bt')
                M.box((x, y-.02, z), (.055, .05, d), FRAME, skip='b')
        return True, {}
    n = max(int(round(L/2.4)), 1) if L > 2.9 else 1
    name = 'picnic_warm' if (ink is None and re.search('wood', kind) and grey(kind, v) == CEDAR) or ink is not None else 'picnic'
    for j in range(n):
        m = longer(lib(name), L/n-(.03 if n > 1 else 0))
        f = {'from': np.array([157, 126, 84])} if name == 'picnic_warm' else {}
        if ink is not None:
            f['to'] = ink
        if W and .8 < W/np.ptp(m['p'][:, 2]) < 1.15:
            m['p'][:, 2] *= W/np.ptp(m['p'][:, 2])
        M.next((j-(n-1)/2)*L/n, 0.)
        M.put(boards(f, v)(m), ((j-(n-1)/2)*L/n, 0, 0))
    return True, {}


def seating(M, kind, L, W, count, v, seed, posts, path, radius):
    r = np.random.default_rng(v)
    at = [q[:2] for q in posts] if posts is not None and len(posts) else None
    if 'bleacher' in kind:
        return bleacher(M, kind, L, W, v)
    if 'lounger' in kind:
        for x, z in at or [(0., (j-(count-1)/2)*.95) for j in range(count)]:
            M.next(x, z)
            lounger(M, x, z, L or 1.8, .6, v)
        return True, {}
    if 'stool' in kind:
        n = int(count)
        return stools(M, at or [((j-(n-1)/2)*.62, .12*(-1)**j if n > 2 else 0.) for j in range(n)], .5 if '0.5' in kind else .58, v)
    if 'yellow seats' in kind:
        n = int(count)
        for k, (x, z) in enumerate(at or ([((j-(n-1)/2)*L/n, .45*(-1)**j) for j in range(n)] if n > 1 else [(0., 0.)])):
            M.next(x, z)
            shell(M, x, z, float(r.integers(0, 12)*30), (190, 150, 66, 0), (v+k) % 4)
        return True, {}
    ink = RED if 'red' in kind else (196, 128, 62, 0) if 'orange' in kind else WHITE if 'white' in kind else FRAME
    if 'ten red chairs' in kind:
        for j in range(3):
            M.box((0, .73, (j-1)*.3), (L-1.2, .04, .29), rgb(WOOD, TONE[v]*(1+.04*j)), skip='b')
        for x in (-1, 1):
            for z in (-1, 1):
                M.box((x*(L/2-.9), .34, z*.36), (.06, .74, .06), FRAME, skip='bt')
        for j in range(4):
            for s in (-1, 1):
                chair(M, (j-1.5)*(L-1.5)/4+r.normal(0, .05), s*.8, s*90+r.normal(0, 8), ink, FRAME, v)
        for s in (-1, 1):
            chair(M, s*(L/2-.35), r.normal(0, .06), 180 if s > 0 else 0, ink, FRAME, v)
        return True, {}
    shade = re.search(r'umbrella|parasol', kind)
    round_ = 'round' in kind or shade
    top = WHITE if round_ and not shade else rgb(WOOD, 1.05)
    table(M, .4 if round_ else .48, .74, top, FRAME, not round_)
    n = 5 if 'five chairs' in kind else 0 if shade and 'chairs' not in kind else 4 if L and L > 1.7 or 'four' in kind or v % 2 else 3
    for j in range(n):
        a = 360*j/n+r.normal(0, 9)+45*(v % 2)
        d = r.uniform(.6, .78)
        chair(M, d*np.cos(np.radians(a)), -d*np.sin(np.radians(a)), a+180+r.normal(0, 7), rgb(ink, r.normal(1, .04)), FRAME, v)
    if shade:
        w = (says(kind, 'side|wide') or 1.8)/2
        c = (45, 140, 140, 0) if 'turquoise' in kind else (58, 60, 64, 0) if 'dark' in kind else (206, 203, 193, 0)
        square = 'square' in kind
        k, s = (4, np.pi/4) if square else (8, 0.)
        w = w*np.sqrt(2) if square else w
        M.tube([[0, .7, 0], [0, 2.52, 0]], .022, DARK, 6, caps=False)
        M.turned([(w, 2.02), (w, 2.12), (.02, 2.5)], [rgb(c, .93), (rgb(c, .97), rgb(c, 1.06))], k, start=s, flat=True)
        M.turned([(.27, -.02), (.27, .05), (.05, .08)], DARK, 8, cap=False)
    return True, {}


def shell(M, x, z, look, ink, v):
    """a low plastic seat, round, with a back around it"""
    B = Mesh()
    c = rgb(ink, TONE[v])
    B.turned([(.27, 0.), (.3, .33), (.3, .36)], [(rgb(c, .8), c), rgb(c, 1.05)], 10, (0., .04), cap=False)
    B.turned([(.3, .36), (.22, .34)], rgb(c, .95), 10, (0., .04))
    a = np.radians(np.linspace(-28, 208, 9))
    q = np.c_[.36*np.cos(a), -.34*np.sin(a)+.02]
    h = np.interp(np.degrees(a), [-28, 20, 90, 160, 208], [.42, .52, .68, .52, .42])
    k, m = np.arange(len(q)-1), len(q)
    f = np.r_[np.c_[k, k+1, k+1+m], np.c_[k, k+1+m, k+m]]
    out = np.c_[unit(q)[:, 0], np.full(m, .1), unit(q)[:, 1]]
    rows = lambda *w: np.concatenate([np.c_[q[:, 0]*a, np.broadcast_to(y, m), q[:, 1]*a] for a, y in w])
    ink = lambda *w: np.concatenate([np.tile(np.asarray(rgb(c, a), 'f8'), (m, 1)) for a in w])
    B.add(rows((1., .02), (1.06, h)), np.r_[out, out], ink(.8, 1.), f)
    B.add(rows((1.06, h), (.86, h-.01)), [0, 1, 0], ink(1.1, 1.1), f)
    B.add(rows((.86, h-.01), (.82, .3)), np.r_[-out, -out], ink(.95, .85), f)
    M.merge(B, (x, 0, z), look+90)


def planter(M, kind, L, W, count, v, seed, posts, path, radius):
    s = sizes(kind)
    w = W or says(kind, 'wide') or (s[1] if s else None)
    h = says(kind, 'high')
    n = int(count or 1)
    out = []

    def many(q, h, t, ink, spots, **k):
        for j, (x, z) in enumerate(spots):
            M.next(x, z)
            for (m, a, y, b, g, f) in tub(M, np.asarray(q)+[x, z], h, t, ink, (v+j) % 4, **k):
                out.append((m, a, y, b, g, f))
    if 'box of light stone' in kind:                            # solid blocks, the photo shows no plants
        block(M, L, w or .75, h or .55, GRANITE, v, .03)
        return True, {}
    if 'round concrete planter' in kind:
        a = np.arange(18)*2*np.pi/18
        r = (w or 1.9)/2
        h = h or .6                                             # a bowl, as the site has them there
        many(.96*np.c_[r*np.cos(a), r*np.sin(a)], h, .05, BOWL, [(0., 0.)], tall=.3, side_=False)
        c = [rgb(BOWL, TONE[v]*k) for k in (.55, .62, .8, .92, 1., 1.08)]
        M.turned([(.68*r, -.1), (.68*r, .03), (.8*r, .2*h), (.9*r, .47*h), (.96*r, .75*h), (r, h-.04), (.96*r, h)], [c[0], (c[0], c[1]), (c[1], c[2]), (c[2], c[3]), (c[3], c[4]), c[5]], 18, cap=False)
    elif 'round ends' in kind:
        q = rounded(L, w or 1., .5, 5)
        many(q, .55, .05, DARK, [q2[:2] for q2 in posts] if posts is not None and len(posts) else [(0., 0.)] if n == 1 else [(x*1.95, (j-1.5)*1.85) for x in (-1, 1) for j in range(4)], plants=.55, tall=.25)
    elif 'trough' in kind:
        r = np.random.default_rng(seed)
        spots = [q[:2] for q in posts] if posts is not None and len(posts) else [(0., 0.)] if n == 1 else [((j % 5-2)*1.5+r.normal(0, .15), (j//5-2)*1.35+r.normal(0, .15)) for j in range(n)]
        for j, p in enumerate(spots):
            a, b = r.uniform(.55, 1.), r.uniform(.4, .55)
            many(rounded(a, b, .05, 1), r.uniform(.28, .4), .06, STONE, [p], tall=.12, level=.03)
    elif re.search('garden|wood', kind):
        q = s or (L, w or 1.3)
        a, b = (L, w or q[1]) if L else q
        spots = [q2[:2] for q2 in posts] if posts is not None and len(posts) else [((j % 2-.5)*(a+.9) if n > 1 else 0., (j//2-(n-1)//4)*(b+.7)) for j in range(n)]
        many(rounded(a, b, .02, 1), h or .42, .045, (101, 80, 60, 5), spots, plants=.7, tall=.32)
    elif 'wedge' in kind:
        a, b = L/2, (w or 2.)/2
        many([(-a, -b), (a, -b), (a, -b+.7), (-a, b)], .5, .06, WARM, [(0., 0.)])
    elif 'with a tree' in kind:
        # the tree itself belongs to the trees of the site
        many(rounded(L, W or L, .02, 1), h or .45, .3, PALE, [(0., 0.)], plants=.45, tall=.25)
    else:
        many(rounded(L or w, w or 1.2, .03, 1), h or .55, .1 if 'timber' not in kind else .06, CONCRETE if v % 2 else PALE, [(0., 0.)])
    return True, dict(plants=out)


def stones(M, kind, L, W, count, v, seed, posts, path, radius):
    r = np.random.default_rng(300+seed)
    n = int(count or 1)
    ink = rgb((150, 147, 140, 4), 1.) if re.search('white|pale|light', kind) else None
    d = [float(x) for x in re.findall(r'(\d+(?:\.\d+)?)(?= ?(?:-|to|x|by|m\b))', kind) if float(x) < 3.2]
    m = re.search(r'(\d+\.\d+) ?(?:-|to) ?(\d+(?:\.\d+)?) ?m\b', kind)
    lo, hi = (float(m[1]), float(m[2])) if m else (.55, 1.)
    s = sizes(kind)
    if 'upright' in kind:
        h = 1.5 if '1.8' in kind else 1.
        stone(M, 0, 0, .55, seed, b=.45, h=h)
        return True, dict(round=True)
    if n == 1 and 'ring' not in kind:
        several = 'points' in kind or re.search('boulders|stones', kind)
        a = s[0] if s and 'more than' not in kind else r.uniform(max(lo, .55*hi), hi) if several and m else L if L and L < 3.2 else says(kind, r'(?=,|$|on|with|high)') or (d[0] if d else .9)
        a *= r.uniform(.85, 1.1) if several and not m else 1.
        stone(M, 0, 0, a, seed, ink, s[1] if s else None, says(kind, 'high') or (1.15 if 'split' in kind else .3 if 'flat' in kind else None))
        return True, dict(round=not s)
    size = lambda: lo+(hi-lo)*r.beta(1.6, 2.2)
    if posts is not None and len(posts):
        at = [(q[0], q[1], size()) for q in posts]
    elif 'ring' in kind:
        lo, hi = .6, 1.2
        a, b = (s or (16., 14.))
        k = int(np.pi*(a+b)/2/.98)
        t = np.arange(k)*2*np.pi/k
        at = [(a/2*np.cos(q)*r.normal(1, .02), b/2*np.sin(q)*r.normal(1, .02), size()) for q in t]
    elif 'bank' in kind or 'heap' in kind:
        w = 3.
        at = []
        for _ in range(n*30):
            x, z, q = r.uniform(-L/2, L/2), r.uniform(-w/2, w/2), size()
            z += 1.2*(1-(2*x/L)**2) if 'curved' in kind else 0.
            if all((x-a)**2+(z-b)**2 > (.36*(q+c))**2 for a, b, c in at):
                at.append((x, z, q))
            if len(at) == n:
                break
    elif re.search('row|arc|side by side|single boulders|two light|along the pond', kind):
        if 'row' in kind and re.search(r'0\.[56] m', kind):
            lo, hi = .45, .65
        L = max(L or 0, .8*n*lo)
        x = np.linspace(-L/2, L/2, n)
        bow = L*.2 if re.search('arc|curved', kind) else 0.
        at = [(a+r.normal(0, .06), bow*(1-(2*a/L)**2)-bow/2+r.normal(0, .07), min(size(), 1.05*L/max(n-1, 1))) for a in x]
    else:                                                       # a loose group
        at = []
        R = .62*hi*np.sqrt(n)+.2
        for _ in range(900):
            a, q = r.uniform(0, 2*np.pi), size()
            x, z = R*np.sqrt(r.random())*np.array([np.cos(a), np.sin(a)])
            if all((x-u)**2+(z-w)**2 > (.52*(q+c))**2 for u, w, c in at):
                at.append((x, z, q))
            if len(at) == n:
                break
    for k, (x, z, q) in enumerate(at):
        M.next(x, z)
        stone(M, x, z, q, seed*7+k, ink)
    return True, {}


def hydrant(M, kind, L, W, count, v, seed, posts, path, radius):
    if 'light post' in kind:
        post(M, 0, 0, 'light', v, .9)
        return True, {}
    m = lib('hydrant_plain' if v % 2 else 'hydrant')
    if re.search('pale|light top', kind):
        y = np.abs(m['c'][:, :3]-[175, 143, 38]).sum(1) < 40
        m['c'][y] = (201, 190, 128, 0)
    m['c'] = rgb(m['c'], TONE[v])
    M.put(m, turn=0, tilt=LEAN[v])
    return True, {}


def postbox(M, kind, L, W, count, v, seed, posts, path, radius):
    c = rgb((144, 34, 36, 0), TONE[v])
    w, d, y0, y1 = .52, .46, .16, 1.02
    for x in (-1, 1):
        for z in (-1, 1):
            M.box((x*(w/2-.05), .04, z*(d/2-.05)), (.05, .26, .05), SHADE, skip='bt')
    M.box((0, (y0+y1)/2, 0), (w, y1-y0, d), rgb(c, .97), skip='t')
    a = np.radians(np.linspace(0, 180, 7))
    q = np.c_[d/2*np.cos(a), y1+.24*np.sin(a)]                  # a round top from front to back
    for (z0, h0), (z1, h1) in zip(q[:-1], q[1:]):
        M.quad([-w/2, h0, z0], [w/2, h0, z0], [w/2, h1, z1], [-w/2, h1, z1], rgb(c, 1.05))
    for s in (-1, 1):
        P = np.c_[np.full(len(q), s*w/2), q[:, 1], q[:, 0]]
        M.add(P, [s, 0, 0], c, np.c_[np.zeros(len(q)-2, int), np.arange(1, len(q)-1), np.arange(2, len(q))])
    M.box((0, 1.12, d/2-.03), (.36, .1, .05), rgb(c, .8), turn=lean(-30))
    M.box((0, 1.13, d/2+.0), (.3, .025, .03), (26, 28, 30, 0), turn=lean(-30))
    M.box((0, .72, d/2+.004), (.34, .2, .008), WHITE, skip='bk')
    for s in (-1, 1):
        M.box((s*(w/2+.004), .74, 0), (.008, .3, .32), WHITE, skip='b')
        M.box((s*(w/2+.007), .78, 0), (.008, .1, .32), NAVY, skip='b')
    return True, {}


def flagpole(M, kind, L, W, count, v, seed, posts, path, radius):
    h = says(kind, 'high') or (5. if 'banner' in kind else 7.)
    M.turned([(.13, -.05), (.13, .05), (.06, .09), (.055, .4)], [(rgb(CONCRETE, .8),)*2, STEEL, STEEL], 9, cap=False)
    M.tube([[0, .08, 0], [0, h, 0]], .045 if h > 5.5 else .036, (176, 178, 176, 2), 8, r2=.024)
    M.turned([(.0, h-.01), (.05, h+.03), (.05, h+.07), (0., h+.11)], (176, 150, 80, 2), 7, cap=False)
    u = np.linspace(0, 1, 6)
    if 'banner' in kind:                                        # a long cloth held by the pole
        rows = np.linspace(0, 1, 7)
        p = np.array([[[.05+.62*a*(1-.45*b), h-.15-2.5*b, .05*np.sin(5*a+3*b)*a] for a in u[::1]] for b in rows])
        sheet(M, p, rgb(NAVY if v % 2 else (42, 104, 140, 0), 1.1))
    elif 'flag' in kind.replace('flagpole', ''):
        rows = np.linspace(0, 1, 5)
        p = np.array([[[.03+1.5*a, h-.12-.8*b-.22*a*a, .1*np.sin(6*a+1.4*b+v)*a] for a in np.linspace(0, 1, 8)] for b in rows])
        sheet(M, p, rgb(NAVY, 1.15))
    else:
        M.tube([[.045, 1.2, 0], [.05, h-.3, 0]], .006, WHITE, 3, caps=False)
    return True, {}


def guide(M, kind, L, W, count, v, seed, posts, path, radius):
    if 'on a base' in kind:
        m = lib('directory')
        m['p'][:, 0] *= (L or .9)/np.ptp(m['p'][:, 0])
        M.put(m)
        return True, {}
    w = L or 1.2
    if 'on a post' in kind:
        M.tube([[0, -.1, 0], [0, 2.35, 0]], .038, (150, 153, 153, 2), 8)
        M.box((0, 2.0, .05), (w, .42, .035), NAVY, skip='')
        M.box((0, 1.775, .069), (w, .03, .004), WHITE, skip='bk')
        M.box((-.12*w, 2.03, .069), (w*.6, .05, .004), WHITE, skip='bk')
        return True, {}
    m = longer(lib('board'), w)
    y = m['p'][:, 1]
    m['p'][:, 1] = np.where(y > .1, y+(says(kind, 'high') or 1.9)-y.max(), y)
    M.put(m)
    return True, {}


def lamp(M, kind, L, W, count, v, seed, posts, path, radius):
    if 'double lamp' in kind:
        m = lib('double')
        M.put(m, tilt=LEAN[v] if v < 3 else (0, 0))
        f = m['c'][:, 0] == 171
        out = []
        for lo in (True, False):
            q = m['p'][f & ((m['p'][:, 1] < 5.5) == lo)]
            c = q.mean(0)
            out.append([round(float(c[0]), 3), round(float(q[:, 1].min()), 3), round(float(c[2]), 3), .242, 2])
        return True, dict(lamps=out)
    if re.search('globe lamp on arm', kind):
        M.put(lib('mall'), tilt=LEAN[v] if v < 3 else (0, 0))
        if 'banner' in kind:                                    # the colours of the banners that hang there
            tones = [(37, 82, 122), (56, 105, 139), (64, 120, 154), (90, 179, 200), (144, 208, 217)]
            u, w = np.linspace(0, 1, 4), np.linspace(0, 1, 8)
            p = np.array([[[.1+.62*a, 3.62-1.36*b, .025*np.sin(4*a+3*b)] for a in u] for b in w])
            c = np.array([[np.r_[tones[min(int(b*4.99), 4)], 0]*np.r_[1.02 if (i+j) % 2 else .97, 1, 1, 1] for j, a in enumerate(u)] for i, b in enumerate(w)])
            sheet(M, p, c)
        return True, dict(lamps=[[0, 4.22, 0, .2, 1]])
    if re.search('road lamp|street lamp|tall|four lamp|signal', kind):
        four = 'four lamp' in kind
        high = 11. if four else 9. if 'tall' in kind else 7.6
        reach = .9 if four else 2.4 if 'tall' in kind or 'over the road' in kind else 1.9
        m = lib('road')
        p = m['p']
        now, top = p[:, 1].max(), p[:, 1] > 5
        head = top & (p[:, 0] > .17)
        p[head, 0] = .17+1.5*(p[head, 0]-.17)
        p[top, 0] += np.clip((p[top, 0]-.07)/.1, 0, 1)*(reach-p[top, 0].max())
        p[:, 1] += np.where(p[:, 1] > 2.5, high-now, 0)
        # a taller lamp is a little stouter
        low = p[:, 1] < high-1.
        p[low, 0] *= 1.25
        p[low, 2] *= 1.25
        lens = m['c'][:, 0] == 171
        c = p[lens].mean(0)
        for a in ((0, 90, 180, 270) if four else (0,)):
            f = np.ones(len(m['i']), bool) if a == 0 else p[m['i']][:, :, 1].min(1) > high-.9
            M.put(dict(m, i=m['i'][f], t=m['t'][f]), turn=a, tilt=(0, 0))
        lamps = [[round(float(c[0]*np.cos(np.radians(a))), 3), round(float(c[1]), 3), round(float(-c[0]*np.sin(np.radians(a))), 3), .242, 2] for a in ((0, 90, 180, 270) if four else (0,))]
        if 'signal' in kind:
            signals(M, v)
        return True, dict(lamps=lamps)
    m = lib('globe')
    k = (says(kind, r'(?=$|high)') or 4.2)/4.2
    m['p'][:, 1] += np.where(m['p'][:, 1] > 1.5, 4.2*(k-1), 0)
    M.put(m, tilt=LEAN[v] if v < 3 else (0, 0))
    if 'sign on the post' in kind:
        M.box((0, 2.35, .07), (.45, .5, .012), NAVY, skip='')
        M.box((0, 2.45, .078), (.34, .05, .004), WHITE, skip='bk')
    y = float(m['p'][m['c'][:, 0] == 171][:, 1].mean())
    return True, dict(lamps=[[0, round(y, 3), 0, .182, 0]], round='sign on' not in kind)


def signals(M, v):
    """signal heads on the post: three lenses in a dark case, a sign for people walking"""
    for a, y, s in ((0., 3.5, 1.), (180., 3.5, 1.), (90., 2.6, .75)):
        B = Mesh()
        B.box((0, 0, .24), (.3*s, .92*s, .2*s), (28, 30, 32, 0), skip='')
        for j, c in enumerate(((120, 34, 30, 0), (130, 100, 36, 0), (36, 92, 66, 0))):
            z = .24+.1*s+.002
            t = np.arange(8)*np.pi/4
            B.add(np.c_[.1*s*np.cos(t), .3*s*(1-j)+.1*s*np.sin(t), np.full(8, z)], [0, 0, 1], c, np.c_[np.zeros(6, int), np.arange(1, 7), np.arange(2, 8)])
        B.box((0, 0, .1), (.05, .06, .2), SHADE, skip='fk')
        M.merge(B, (0, y, 0), a)


def phone(M, kind, L, W, count, v, seed, posts, path, radius):
    M.put(lib('phone'))
    return True, dict(lamps=[[round(float(lib('phone')['p'][:, 0].max()-.1), 3), 3.36, 0, .1, 2]])


def busstop(M, kind, L, W, count, v, seed, posts, path, radius):
    if re.search('long glass roof', kind):
        return None
    if re.search('^bus shelter', kind):
        r = shelter(M, kind, L, W, count, v, seed, posts, path, radius)
        if 'stop pole' in kind:
            pole(M, (L or 4)/2+.9, 1.1, v)
        return r
    pole(M, 0, 0, v)
    return True, {}


def pole(M, x, z, v):
    B = Mesh()
    B.tube([[0, -.1, 0], [0, 3.05, 0]], .032, (150, 154, 156, 2), 7)
    B.box((.26, 2.7, 0), (.44, .56, .012), WHITE, skip='')
    for s in (-1, 1):
        B.box((.26, 2.83, s*.009), (.44, .3, .004), (26, 74, 134, 0), skip='b')
        B.box((.26, 2.5, s*.009), (.44, .1, .004), (214, 170, 40, 0), skip='b')
    B.box((.0, 1.45, .045), (.24, .42, .03), DARK, skip='')
    B.box((.0, 1.45, .062), (.2, .37, .002), WHITE, skip='bk')
    M.merge(B, (x, 0, z), 0, LEAN[v])


def shelter(M, kind, L, W, count, v, seed, posts, path, radius):
    s = sizes(kind)
    L, d = L or (s[0] if s else 3.8), (W or (s[1] if s else 1.5))-.3
    h, metal = 2.35, (84, 90, 94, 2)
    curved = 'curved' in kind
    n = max(int(round(L/1.35)), 2)
    X = np.linspace(-L/2+.05, L/2-.05, n+1)
    for x in X:
        M.box((x, h/2-.05, -d/2), (.06, h+.1, .06), metal, skip='bt')
    for x in (X[0], X[-1]):
        M.box((x, h/2-.05, d/2-.25), (.06, h+.1, .06), metal, skip='bt')
        M.box((x, h, -.06), (.05, .06, d+.1), metal)
    for a, b in zip(X[:-1], X[1:]):                             # back of glass, clear of the ground
        M.quad([a+.04, .18, -d/2], [b-.04, .18, -d/2], [b-.04, 2.1, -d/2], [a+.04, 2.1, -d/2], GLASS)
        M.box(((a+b)/2, .16, -d/2), (b-a-.06, .04, .04), metal)
        M.box(((a+b)/2, 2.12, -d/2), (b-a-.06, .04, .04), metal)
    for x in (X[0], X[-1]):
        if 'dark end' in kind and x == X[0]:                    # board with a map
            M.box((x, 1.2, -.12), (.09, 1.9, d-.4), (38, 42, 48, 0), skip='')
            for q in (-1, 1):
                M.box((x+q*.05, 1.25, -.12), (.004, 1.6, d-.56), (120, 138, 146, 0), skip='b')
        else:
            M.quad([x, .18, d/2-.3], [x, .18, -d/2+.04], [x, 2.1, -d/2+.04], [x, 2.1, d/2-.3], GLASS)
    if curved:
        a = np.linspace(-1, 1, 7)
        z, y = a*(d/2+.25)+.05, h+.34-.3*a*a
        P = np.array([[[x, y[j], z[j]] for x in (-L/2-.1, L/2+.1)] for j in range(7)])
        sheet(M, P, (196, 197, 190, 0))
        sheet(M, P-[0, .04, 0], (150, 152, 148, 0))
    else:
        M.box((0, h+.06, .03), (L+.2, .06, d+.45), metal, skip='tb')
        M.quad([-L/2-.08, h+.08, d/2+.24], [L/2+.08, h+.08, d/2+.24], [L/2+.08, h+.08, -d/2-.18], [-L/2-.08, h+.08, -d/2-.18], GLASS)
        for x in X[1:-1]:
            M.box((x, h+.05, .03), (.04, .05, d+.42), metal, skip='b')
    b = min(L-.9, 2.2)
    for j in range(3):
        M.box((0, .46, -d/2+.2+.12*j), (b, .035, .1), rgb(WOOD, 1.05-.04*j), skip='')
    for x in (-b/2+.25, b/2-.25):
        M.box((x, .2, -d/2+.32), (.06, .48, .28), metal, skip='bt')
    return True, {}


def bin_(M, kind, L, W, count, v, seed, posts, path, radius):
    s = sizes(kind)
    m = longer(lib('bins'), (s[0] if s else L or 1.5))
    m['p'][:, 1] *= min((says(kind, 'high') or 1.1)/1.1, 1.3)
    M.put(m)
    return True, {}


def water(M, kind, L, W, count, v, seed, posts, path, radius):
    if re.search('splash|pond', kind):
        return None
    if 'drinking' in kind or not L:
        M.put(lib('tap'))
        return True, {}
    r, h, t = L/2, (says(kind, 'high') or .65), .38
    a = np.arange(29)*2*np.pi/28
    q = np.c_[(r-t/2)*np.cos(a), -(r-t/2)*np.sin(a)]
    M.sweep(q, [(-t/2, -.2), (-t/2, h-.03), (-t/2+.03, h), (t/2-.03, h), (t/2, h-.03), (t/2, -.2)][::1],
            [(rgb(PALE, .72), PALE), (rgb(PALE, 1.1),)*2, (rgb(PALE, 1.04),)*2, (rgb(PALE, 1.1),)*2, (PALE, rgb(PALE, .72))], ends=False, tone=np.r_[np.random.default_rng(v).normal(1, .03, 28), 1])
    M.at[0] = (0., 0.)
    p, n, c, i, lev, k, line_ = zip(*M.parts)
    M.parts = [(a_, b_, c_, d_, e_, f_, np.zeros_like(g_)) for a_, b_, c_, d_, e_, f_, g_ in M.parts]
    s = np.arange(28)
    M.add(np.r_[np.c_[(r-t)*np.cos(a[:28]), np.full(28, h-.14), -(r-t)*np.sin(a[:28])], [[0, h-.14, 0]]], [0, 1, 0], (55, 85, 100, 6), np.c_[s, (s+1) % 28, np.full(28, 28)])
    M.turned([(.35, .1), (.28, h+.12), (.5, h+.2), (.5, h+.26)], [rgb(PALE, .9), PALE, rgb(PALE, 1.05)], 14)
    return True, {}


# ---- shapes told by numbers: rows of the list with a `look`. They stand where somebody on the ground saw the thing or
# where its shadow gave the measure (seen.json); q holds the numbers, every one has a value for the case that it is missing

GALVANISED, BROWN, SILVER = (150, 154, 155, 2), (108, 101, 92, 2), (178, 181, 182, 2)
LAMPS_INK = dict(grey=GALVANISED, brown=BROWN, dark=BODY, black=BLACK)
YELLOWISH = (174, 148, 88, 0)              # paint, not stone


def faces(M, p, ink):
    """flat faces of a convex body: rows of corners from ring to ring, both ends closed"""
    p = np.asarray(p, 'f8')
    mid = p.reshape(-1, 3).mean(0)

    def face(c, k):
        c = np.asarray(c)
        n = np.cross(c[2]-c[0], c[-1]-c[1])
        c = c if n@(c.mean(0)-mid) > 0 else c[::-1]
        n = np.cross(c[1]-c[0], c[-1]-c[0])
        M.add(c, unit(n), k, np.c_[np.zeros(len(c)-2, int), np.arange(1, len(c)-1), np.arange(2, len(c))])
    for a, b in zip(p[:-1], p[1:]):
        for j in range(p.shape[1]):
            e = (j+1) % p.shape[1]
            up = np.cross(b[j]-a[j], a[e]-a[j])
            face([a[j], a[e], b[e], b[j]], rgb(ink, 1.05 if abs(up[1]) > .7*np.linalg.norm(up) else .97))
    face(p[0], ink), face(p[-1], ink)


def plate(M, mid, size, ink):
    """a thin sheet that shows to the front, +z"""
    (x, y, z), (a, b) = mid, size
    M.quad([x-a/2, y-b/2, z], [x+a/2, y-b/2, z], [x+a/2, y+b/2, z], [x-a/2, y+b/2, z], ink)


def head(M, tip, y, ink, long=.75, wide=.3, turn=0., down=0.):
    """flat head of a road lamp, its top at y, its end `tip` metres from the post; the glass below. Returns the light"""
    B = Mesh()
    rows = [(-long, .055, -.02, -.085), (-long*.72, wide*.42, -.006, -.095), (-long*.3, wide/2, 0., -.085), (-.05, wide*.43, -.012, -.07), (0., wide*.3, -.028, -.058)]
    faces(B, [[[x, t, -w], [x, t, w], [x, b, w*.86], [x, b, -w*.86]] for x, w, t, b in rows], ink)
    g, w = long*.52, wide*.62
    B.box((-long*.43, -.099, 0), (g, .012, w), rgb(ink, .7), skip='tb')
    B.quad([-long*.43-g/2, -.105, -w/2], [-long*.43+g/2, -.105, -w/2], [-long*.43+g/2, -.105, w/2], [-long*.43-g/2, -.105, w/2], LENS)
    M.merge(B, (tip*np.cos(np.radians(turn)), y, -tip*np.sin(np.radians(turn))), turn)
    r = tip-long*.43
    return [r*np.cos(np.radians(turn)), y-.105, -r*np.sin(np.radians(turn)), .242, 2]


def mast(M, high, foot, top, ink, plate_=.17):
    """a round post that gets thinner upwards, with foot plate, bolts and a small door"""
    k = high/9.
    M.turned([(plate_, -.1), (plate_, .025), (foot*1.25, .04), (foot*1.22, .2), (foot, .24)], [(rgb(CONCRETE, .8),)*2, rgb(ink, .85), rgb(ink, .9), rgb(ink, .9)], 12, cap=False)
    for j in range(4):
        a = np.pi/4+j*np.pi/2
        M.box((plate_*.78*np.cos(a), .045, plate_*.78*np.sin(a)), (.035, .05, .035), rgb(ink, .7), skip='b')
    M.tube([[0, .2, 0], [0, high*.5, 0], [0, high, 0]], foot, ink, 10, caps=False, r2=top)
    M.box((0, .62*min(k, 1.2), foot-.004), (.09, .2, .016), rgb(ink, .84), skip='bk')


def curved(reach, rise, y, n=9):
    """a quarter of an ellipse from the post at y up to its highest place `reach` away"""
    a = np.linspace(0, np.pi/2, n)
    return np.c_[reach*(1-np.cos(a)), y+rise*np.sin(a), np.zeros(n)]


def traffic(M, x, y, look, lens=3, ink=(28, 30, 32, 0)):
    """a signal head: lenses in a dark case, looking to `look`"""
    B = Mesh()
    B.box((0, 0, 0), (.32, .33*lens, .16), ink, skip='')
    for j, c in enumerate(((132, 34, 30, 0), (140, 104, 36, 0), (36, 98, 70, 0))[:lens]):
        t, v = np.arange(10)*np.pi/5, .33*((lens-1)/2-j)
        B.add(np.c_[.1*np.cos(t), v+.1*np.sin(t), np.full(10, .083)], [0, 0, 1], c, np.c_[np.zeros(8, int), np.arange(1, 9), np.arange(2, 10)])
        q = np.radians(np.linspace(8, 172, 6))                  # a hood over every lens
        a = np.array([[[.125*np.cos(e), v+.125*np.sin(e), z] for e in q] for z in (.08, .2)])
        sheet(B, a, rgb(ink, 1.15))
    M.merge(B, (x[0], y, x[1]), look+90)


def road_lamp(M, q, L, W, count, v, seed, posts, path, radius):
    high, reach, rise = q.get('high', 9.5), q.get('reach', 3.), q.get('rise', 2.5)
    ink = rgb(LAMPS_INK[q.get('tone', 'grey')], TONE[v])
    top, long = .052, .75
    join = high-.045-rise
    if q.get('foot'):                                           # a light square foot
        M.prism(rounded(.62, .62, .03, 1), -.15, .06, rgb(PALE, .95), rgb(PALE, 1.05), .01)
    mast(M, join, .105 if high > 10.5 else .095, top+.012, ink)
    c = curved(reach-long+.05, rise, join)
    M.tube(c, top+.012, ink, 8, caps=False, r2=.034)
    M.tube([[0, join-.09, 0], [0, join+.03, 0]], top+.026, rgb(ink, .9), 10, caps=False)
    lamps = [head(M, reach, high, rgb(ink, .96), long)]
    if 'rod' in q:                                              # a camera or an aerial on a thin rod above the bend
        x, y = c[4][0], c[4][1]
        M.tube([[x, y, 0], [x, y+q['rod'], 0]], .014, rgb(ink, .85), 5, caps=False)
        M.box((x, y+q['rod'], 0), (.2, .12, .11), rgb(WHITE, .95), skip='')
        M.box((x+.105, y+q['rod'], 0), (.012, .08, .08), (30, 32, 36, 0), skip='l')
    if q.get('box'):
        M.box((0, q['box'], .15), (.24, .34, .17), rgb(ink, .92), skip='')
        M.box((0, q['box']+.12, .07), (.05, .03, .06), rgb(ink, .8), skip='fk')
    if q.get('board'):                                          # a small sign that shows to both sides
        y, w, h = q['board']
        M.box((0, y, .095), (w, h, .012), rgb(SILVER, .9), skip='fk')
        plate(M, (0, y, .102), (w, h), WHITE)
        plate(M, (0, y+h*.2, .104), (w*.72, h*.32), (62, 66, 70, 0))
        plate(M, (0, y-h*.24, .104), (w*.6, h*.12), (62, 66, 70, 0))
        M.box((0, y, .07), (.05, h*.8, .05), rgb(ink, .8), skip='fk')
    if q.get('blades'):                                         # two blades with street names, below them a small board
        for y, a, c in ((3.05, 60, BLUE), (2.8, -30, rgb(PALE, 1.1, 0))):
            B = Mesh()
            B.box((.44, 0, 0), (.78, .2, .012), c, skip='')
            for s in (-1, 1):
                B.box((.46, 0, s*.0075), (.5, .055, .003), WHITE if c is BLUE else (60, 66, 72, 0), skip='b')
            M.merge(B, (0, y, 0), a)
        M.box((0, 2.3, .1), (.42, .55, .014), (46, 50, 54, 0), skip='')
        plate(M, (0, 2.2, .109), (.34, .16), (198, 112, 40, 0))
        plate(M, (0, 2.44, .109), (.34, .05), WHITE)
    for arm in q.get('arms', []):                               # straight arms with signals or a sign
        a = arm['turn']
        B = Mesh()
        l, y = arm['long'], arm['high']
        B.tube([[0, y-.32, 0], [l*.35, y-.08, 0], [l, y, 0]], .058, ink, 8, r2=.034)
        B.tube([[0, y-.42, 0], [0, y-.2, 0]], .085, rgb(ink, .88), 10, caps=False)
        for x in arm.get('heads', []):                          # they look back along the road, square to the arm
            traffic(B, (min(x, l-.12), -.16), y-.12, 90)
            B.box((min(x, l-.12), y-.1, -.06), (.05, .2, .08), rgb(ink, .8), skip='fk')
        if arm.get('sign'):
            w, h = arm['sign']
            B.box((l-w/2-.1, y-.05, .07), (w, h, .014), rgb(SILVER, .85), skip='f')
            plate(B, (l-w/2-.1, y-.05, .078), (w, h), WHITE)
            plate(B, (l-w/2-.1, y-.05, .08), (w*.88, h*.84), (32, 92, 66, 0))
            plate(B, (l-w/2-.1, y+.03, .082), (w*.66, h*.14), WHITE)
            plate(B, (l-w/2-.1, y-.16, .082), (w*.5, h*.12), WHITE)
        M.merge(B, (0, 0, 0), a)
    for y, a in q.get('low', []):                               # signal heads on the post
        r = np.radians(a)
        traffic(M, (.23*np.cos(r), -.23*np.sin(r)), y, a, 3)
        M.box((.12*np.cos(r), y, -.12*np.sin(r)), (.12, .05, .12), rgb(ink, .8), skip='')
    return True, dict(lamps=[[round(float(e), 3) for e in l] for l in lamps])


def square_lamp(M, q, L, W, count, v, seed, posts, path, radius):
    """the lamps of University Square: four spots in a cluster, a thin rod above them, one domed head lower down
    on a curved arm (to +x), a banner below it"""
    spots, dome, reach, high = q.get('spots', 10.), q.get('dome', 6.9), q.get('reach', 1.4), q.get('high', 11.2)
    ink = rgb(BLACK, TONE[v]*1.04)
    M.turned([(.2, -.1), (.2, .03), (.15, .06), (.128, .3), (.118, 2.3), (.135, 2.34), (.135, 2.4), (.085, 2.5)],
             [(rgb(CONCRETE, .8),)*2, FLANGE, ink, ink, rgb(ink, 1.1), rgb(ink, 1.1), rgb(ink, 1.1)], 12, cap=False)
    M.tube([[0, 2.45, 0], [0, 6., 0], [0, spots+.1, 0]], .082, ink, 10, r2=.055)
    M.tube([[0, spots+.05, 0], [0, high, 0]], .016, rgb(ink, 1.1), 6)
    M.turned([(.062, spots-.32), (.075, spots-.3), (.075, spots+.1), (.03, spots+.16)], rgb(ink, .92), 10, cap=False)
    for j in range(4):                                          # spots: short barrels that look down and out
        a = np.radians(45+90*j)
        o, u = np.array([np.cos(a), 0, -np.sin(a)]), np.array([0, 1., 0])
        d = unit(.62*o-u)
        c = .27*o+[0, spots-.02-.1*(j % 2), 0]
        M.tube([[0, spots-.1-.1*(j % 2), 0], .2*o+[0, spots-.02-.1*(j % 2), 0]], .018, ink, 5, caps=False)
        M.tube([c-d*.13, c-d*.1, c+d*.11], .06, rgb(ink, .85), 9, r2=.098)
        e = np.cross(d, u)
        e /= np.linalg.norm(e)
        f, t = np.cross(e, d), np.arange(9)*2*np.pi/9
        M.add(c+d*.112+.082*(np.cos(t)[:, None]*e+np.sin(t)[:, None]*f), d, LENS, np.c_[np.zeros(7, int), np.arange(1, 8), np.arange(2, 9)])
    # the domed head
    y = dome
    M.tube([[0, y-.62, 0], [.16, y-.2, 0], [.5, y+.08, 0], [reach-.32, y+.14, 0], [reach-.04, y+.1, 0], [reach, y+.02, 0]], .026, ink, 7, caps=False)
    M.tube([[0, y-.72, 0], [0, y-.52, 0]], .085, rgb(ink, .9), 10, caps=False)
    M.turned([(.25, y-.12), (.262, y-.1), (.235, y-.03), (.15, y+.035), (.05, y+.06)], ink, 14, (reach, 0.))
    M.turned([(.0, y-.105), (.225, y-.105), (.25, y-.12)], [LENS, rgb(ink, .8)], 14, (reach, 0.), cap=False)
    # rods and the cloth between them, plain bands of colour
    lo, hi = q.get('banner', (4.3, 5.4))
    s = q.get('side', -1)
    for h in (lo, hi):
        M.tube([[0, h, 0], [s*.62, h, 0]], .012, rgb(SILVER, .9), 5)
        M.tube([[0, h-.05, 0], [0, h+.05, 0]], .088, rgb(ink, .9), 10, caps=False)
    a, b = np.linspace(0, 1, 5), np.linspace(0, 1, 10)
    p = np.array([[[s*(.1+.48*i), hi-.02-(hi-lo-.04)*j, .02*np.sin(3*i+4*j)*i] for i in a] for j in b])
    band = lambda j: (43, 121, 138, 0) if .66 < j < .86 else NAVY
    c = np.array([[rgb(band(j), 1.05 if k % 2 else 1.) for k, i in enumerate(a)] for j in b])
    sheet(M, p if s > 0 else p[:, ::-1], c)
    return True, dict(lamps=[[0., round(spots-.13, 3), 0., .4, 2], [reach, round(y-.105, 3), 0., .242, 2]])


def disc_lamp(M, q, L, W, count, v, seed, posts, path, radius):
    """a post with a flat round head; foot: a yellow block on a car park, or a pale round one"""
    high, disc = q.get('high', 4.), q.get('disc', .7)
    ink = rgb(LAMPS_INK[q.get('tone', 'grey')], TONE[v]*.92)
    big = high > 6.5
    r, y = .062 if not big else .075, 0.
    if q.get('foot') == 'yellow':
        y = q.get('block', .7)
        M.prism(rounded(.78, .78, .06, 1), -.2, y, YELLOWISH, rgb(YELLOWISH, 1.06), .03, rgb(YELLOWISH, .7))
    elif q.get('foot') == 'round':
        M.turned([(.4, -.15), (.4, .035), (.37, .05)], [rgb(PALE, .85), rgb(PALE, 1.)], 16)
        y = .05
    M.turned([(r*2.1, y-.06), (r*2.1, y+.025), (r*1.35, y+.04), (r*1.3, y+(.7 if not big else .3)), (r, y+(.76 if not big else .34))], [rgb(ink, .85)]*2+[ink, rgb(ink, 1.05)], 10, cap=False)
    M.tube([[0, y+.3, 0], [0, high-.16, 0]], r, ink, 9, caps=False, r2=r*.78)
    a, k = disc/2, 1.6 if big else 1.
    M.turned([(r*.8, high-.3*k), (r*1.25, high-.27*k), (r*1.25, high-.13)], rgb(ink, .9), 10, cap=False)
    # the head from below: a dark rim, the glass, the collar; then the flat top
    M.turned([(r*1.25, high-.13), (a*.62, high-.125), (a*.94, high-.1), (a, high-.085), (a, high-.055), (a*.9, high-.025), (a*.3, high)],
             [LENS, rgb(ink, .72), rgb(ink, .8), rgb(ink, 1.05), rgb(ink, 1.02), rgb(ink, 1.08)], 18)
    if q.get('second'):                                         # a small second light just below, on a short arm
        h = high-.72
        M.tube([[0, h, 0], [.3, h+.02, 0]], .018, ink, 5, caps=False)
        M.box((.34, h, 0), (.26, .08, .2), rgb(ink, .85), skip='b')
        M.quad([.23, h-.041, -.08], [.45, h-.041, -.08], [.45, h-.041, .08], [.23, h-.041, .08], LENS)
    return True, dict(lamps=[[0, round(high-.128, 3), 0, .242 if a > .3 else .2, 1]], round=not q.get('second') and q.get('foot') != 'yellow')


def tall_mast(M, q, L, W, count, v, seed, posts, path, radius):
    """the high mast of a car park: flat heads in a cross"""
    high, reach = q.get('high', 14.5), q.get('reach', .9)
    ink = rgb(GALVANISED, TONE[v])
    M.prism(rounded(.8, .8, .06, 1), -.2, .55, rgb(CONCRETE, .95), CONCRETE, .03, rgb(CONCRETE, .7))
    B = Mesh()
    mast(B, high-.55, .125, .06, ink, .2)
    M.merge(B, (0, .55, 0))
    out = []
    M.turned([(.1, high-.22), (.1, high-.02), (.04, high+.03)], rgb(ink, .9), 10)
    for a in (0, 90, 180, 270):
        c, s = np.cos(np.radians(a)), -np.sin(np.radians(a))
        M.tube([[0, high-.1, 0], [.34*c, high-.08, .34*s]], .03, ink, 6, caps=False)
        out.append(head(M, reach, high-.02, rgb(ink, .95), .62, .36, a))
    return True, dict(lamps=[[round(float(e), 3) for e in l] for l in out])


def tall_phone(M, q, L, W, count, v, seed, posts, path, radius):
    """an emergency phone with a slim column and a small lamp on a straight thin rod"""
    column, high = q.get('column', 3.2), q.get('high', 4.1)
    m = lib('phone')
    p, w = m['p'], q.get('thick', .23)/.332
    f = p[m['i']][:, :, 1].max(1) < 2.56                        # the column without its crook
    p[:, 0] *= w
    p[:, 2] *= w
    y = p[:, 1]
    p[:, 1] = np.where(y > 1.6, y+(column-2.53)*np.clip((y-1.6)/.35, 0, 1), y)
    M.put(dict(m, i=m['i'][f], t=m['t'][f]))
    M.tube([[0, column-.05, 0], [0, high-.02, 0]], .017, BLUE, 6, caps=False)
    y = high-.06
    M.turned([(.02, y-.1), (.045, y-.09), (.05, y-.03), (.105, y-.02), (.11, y), (.07, y+.035), (.02, y+.06)], [rgb(STEEL, .9), LENS, rgb(STEEL, .85), STEEL, STEEL, rgb(STEEL, 1.06)], 12)
    return True, dict(lamps=[[0, round(y-.05, 3), 0, .1, 0]])


def pylon(M, q, L, W, count, v, seed, posts, path, radius):
    """an upright slab that tells the way, the top slanted; plain bars stand for the words"""
    w, d, h = L or .9, W or .2, q.get('high', 2.5)
    s, ink = q.get('slant', .12), NAVY
    if q.get('foot') == 'pale':
        M.prism(rounded(w+.4, d+.42, .02, 1), -.12, .03, rgb(PALE, .95), rgb(PALE, 1.05), .008)
    M.box((0, .06, 0), (w-.05, .32, d-.05), rgb(SILVER, .85), skip='bt')
    a, b = w/2, d/2
    P = np.array([[[-a, .2, z], [a, .2, z], [a, h-s-.05, z], [-a, h-.05, z]] for z in (-b, b)])
    faces(M, P, rgb(ink, TONE[v]))
    T = np.array([[[-a-.012, h-.05, z], [a+.012, h-s-.05, z], [a+.012, h-s, z], [-a-.012, h, z]] for z in (-b-.012, b+.012)])
    faces(M, T, rgb(SILVER, 1.08))
    r = np.random.default_rng(seed)
    for o in (-1, 1):
        B = Mesh()
        x0 = -a+.1*w+.02
        plate(B, (0, h-s-.36, b+.003), (w*.8, .2), rgb(BLUE, 1.))
        for j in range(5):
            y, l = h-s-.66-.19*j, w*r.uniform(.42, .66)
            plate(B, (x0+.05, y, b+.004), (.07, .07), WHITE)
            plate(B, (x0+.13+l/2, y, b+.004), (l, .045), WHITE)
        M.merge(B, (0, 0, 0), 0 if o > 0 else 180)
    return True, {}


def info_board(M, q, L, W, count, v, seed, posts, path, radius):
    """a board with a plan of the grounds below a flat glass roof, open to the front. The plan is a drawing of
    nothing in particular"""
    L, W, h = L or 4.2, W or 1.4, q.get('high', 2.9)
    long, y0, y1 = q.get('panel', (3.2, .7, 2.))
    metal, back = rgb(GALVANISED, .8), -W/2+.36
    for x in (-long/2-.1, long/2+.1):
        M.box((x, h/2-.06, back), (.09, h+.02, .09), metal, skip='bt')
        M.box((x, .01, back), (.24, .05, .24), rgb(metal, .85), skip='b')
        M.box((x, h-.13, 0), (.06, .09, W-.08), metal, skip='')
    for z in (-W/2+.05, W/2-.05):
        M.box((0, h-.1, z), (L-.06, .06, .05), metal, skip='')
    for x in np.linspace(-L/2+.04, L/2-.04, 6):
        M.box((x, h-.055, 0), (.045, .05, W-.04), rgb(metal, 1.08), skip='b')
    glass = (126, 146, 138, 129)
    M.quad([-L/2, h-.02, W/2], [L/2, h-.02, W/2], [L/2, h, -W/2], [-L/2, h, -W/2], glass)
    M.quad([-L/2, h, -W/2], [L/2, h, -W/2], [L/2, h-.02, W/2], [-L/2, h-.02, W/2], glass)
    M.box((0, (y0+y1)/2, back), (long, y1-y0, .1), (40, 44, 48, 0), skip='')
    z = back+.052
    plate(M, (0, y1-.09, z), (long-.08, .13), BLUE)
    plate(M, (0, (y0+y1)/2-.08, z), (long-.08, y1-y0-.24), (30, 34, 34, 0))
    # the plan: patches of green, pale lines and blocks on black, and lists beside them
    r, a, b, c, d = np.random.default_rng(5), -long/2+.12, long/2-1., y0+.1, y1-.24
    green = ((74, 108, 66, 0), (92, 126, 78, 0), (62, 92, 62, 0))
    for k in range(13):
        w, e = r.uniform(.18, .42), r.uniform(.12, .3)
        x, y = r.uniform(a+w/2, b-w/2), r.uniform(c+e/2, d-e/2)
        n = 6
        t = np.arange(n)*2*np.pi/n+r.uniform(0, 1)
        f = r.uniform(.75, 1., n)
        M.add(np.c_[x+w/2*f*np.cos(t), y+e/2*f*np.sin(t), np.full(n, z+.001+.0004*k)], [0, 0, 1], green[k % 3], np.c_[np.zeros(n-2, int), np.arange(1, n-1), np.arange(2, n)])
    for k in range(26):
        plate(M, (r.uniform(a+.1, b-.1), r.uniform(c+.06, d-.06), z+.008), (r.uniform(.03, .1), r.uniform(.025, .07)), rgb((172, 168, 152, 0), r.uniform(.85, 1.05)))
    for k in range(4):
        y = c+(k+.5)*(d-c)/4+r.normal(0, .03)
        plate(M, ((a+b)/2, y, z+.0065), (b-a, .013), (150, 150, 140, 0))
        x = a+(k+.5)*(b-a)/4+r.normal(0, .05)
        plate(M, (x, (c+d)/2, z+.0065), (.013, d-c), (150, 150, 140, 0))
    for j in range(2):
        for k in range(12):
            l = r.uniform(.2, .34)
            plate(M, (b+.1+.42*j+l/2, d-.05-.075*k, z+.002), (l, .022), rgb(WHITE, .9))
    return True, {}


def letter_box(M, q, L, W, count, v, seed, posts, path, radius):
    """a street letter box: square, the top flat and sloping to the front, red with a pattern of small letters,
    the lower third dark grey"""
    w, d, h, low = L or .55, W or .55, q.get('high', 1.25), .42
    red, grey_ = rgb((158, 34, 36, 0), TONE[v]), (62, 65, 68, 0)
    a, b, f = w/2, d/2, h-.13
    M.box((0, .02, 0), (w-.06, .12, d-.06), rgb(grey_, .7), skip='bt')
    M.box((0, (.06+low)/2, 0), (w, low-.06, d), grey_, skip='t')
    faces(M, [[[-a, low, b], [a, low, b], [a, f, b], [-a, f, b]], [[-a, low, -b], [a, low, -b], [a, h, -b], [-a, h, -b]]], red)
    s = np.array([0, h-f, -d])
    n = unit(np.array([0, d, h-f]))
    on = lambda x, t, o=.004: (np.array([x, f, b])+t*s+o*n)     # places on the sloping top
    M.add([on(-.2, .14), on(.2, .14), on(.2, .5), on(-.2, .5)], n, rgb(red, .82), [[0, 1, 2], [0, 2, 3]])
    M.add([on(-.17, .2, .008), on(.17, .2, .008), on(.17, .27, .008), on(-.17, .27, .008)], n, (24, 26, 28, 0), [[0, 1, 2], [0, 2, 3]])
    r, inks = np.random.default_rng(seed), ((196, 194, 188, 0), (40, 62, 118, 0), (108, 20, 24, 0), (196, 194, 188, 0))
    for o in range(4):                                          # rows of strokes, no word can be read
        B = Mesh()
        y, k = low+.05, 0
        while y < f-.05:
            x = -a+.035+r.uniform(0, .02)
            while x < a-.06:
                l = r.uniform(.018, .034)
                if r.random() < .82:
                    plate(B, (x+l/2, y, b+.0025), (l, .03), rgb(inks[int(r.integers(0, 4))], r.uniform(.85, 1.)))
                x += l+.014
            y, k = y+.05, k+1
        if o == 0:
            plate(B, (.0, f-.2, b+.005), (.24, .16), rgb((40, 62, 118, 0), 1.1))
            plate(B, (.0, f-.2, b+.007), (.18, .03), WHITE)
        M.merge(B, (0, 0, 0), 90*o)
    return True, {}


WALKS = ([(.05*np.cos(a), .85+.05*np.sin(a)) for a in np.arange(8)*np.pi/4], [(-.05, .78), (.05, .76), (.07, .44), (-.03, .44)], [(-.02, .46), (.06, .46), (.17, .06), (.1, .05)],
         [(-.04, .46), (.05, .46), (-.12, .04), (-.19, .07)], [(.04, .76), (.05, .67), (.2, .48), (.17, .45)], [(-.04, .76), (-.04, .66), (-.2, .5), (-.18, .46)])


def told_post(M, q, L, W, count, v, seed, posts, path, radius):
    """one post by its numbers: thick, high, square or round, tone, and what is on it"""
    r, h, k = q.get('thick', .16)/2, q.get('high', .9), TONE[v]
    c = rgb(dict(dark=BODY, brown=(52, 47, 43, 0), light=(92, 93, 91, 0), blue=(46, 54, 66, 2))[q.get('tone', 'dark')], k)
    P, rim = Mesh(), rgb(c, 1.22)
    if q.get('square'):
        s, t = np.sqrt(2), dict(sides=4, start=np.pi/4, flat=True)
        P.turned([(r*s*1.3, -.1), (r*s*1.3, .012), (r*s, .02)], rgb(c, .85), cap=False, **t)
        P.turned([(r*s, 0.), (r*s, .08), (r*s, h-.01), (r*s-.012, h)], [(rgb(c, .8), c), c, rim], **t)
        if q.get('strip'):                                      # a pale strip on the front and on the back
            for o in (1, -1):
                P.box((0, h*.66, o*(r+.002)), (r*.55, h*.34, .004), BAND, skip='kb' if o > 0 else 'fb')
        if q.get('lock'):                                       # a ring for the padlock
            a = np.arange(9)*2*np.pi/8
            P.tube(np.c_[np.full(9, r+.006), h-.17+.034*np.sin(a), .034*np.cos(a)], .007, STEEL, 5, caps=False)
            P.box((r+.004, h-.13, 0), (.016, .03, .03), rgb(STEEL, .85), skip='l')
    else:
        n = 14 if r > .07 else 11
        body = [(r+.015, -.1), (r+.015, .012), (r, .02)]
        ink = [rgb(c, .8), rgb(c, .85)]
        bands = sorted(q.get('bands', []))
        for y in bands:
            body += [(r, y-.028), (r+.002, y-.028), (r+.002, y+.028), (r, y+.028)]
            ink += [c, BAND, BAND, BAND]
        for y in sorted(q.get('rings', [])):                    # fine grooves
            body += [(r, y-.006), (r-.007, y-.004), (r-.007, y+.004), (r, y+.006)]
            ink += [c, rgb(c, .6), rgb(c, .5), rgb(c, .7)]
        body += [(r, h-.03), (r*.93, h-.008), (r*.72, h)]
        ink += [c, rim, rim]
        P.turned(body, ink, n, cap=not q.get('pale'))
        if q.get('pale'):                                       # the top lighter than the post
            P.turned([(0., h+.002), (r*.72, h)], rgb(PALE, 1.18, 0), n, cap=False)
        if q.get('sleeve'):                                     # white, with somebody walking on two sides
            y0, y1, R = h-.03-q['sleeve'], h-.03, r+.004
            P.turned([(R-.004, y0), (R, y0), (R, y1), (R-.004, y1)], (214, 214, 208, 0), n)
            for o in (0, np.pi):
                for w in WALKS:
                    w = np.array(w)*q['sleeve']*.94
                    a = o+w[:, 0]/R
                    p = np.c_[(R+.0025)*np.sin(a), y0+.006+w[:, 1], (R+.0025)*np.cos(a)]
                    P.add(p, np.c_[np.sin(a), np.zeros(len(a)), np.cos(a)], (24, 25, 27, 0), np.c_[np.zeros(len(w)-2, int), np.arange(1, len(w)-1), np.arange(2, len(w))])
    M.merge(P, (0, 0, 0), 0, LEAN[v] if not q.get('chain') else (0., 0.))
    if q.get('chain') and posts:                                # hangs to the next post (posts[0]), each end on its own ground
        d = np.array(posts[0][:2], 'f8')
        l = np.hypot(*d)
        o, y = d/l, h-.16
        t = np.linspace(0, 1, 10)
        x = np.interp(t, [0, 1], [r+.004, l-r-.034])
        p = np.c_[x*o[0], y-.25*(1-(2*t-1)**2), x*o[1]]
        B = Mesh()
        B.tube(p, .011, (34, 35, 37, 2), 5, caps=False)
        m = B.joined()
        near = np.repeat(t < .5, 5)
        M.add(m['p'], m['n'], m['c'], m['i'], np.ones(len(m['i']), 'u1'), np.where(near[:, None], [0., 0.], d))     # it stops who walks
        for s in (0, 1):
            M.add(*_ring(d*s+o*(r+.004)*(1-2*s) if s == 0 else o*(l-r-.03), y), line=d*s)
    return True, dict(round=not (q.get('square') or q.get('chain') or q.get('sleeve')))


def _ring(at, y):
    """an eye for the chain"""
    B = Mesh()
    B.box((at[0], y, at[1]), (.03, .045, .03), (52, 54, 56, 2), skip='')
    m = B.joined()
    return m['p'], m['n'], m['c'], m['i'], m['t']


def slats(M, x0, x1, y, wide, ink, v, n=6, thick=.05, seed=0, under=True):
    """narrow boards along the seat with gaps between them, on battens"""
    r = np.random.default_rng(17+v+seed)
    w = wide/n
    if under:
        for x in np.linspace(x0+.12, x1-.12, max(int(round((x1-x0)/.8)), 1)+1):
            M.box((x, y+.012, 0), (.05, .03, wide-.05), rgb(SHADE, .8), skip='bt')
    for j in range(n):
        c = rgb(ink, TONE[v]*r.normal(1., .06))
        M.box(((x0+x1)/2, y+.022+thick/2, (j-(n-1)/2)*w), (x1-x0, thick, w-.014), rgb(c, .86), skip='b', top=c, front=rgb(c, 1.1) if j == n-1 else None)


def padded_wall(M, q, L, W, count, v, seed, posts, path, radius):
    """a low seat wall of concrete with loose pads of dark slats on it; pads: from, to along the wall"""
    w, h = W or .5, q.get('high', .45)
    wall(M, [(-L/2, 0.), (L/2, 0.)], w, h, CONCRETE if not q.get('light') else PALE, v, every=max(L, 2.2))
    M.at.append((0., 0.))
    M.piece += 1
    for k, (a, b) in enumerate(q.get('pads', [(-L/2+.1, L/2-.1)])):
        M.at[M.piece] = ((a+b)/2, 0.)
        slats(M, a, b, h, w-.03, rgb(WOOD, .72), v, max(int(round(w/.085)), 4), .045, k)
        if k+1 < len(q.get('pads', [0])):
            M.piece += 1
            M.at.append((0., 0.))
    return True, {}


def slatted_wall(M, q, L, W, count, v, seed, posts, path, radius):
    """a concrete seat wall whose top is covered with narrow slats in sections, thin strips of steel between them,
    a plain block at both ends"""
    w, h, end = W or .7, q.get('high', .45), q.get('end', .55)
    n = max(int(round((L-2*end)/q.get('every', 1.55))), 1)
    cut = np.r_[-L/2, np.linspace(-L/2+end, L/2-end, n+1), L/2]
    for j, (a, b) in enumerate(zip(cut[:-1], cut[1:])):
        M.next((a+b)/2, 0.)
        last = j in (0, n+1)
        block(M, b-a-(.006 if last else 0.), w, h if last else h-.062, CONCRETE, (v+j) % 4 if last else v, .012 if last else .004, ((a+b)/2, 0.), .2)
        if not last:
            slats(M, a+.012, b-.012, h-.074, w-.02, WARM[:3]+(5,), (v+j) % 4, 9, .05, j, False)
            if j > 1:
                M.box((a, h-.028, 0), (.016, .062, w), rgb(STEEL, .95), skip='b')
    return True, {}


def loop_bench(M, q, L, W, count, v, seed, posts, path, radius):
    """a slab of pale concrete on a darker base that stands back, bent loops of steel on its front edge"""
    w, h = W or .5, q.get('high', .46)
    block(M, L-.16, w-.14, h-.13, rgb(CONCRETE, .8), v, 0.)
    M.prism(rounded(L, w, .015, 1), h-.13, h, rgb(PALE, TONE[v]*.94), rgb(PALE, TONE[v]), .012)
    M.quad([-L/2, h-.13, -w/2], [L/2, h-.13, -w/2], [L/2, h-.13, w/2], [-L/2, h-.13, w/2], rgb(PALE, .55))
    for x in np.linspace(-L/2+.35, L/2-.35, 3):
        for s in (-1, 1):
            z = s*(w/2-.02)
            M.tube([[x, h-.05, z+s*.018], [x, h+.02, z+s*.02], [x, h+.028, z-s*.02], [x, h-.004, z-s*.06]], .009, STEEL, 5, caps=False)
    return True, {}


def plank_bench(M, q, L, W, count, v, seed, posts, path, radius):
    w, h = W or .4, q.get('high', .4)
    ink = rgb(WOOD, TONE[v]*.8)
    for x in (-1, 1):
        M.box((x*(L/2-.42), (h-.08)/2-.05, 0), (.14, h+.02, w-.08), rgb(ink, .8), skip='bt')
    M.prism(rounded(L, w, .012, 1), h-.085, h, rgb(ink, .92), ink, .01)
    M.quad([-L/2, h-.085, -w/2], [L/2, h-.085, -w/2], [L/2, h-.085, w/2], [-L/2, h-.085, w/2], rgb(ink, .5))
    return True, {}


def grey_double(M, q, L, W, count, v, seed, posts, path, radius):
    return double(M, line(L, path, radius), v, rgb(WOOD, TONE[v]*1.28), rgb(SILVER, .92))


def step_wall(M, q, L, W, count, v, seed, posts, path, radius):
    """curved seat steps in a slope: low towards the hill, the top even along the line"""
    for p in line(L, path, radius):
        wall(M, p, W or .7, q.get('high', .27), PALE, v)
    return True, dict(even=4.5)


def kerb_ring(M, q, L, W, count, v, seed, posts, path, radius):
    """a line of low rough blocks along the edge of a lawn"""
    r, w, h = np.random.default_rng(seed), W or .2, q.get('high', .13)
    for p in line(L, path, radius):
        p, s = along(p, .3)
        n = max(int(round(s[-1]/q.get('every', .6))), 1)
        cut = np.linspace(0, s[-1], n+1)
        for a, b in zip(cut[:-1], cut[1:]):
            t = np.array([a+.012, (a+b)/2, b-.012])
            g, m, k = h*r.choice((.9, 1., 1.1)), w*r.choice((.92, 1., 1.06))/2, r.choice((.92, 1., 1.07))
            c = np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]
            M.next(*c[1])
            i = rgb(GRANITE, k*1.12)
            M.sweep(c[[0, 2]], [(-m, -.15), (-m, g-.025), (-m+.025, g), (m-.025, g), (m, g-.025), (m, -.15)],
                    [(rgb(i, .75), rgb(i, .95)), (i, rgb(i, 1.1)), (rgb(i, 1.08),)*2, (rgb(i, 1.1), i), (rgb(i, .95), rgb(i, .75))])
    return True, {}


def barred_hoops(M, q, L, W, count, v, seed, posts, path, radius):
    """a row of hoops square to the row, each with one level bar"""
    n, w, h = int(count or 1), q.get('wide', .5), q.get('high', .86)
    for j, x in enumerate(np.linspace(-L/2, L/2, n) if n > 1 else [0.]):
        M.next(x, 0.)
        hoop(M, x, 0., 90, 3 if j == int(seed) % (n+3) else v % 3, False, w, h, bar=q.get('bar', .57))
    return True, {}


def metal_cafe(M, q, L, W, count, v, seed, posts, path, radius):
    """a small round table of light metal with chairs of the same"""
    r = np.random.default_rng(v)
    table(M, .38, .74, rgb(SILVER, 1.04), rgb(SILVER, .8))
    n = q.get('chairs', 4)
    for j in range(n):
        a, d = 360*j/n+r.normal(0, 9)+45*(v % 2), r.uniform(.6, .78)
        chair(M, d*np.cos(np.radians(a)), -d*np.sin(np.radians(a)), a+180+r.normal(0, 7), rgb(SILVER, r.normal(1, .03)), rgb(SILVER, .86), v)
    return True, {}


def station(M, q, L, W, count, v, seed, posts, path, radius):
    """a long grey box for sorted waste, upright slots as a pattern, green labels"""
    L, w, h = L or 2., W or .7, q.get('high', 1.15)
    ink = rgb((92, 98, 104, 2), TONE[v])
    M.box((0, .02, 0), (L-.1, .16, w-.1), rgb(ink, .6), skip='bt')
    M.box((0, (.08+h-.1)/2, 0), (L, h-.18, w), ink, skip='t')
    a, z = np.linspace(-1, 1, 7), w/2+.02
    P = np.array([[[x, h-.1+.1*(1-t*t), z*t] for t in a] for x in (-L/2-.015, L/2+.015)])
    sheet(M, P[::-1], rgb(ink, 1.12))
    for x, s in ((-L/2-.012, -1), (L/2+.012, 1)):
        M.add([[x, p[1], p[2]] for p in P[0]], [s, 0, 0], rgb(ink, .95), np.c_[np.zeros(5, int), np.arange(1, 6), np.arange(2, 7)])
    n = max(int(round(L/.62)), 2)
    for o in (0, 180):
        B = Mesh()
        for j in range(n):
            x, e = (j-(n-1)/2)*L/n, L/n
            B.box((x+e/2, h/2, w/2+.001), (.012, h-.24, .006), rgb(ink, .6), skip='b') if j < n-1 else None
            plate(B, (x, h-.24, w/2+.003), (e-.12, .13), (58, 118, 62, 0))
            plate(B, (x, h-.24, w/2+.005), (e*.5, .035), WHITE)
            plate(B, (x, h-.4, w/2+.003), (e*.52, .11), (20, 22, 24, 0))
            for u in range(3):
                for t in np.linspace(-.38, .38, 6):
                    plate(B, (x+t*(e-.08), .2+.15*u, w/2+.003), (.022, .1), (34, 37, 40, 0))
        M.merge(B, (0, 0, 0), o)
    for s in (90, 270):
        B = Mesh()
        plate(B, (0, h-.3, L/2+.003), (w*.62, .3), (58, 118, 62, 0))
        plate(B, (0, h-.27, L/2+.005), (w*.44, .06), WHITE)
        for u in range(3):
            for t in np.linspace(-.38, .38, 5):
                plate(B, (t*(w-.1), .2+.15*u, L/2+.003), (.022, .1), (34, 37, 40, 0))
        M.merge(B, (0, 0, 0), s)
    return True, {}


SHAPES = {
    'road lamp': road_lamp, 'square lamp': square_lamp, 'disc lamp': disc_lamp, 'mast': tall_mast, 'phone': tall_phone, 'pylon': pylon, 'info board': info_board,
    'letter box': letter_box, 'post': told_post, 'padded wall': padded_wall, 'slatted wall': slatted_wall, 'loop bench': loop_bench, 'plank bench': plank_bench, 'grey double bench': grey_double,
    'seat step': step_wall, 'kerb ring': kerb_ring, 'barred hoops': barred_hoops, 'metal cafe': metal_cafe, 'station': station,
}


CLASSES = {
    'bench': bench, 'seat wall': seatwall, 'bike rack': rack, 'bollards': bollards, 'picnic table': picnic, 'seating group': seating,
    'planter': planter, 'big stones': stones, 'hydrant': hydrant, 'post box': postbox, 'flagpole': flagpole, 'guide post or board': guide,
    'street lamp': lamp, 'emergency phone': phone, 'bus stop': busstop, 'bus shelter': shelter, 'bin': bin_, 'fountain or drinking water': water,
}


def why(cls, kind):
    """reason why nothing is made, or None"""
    kind = (kind or '').lower()
    if cls == 'work of art':
        return 'work of art: its shape is not known from above'
    if cls not in CLASSES:
        return 'no mesh for this class'
    if 'long glass roof' in kind:
        return 'a building, not furniture'
    if cls == 'fountain or drinking water' and re.search('splash|pond', kind):
        return 'water in the ground, not a thing that is put down'


def make(cls, kind, length, width, count, seed, posts=None, path=None, radius=None, look=None):
    """posts: [[x, z] ..] of posts, stones, hoops or boxes, path: [[x, z] ..] (or several such lines) along a
    wall, both in the frame of the thing; radius: of a curved wall, its centre in front (negative: behind);
    look: dict with the name of a shape (SHAPES) and its numbers, in place of what the words say"""
    text = (kind or '').lower()
    if why(cls, text):
        return None
    M = Mesh()
    v = int(np.random.default_rng(int(seed)).choice(4, p=(.35, .27, .25, .13)))
    if cls == 'bench' and not length:
        length = .6 if 'stool' in text else 1.85
    if cls in ('seat wall', 'bike rack') and not length:
        length = 2.
    r = (SHAPES[look['shape']](M, look, length, width, count, v, int(seed), posts, path, radius) if look else
         CLASSES[cls](M, text, length, width, count, v, int(seed), posts, path, radius))
    if r is None:
        return None
    m = M.joined()
    p, n = np.rint(m['p']*8192)/8192, np.rint(np.clip(m['n'], -1, 1)*127).astype('i1')
    c = np.rint(m['c']).astype('u1')
    # equal corners once, in the order in which they come
    key = np.c_[np.rint(p*8192).astype('i8'), n.astype('i8')+127, c.astype('i8'), m['k'].astype('i8'), np.rint(m['line']*1000).astype('i8')]
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty(len(order), int)
    rank[order] = np.arange(len(order))
    keep, i = first[order], rank[back.ravel()][m['i']]
    good = (i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2])
    i, t = i[good], m['t'][good]
    p, n, c, k, ln = p[keep], n[keep], c[keep], m['k'][keep], m['line'][keep]
    feet = [sh.multipoints(p[(k == j) & (p[:, 1] < 2.)][:, [0, 2]]).convex_hull for j in range(k.max()+1)]
    ring = lambda g: np.round(sh.get_coordinates(g.exterior if g.geom_type == 'Polygon' else g.buffer(.02).exterior)[:-1], 3).tolist()
    solid, extra = r
    return dict(vertices=p, normals=n, colours=c, indices=i, levels=t, footprint=ring(sh.union_all(feet).convex_hull), footprints=[ring(g) for g in feet],
                solid=bool(solid), height=round(float(p[:, 1].max()), 3), piece=k, at=np.array(M.at), line=ln, plants=extra.get('plants', []), lamps=extra.get('lamps', []), variant=v, round=bool(extra.get('round')), even=extra.get('even'))


def place(t, x, z, ground, angle=0.):
    """The thing at x, z, turned by `angle` (degrees counter-clockwise from east, north up), every piece on
    its own ground: ground(x, z) gives levels for arrays of places. Returns vertices, normals, colours,
    indices, levels, plants and lamps in web metres. Equal pieces come out with equal steps between
    their corners on the 1/8192 m grid of the files, so copies need few bytes; what is round (a post, a
    globe lamp) is not turned for the same reason."""
    a = 0. if t['round'] else np.radians(angle or 0.)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    flat = lambda q: np.c_[q[:, 0]*R[0, 0]+q[:, 1]*R[0, 2]+x, q[:, 0]*R[2, 0]+q[:, 1]*R[2, 2]+z]
    snap = lambda q: np.rint(np.asarray(q)*8192)/8192
    at = t['at'][t['piece']]
    base = snap(flat(t['at']))[t['piece']]
    own = snap((t['vertices']-np.c_[at[:, 0], np.zeros(len(at)), at[:, 1]])@R.T)
    line, back = np.unique(t['line'], axis=0, return_inverse=True)
    w = flat(line)
    y = snap(ground(w[:, 0], w[:, 1]))[back.ravel()]
    out = dict(vertices=own+np.c_[base[:, 0], y, base[:, 1]], normals=np.rint(t['normals']@R.T).astype('i1'), colours=t['colours'], indices=t['indices'], levels=t['levels'])
    g = float(np.atleast_1d(ground(np.array([x]), np.array([z])))[0])
    far = lambda q: flat(np.array([[q[0], q[1]]]))[0]
    out['plants'] = [dict(model=m, x=float(far((u, w2))[0]), y=float(ground(*[np.array([e]) for e in far((u, w2))])[0]+h), z=float(far((u, w2))[1]), turn=(s+(angle or 0)/360) % 1, size=list(f)) for m, u, h, w2, s, f in t['plants']]
    out['lamps'] = [[*np.round([far((u, w2))[0], g+h, far((u, w2))[1]], 3).tolist(), q, k] for u, h, w2, q, k in t['lamps']]
    return out
