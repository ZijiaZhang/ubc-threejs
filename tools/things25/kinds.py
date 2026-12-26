"""A mesh for every small thing of the list, from the words that describe it.

    import kinds
    t = kinds.make(cls, kind, length, width, count, seed, posts=None, path=None, radius=None)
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


def told(kind, count, x, z, angle):
    """posts for make() where the words give the place of every single one, else None"""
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


def hoop(M, x, z, turned, v, square=False, wide=.62, high=.86, r=.024, corner=None, plates=True):
    """one steel hoop; turned: degrees from the row, 90 stands square to it"""
    H = Mesh()
    c = corner or (.13 if square else wide/2)
    a = np.radians(np.linspace(180, 90, 4 if square else 5))
    left = np.c_[-wide/2+c+c*np.cos(a), high-c+c*np.sin(a)]
    top = np.r_[[[-wide/2, -.12]], left, (left[::-1] if wide-2*c > 1e-3 else left[:-1][::-1])*[-1, 1], [[wide/2, -.12]]]
    H.tube(np.c_[top[:, 0], top[:, 1], np.zeros(len(top))], r, rgb(STEEL, TONE[v]), 6, caps=False)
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


def double(M, lines, v):
    """a long bench with a back in the middle and seats on both sides, a frame with arms every 1.9 m"""
    r = np.random.default_rng(v)
    ink = rgb(CEDAR if v % 2 else WOOD, TONE[v])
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
            put = lambda u, y, w, size: M.box((x-d[1]*w+d[0]*u, y, z+d[0]*w+d[1]*u), size, FRAME, T, skip='')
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


def make(cls, kind, length, width, count, seed, posts=None, path=None, radius=None):
    """posts: [[x, z] ..] of posts, stones, hoops or boxes, path: [[x, z] ..] (or several such lines) along a
    wall, both in the frame of the thing; radius: of a curved wall, its centre in front (negative: behind)"""
    text = (kind or '').lower()
    if why(cls, text):
        return None
    M = Mesh()
    v = int(np.random.default_rng(int(seed)).choice(4, p=(.35, .27, .25, .13)))
    if cls == 'bench' and not length:
        length = .6 if 'stool' in text else 1.85
    if cls in ('seat wall', 'bike rack') and not length:
        length = 2.
    r = CLASSES[cls](M, text, length, width, count, v, int(seed), posts, path, radius)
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
                solid=bool(solid), height=round(float(p[:, 1].max()), 3), piece=k, at=np.array(M.at), line=ln, plants=extra.get('plants', []), lamps=extra.get('lamps', []), variant=v, round=bool(extra.get('round')))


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
