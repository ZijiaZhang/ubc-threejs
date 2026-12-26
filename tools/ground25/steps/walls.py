"""Retaining walls, light wells, garage mouths, garden and seat walls, rows of stones and planted
banks from the measured lines.

    python walls.py <A..H> <work> <public> <overlay public> [--ids a,b] [--prep]
    python walls.py ground <out.json>       levels the ground needs beside every wall, for ground.py

The first form is called by area.sh after flights.py and writes what build.py writes: y.f32, ns.i8,
flat.u8, new.json, walk.json, log.json into <work>, changed old object files into the overlay. <work>
has the ground corners of world.mjs out. --prep lays the ground of a full run without the levels of
ground.py roughly by itself, for trials.

Sizes and lines: result.json of the air photo (local.json: "measure"). What a wall is made of, how
far it stands up, its railing and planting: walls.json beside this file, by the description of the
real place. Heights come from the ground as it is in <work> and, for the top, from the 2025 survey.
The triangles of the ground are 2 to 6 m long and cannot be cut: where one crosses a wall, its corners
behind the wall go down to the lower level, and the wall brings its own earth, lawn or paving that lies
where the ground lay (Fill).

walls.json: m material, th thickness, up top above the ground behind, h height above the lower
ground (the rest of the drop is a bank), kind (free, seat, low, tiers, mouth, stones, bed), r railing
(0 none), p plants behind the top, q plants at the foot, line, more (further pieces with their own
keys), x the measured extra_lines too, l2 also line2, of: part of another wall, lawn: so many metres behind a free or
seat wall the lawn rises to the level the survey has there, up to the wall. tops: the top itself, [length along the
line, height] of every corner of it. "estimated by eye" names what was only
seen in a street picture; no program reads it."""
import argparse
import shapely as sh
import shapely.ops
from scipy import ndimage as nd
from lib import *
from solid import Solid, offset
from old import Old, codec
import rails
import stones

SPEC = HERE/'walls.json'
FLAT = {'free', 'seat', 'low'}                             # no difference of the ground to hold
LAID = []                                                  # for paving.py: every triangle of ground that earth() laid


def clean(line):
    p = np.asarray(line, 'f8')
    return p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > .02]]


def stations(line, step=.5):
    """length, place, direction, side (+: to the left, as in solid.offset) along a line"""
    g = sh.LineString(line)
    s = np.linspace(0, g.length, max(int(np.ceil(g.length/step)), 1)+1)
    p = sh.get_coordinates(sh.line_interpolate_point(g, s))
    v = np.linalg.norm(np.diff(line, axis=0), axis=1)
    k = np.clip(np.searchsorted(np.cumsum(v), s, 'left'), 0, len(v)-1)
    d = np.diff(line, axis=0)[k]/v[k, None]
    return s, p, d, np.c_[d[:, 1], -d[:, 0]]


def spread(p, n, side, off, name='ground25'):
    """survey heights beside the line, at the level of the model"""
    q = p[:, None]+n[:, None]*side*np.asarray(off)[None, :, None]
    return survey(q[..., 0], q[..., 1], name)+level(q[..., 0], q[..., 1])


def compass(text, line):
    """+1: that side lies left of the line, -1 right, 0 cannot be said"""
    v = np.array([('east' in text)*1.-('west' in text), ('south' in text)*1.-('north' in text)])
    n = stations(line)[3].mean(0)
    k = float(n@v)
    return 0 if abs(k) < .15 else int(np.sign(k))


def pieces(select=None):
    """every wall as single lines with their settings"""
    spec, out = json.loads(SPEC.read_text(encoding='utf8')), []
    for r in measured():
        if r['kind'] != 'wall' or not r['use'].startswith('build') or select and not select(r):
            continue
        c = spec.get(r['id'], {})
        if c.get('of'):
            continue
        base = {k: v for k, v in c.items() if k not in ('more', 'line', 'x', 'l2', 'all', 'recess', 'xr')}
        base.setdefault('th', float(np.clip(r.get('thick') or .25, .15, 1.)))
        rows_ = [dict(line=c.get('line') or r.get('line'), main=True)]
        if c.get('l2') and r.get('line2'):
            rows_.append(dict(line=r['line2']))
        if c.get('all'):
            rows_ = [dict(line=q, main=k == 0) for k, q in enumerate(r['lines'])]
        if c.get('x'):
            rows_ += [dict(line=q, **({'r': c['xr']} if 'xr' in c else {})) for q in r['extra_lines']]
        rows_ += c.get('more', [])
        if c.get('kind') == 'tiers':
            rows_ = [dict(line=q, main=k == 0, tier=k) for k, q in enumerate([r['line'], *r['extra_lines']])]
        for k, q in enumerate(rows_):
            w = {**base, **({'th': base['th']} if 'th' not in q else {}), **q}
            w.update(id=r['id'], part=k, area=r['area'], place=r['place'], low=r.get('low_y', np.nan), high=r.get('high_y', np.nan), size=r['size'], line=clean(q['line']))
            if q.get('kind') is None and k and base.get('kind') == 'mouth':
                w['kind'] = None                           # the side walls beside a mouth
            if 'up' not in q and k and base.get('kind') == 'mouth':
                w['up'] = .06
            if w.get('kind') == 'mouth':
                w['th'] = max(w.get('thk', 0), w['th'], .68)  # as deep as the door lies back
            w['side'] = side_of(w, r)
            if w.get('edge') == 'high':                    # the line is the back of the wall
                w['line'] = offset(w['line'], -w['side']*w['th'])
            w['recess'] = [clean(x) for x in r['extra_lines']] if c.get('recess') and k == 0 else []
            out.append(w)
    joints(out)
    return out


def side_of(w, r):
    s, p, d, n = stations(w['line'])
    a, b = (np.nanmedian(np.nanpercentile(spread(p, n, k, (.8, 1.2, 1.6, 2., 2.5)), 50, 1)) for k in (1, -1))
    say = compass(r.get('high_side', ''), w['line'])
    if r.get('circle') or not w.get('main') or say == 0:
        return 1 if a >= b else -1
    if (a-b)*say < -.3 and not w.get('tops'):
        w.setdefault('notes', []).append(f'survey rises to the other side than the list says ({a:.2f} left, {b:.2f} right)')
        return 1 if a >= b else -1
    return say


def joints(P):
    """ends that nearly meet another wall are brought onto it"""
    for w in P:
        for e in (0, -1):
            q = sh.Point(w['line'][e])
            for o in P:
                if o is w or o['id'] == w['id'] and o['part'] == w['part']:
                    continue
                g = sh.LineString(o['line'])
                if g.distance(q) < .75:
                    v = sh.get_coordinates(g.interpolate(g.project(q)))[0]
                    if np.linalg.norm(v-w['line'][1 if e == 0 else -2]) > .4:
                        w['line'][e] = v
                    w.setdefault('meets', {})[e] = (o['id'], o['part'])
                    break


def levels(w):
    """wanted ground right below and right behind the wall, by length"""
    s, p, d, n = stations(w['line'])
    lo = np.nanpercentile(spread(p, n, -w['side'], (.7, 1., 1.4, 1.8, 2.3)), 30, 1)
    hi = np.nanpercentile(spread(p, n, w['side'], (w['th']+.6, w['th']+1., w['th']+1.5, w['th']+2., w['th']+2.6)), 65, 1)
    k = max(int(3/max(s[1]-s[0], .1)) | 1, 3)
    lo, hi = (nd.gaussian_filter1d(nd.median_filter(v, k, mode='nearest'), 2, mode='nearest') for v in (lo, hi))
    if w.get('main') and w.get('kind') not in FLAT:
        for v, name in ((lo, 'low'), (hi, 'high')):
            m = float(np.nanmedian(v))
            if w.get('kind') == 'mouth' and name == 'high' and m > w[name]+.11 and w['high']-w['low'] < w.get('open', (0, 0, 2.3))[2]+.32:
                w.setdefault('notes', []).append(f'list gives {w["high"]-w["low"]:.1f} m height for the mouth, survey beside the line {m-w["low"]-.11:.1f} m taken')
                w['high'] = m-.11
            elif abs(w[name]+.11-m) > .5:                 # the list was read at the wall itself
                note = f'{name} side: list {w[name]+.11:.2f}, survey beside the line {m:.2f}, list taken'
                if note not in w.setdefault('notes', []):
                    w['notes'].append(note)
                v += w[name]+.11-m
    return s, lo, np.maximum(hi, lo)


# ---- what the ground has to do

def strips(P, wide=2.):
    out = []
    houses = footprints()[0]
    tree = sh.STRtree(houses)
    lines_ = [sh.LineString(w['line']) for w in P]
    near_ = sh.STRtree(lines_)
    for i, w in enumerate(P):
        g, kind, name = lines_[i], w.get('kind'), f"{w['id']}{'' if not w['part'] else '.'+str(w['part'])}"
        s, lo, hi = levels(w)
        own = dict(area=w['area'], place=w['place'], line=np.round(w['line'], 2).tolist())
        far = [lines_[j] for j in near_.query(g, 'dwithin', 2*wide) if j != i]
        built = sh.union_all(houses[tree.query(g, 'dwithin', wide+1)]).buffer(-.2)

        def add(what, a, b, side, width, y, ease, why, begin=0.):
            part = substring(g, a, b)
            q = band(sh.get_coordinates(part), side*begin, side*width)
            q = q.difference(built)
            for t in sh.get_parts(q):
                if t.geom_type == 'Polygon' and t.area > .15:
                    out.append(dict(id=f'{name} {what} {a:.0f}', polygon=np.round(sh.get_coordinates(t.exterior)[:-1], 2).tolist(), level=None if y is None else round(float(y), 2), ease=ease, side=what, why=why, **own))
        if kind in FLAT or kind in ('stones', 'bed'):
            add('both', 0, g.length, 1, 1.5, None, 1., 'free-standing: the ground follows the survey on both sides')
            add('both', 0, g.length, -1, 1.5, None, 1., 'free-standing: the ground follows the survey on both sides')
            continue
        # half way to the next wall at most
        room = {}
        for side in (1, -1):
            u = [1e9]
            for f in far:
                if f.distance(g) > .3:
                    q = np.array([sh.Point(v) for v in stations(w['line'])[1]+side*stations(w['line'])[3]*.3])
                    e = sh.distance(q, f)
                    if e.min() < sh.distance(g, f)+.1:
                        u.append(e.min()+.3)
            room[side] = min(wide, max(min(u)/2, .5))
        for what, side, y in (('low', -w['side'], lo), ('high', w['side'], hi if w.get('h') is None else np.minimum(lo+w['h']-.04, hi))):
            a = 0
            if kind == 'tiers':
                y = lo if what == 'high' and w['tier'] < 1 else y
            while a < len(s)-1:
                b = a+1
                while b < len(s)-1 and np.ptp(y[a:b+2]) < .14:
                    b += 1
                add(what, s[a], s[b], side, (room[side] if w.get('h') is None or what == 'low' else .9), np.nanmedian(y[a:b+1]), 1.5 if w.get('h') is None else 2.5,
                    'foot of the wall' if what == 'low' else 'earth, lawn or paving up to the top of the wall' if w.get('h') is None else 'the wall is lower than the drop: a bank runs from its top to the higher ground')
                a = b
    return out


def substring(g, a, b):
    return shapely.ops.substring(g, a, b)


def band(line, a, b):
    """polygon between two offsets of a line (+ to the left)"""
    r = [offset(line, v) for v in (a, b)]
    q = sh.make_valid(sh.Polygon(np.r_[r[0], r[1][::-1]]))
    return sh.union_all([v for v in sh.get_parts(q) if v.geom_type in ('Polygon', 'MultiPolygon')])


# ---- faces with a colour of its own at every corner

UP = np.array([0., 1, 0])
INK = dict(concrete=(0x87, 0x85, 0x7f), white=(0xb4, 0xb2, 0xaa), old=(0x6f, 0x6d, 0x65), dark=(0x4f, 0x4f, 0x4d), board=(0x80, 0x7d, 0x76), ribbed=(0x82, 0x80, 0x7a),
           brick=(0x6e, 0x4a, 0x3d), stone=(0x6f, 0x6e, 0x6a), pale=(0xa3, 0x9f, 0x94), blocks=(0x86, 0x82, 0x78), buff=(0x8a, 0x7a, 0x62))
BRICK = ('brick', 'buff')
# unit length and height, joint, how far it stands out, colours: courses laid over the face
COURSES = dict(brick=(.2, .066, .011, .004, ((0x86, 0x4e, 0x3c), (0x79, 0x43, 0x34), (0x90, 0x5a, 0x45), (0x6b, 0x3c, 0x31), (0x82, 0x55, 0x47))),
               buff=(.2, .066, .011, .004, ((0xa8, 0x95, 0x78), (0x9b, 0x88, 0x6c), (0xb3, 0xa1, 0x84), (0x8f, 0x7d, 0x63), (0xa1, 0x8d, 0x72))),   # light buff, tones estimated by eye
               stone=(.42, .19, .014, .02, ((0x80, 0x80, 0x7c), (0x74, 0x74, 0x72), (0x8b, 0x89, 0x83), (0x69, 0x6a, 0x69))),
               pale=(.4, .19, .012, .02, ((0xb4, 0xae, 0xa0), (0xa9, 0xa3, 0x96), (0xbd, 0xb8, 0xab), (0xa0, 0x99, 0x8b))),
               board=(2.4, .14, .005, .003, ((0x82, 0x7f, 0x78), (0x7a, 0x77, 0x70), (0x88, 0x85, 0x7d), (0x7e, 0x7b, 0x73))))
COPING, SOIL, PAVING, LAWN = (0x9b, 0x98, 0x90), (0x43, 0x35, 0x29), (0x82, 0x7e, 0x76), (0x44, 0x50, 0x25)
GRAVEL = (0x86, 0x7e, 0x70)
HARD = (10, 12, 13, 14, 15, 16, 17)
GAP = 1e-4


class Faces(Solid):
    def face(self, q, n, col):
        """four corners round the face, seen from n; col: one colour a corner"""
        q = np.asarray(q, 'f8')
        g = np.cross(q[2]-q[0], q[3]-q[1])
        if np.linalg.norm(g) < 1e-7:
            return
        k = self.m
        n = np.asarray(n, 'f8')
        self.p.append(q)
        self.n.append(np.repeat([n/np.linalg.norm(n)], 4, 0))
        self.c.append(np.clip(col, 0, 255))
        self.i.append(np.array([(0, 1, 2), (0, 2, 3)] if g@n > 0 else [(0, 2, 1), (0, 3, 2)])+k)
        self.m += 4

    def fan3(self, a, b, c, n, col):
        self.face([a, b, c, (a+c)/2], n, np.repeat([col], 4, 0))

    def mesh(self, p, n, c, f):
        self.p.append(p), self.n.append(n), self.c.append(np.clip(c, 0, 255)), self.i.append(f+self.m)
        self.m += len(p)

    def post(self, a, b, w, u, col):
        """thin upright bar without ends; u: direction of the railing"""
        v = np.array([-u[2], 0, u[0]])
        for s, t in ((u, v), (-u, v), (v, u), (-v, u)):
            self.quad(a+s*w/2-t*w/2, a+s*w/2+t*w/2, b+s*w/2+t*w/2, b+s*w/2-t*w/2, s, col)

    def arrays(self):
        self.c = [np.asarray(c).astype('u1') for c in self.c]
        return super().arrays()


class Ground(Sod):
    """the ground corners of world.mjs out"""

    def __init__(self, work):
        self.x = np.fromfile(work/'xyz.f32', '<f4').reshape(-1, 3).astype('f8')
        self.kind = np.fromfile(work/'finish.u8', 'u1').reshape(-1, 2)[:, 0]
        self.i = np.fromfile(work/'index.u32', '<u4').reshape(-1, 3).astype(int)
        k = self.kind[self.i[:, 0]]
        self.i, self.k, self.face, self.laid = self.i[k != 20], k[k != 20], np.flatnonzero(k != 20), []
        self.y = self.x[:, 1].copy()
        self.lo, self.hi = self.x[self.i].min(1)[:, [0, 2]], self.x[self.i].max(1)[:, [0, 2]]
        # corners at one place belong together
        self.at = np.unique(np.round(self.x[:, [0, 2]]*512).astype('i8'), axis=0, return_inverse=True)[1].ravel()

    def near(self, b, pad=0.):
        return np.flatnonzero((self.hi[:, 0] > b[0]-pad) & (self.lo[:, 0] < b[2]+pad) & (self.hi[:, 1] > b[1]-pad) & (self.lo[:, 1] < b[3]+pad))

    def tri(self, s):
        t = self.x[self.i[s]].copy()
        t[:, :, 1] = self.y[self.i[s]]
        return t

    def patch(self, b, pad=4.):
        """what lies in a box now, as a function (x, z) -> level and a function -> kind"""
        s = self.near(b, pad)
        m = Mesh(self.tri(s))
        k = self.k[s]
        return lambda x, z: m.hit(np.asarray(x, 'f8'), np.asarray(z, 'f8'))[1], lambda x, z: (lambda t: np.where(t >= 0, k[np.maximum(t, 0)], 255))(m.hit(np.asarray(x, 'f8'), np.asarray(z, 'f8'))[0])

    def same(self, v):
        """all corners at the places of the corners v"""
        return np.flatnonzero(np.isin(self.at, self.at[v]))


class Frame:
    """places beside a wall: at(s, off, y) with off behind the face (towards the high side)"""

    def __init__(self, line, side):
        self.line, self.side = line, side
        self.g = sh.LineString(line)
        self.length = self.g.length
        self.v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        self.cache = {}

    def plan(self, s, off):
        if off not in self.cache:
            self.cache[off] = offset(self.line, self.side*off) if len(self.line) > 1 and off else self.line
        q = self.cache[off]
        return np.array([np.interp(s, self.v, q[:, k]) for k in (0, 1)]).T

    def at(self, s, off, y):
        p = self.plan(s, off)
        return np.array([p[0], y, p[1]])

    def back(self, s):
        """unit vector towards the high side"""
        k = min(max(np.searchsorted(self.v, s, 'right')-1, 0), len(self.line)-2)
        d = self.line[k+1]-self.line[k]
        return np.array([d[1], 0, -d[0]])/np.linalg.norm(d)*self.side

    def along(self, s):
        k = min(max(np.searchsorted(self.v, s, 'right')-1, 0), len(self.line)-2)
        d = (self.line[k+1]-self.line[k])/np.linalg.norm(self.line[k+1]-self.line[k])
        return np.array([d[0], 0, d[1]])

    def beside(self, x, z):
        """length and signed distance (behind +) of places"""
        P = sh.points(x, z)
        s, d = sh.line_locate_point(self.g, P), sh.distance(self.g, P)
        q = sh.get_coordinates(sh.line_interpolate_point(self.g, s))
        n = np.array([self.back(a) for a in s])
        u = (np.asarray(x)-q[:, 0])*n[:, 0]+(np.asarray(z)-q[:, 1])*n[:, 2]
        return s, np.where(u >= 0, 1, -1)*d

    def strip(self, a, b):
        return band(self.line, self.side*a, self.side*b)


def profile(s, y, how, stone):
    """top of a wall: level, evenly sloping or in steps, never wavy. [(from, to, level, level)]"""
    q = lambda v: float(np.percentile(v, 80))
    if how == 'const' or how is None and np.ptp(np.percentile(y, (8, 92))) < .22:
        return [(s[0], s[-1], q(y), q(y))]
    k = np.polyfit(s, y, 1)
    r = y-np.polyval(k, s)
    if how == 'slope' or how is None and np.abs(r).max() < .16 and not stone and abs(k[0]) < .2:
        a, b = np.polyval(k, s[[0, -1]])+max(q(r), 0)
        return [(s[0], s[-1], float(a), float(b))]
    # steps of a hand or more, pieces of 2.4 m or longer
    n = max(int((s[-1]-s[0])/2.4), 1)
    e = np.linspace(s[0], s[-1], n+1)
    v = [round(q(y[(s >= a-1e-6) & (s <= b+1e-6)])/.1)*.1+.02 for a, b in zip(e[:-1], e[1:])]
    out = [[e[0], e[1], v[0], v[0]]]
    for a, b, h in zip(e[1:-1], e[2:], v[1:]):
        if abs(h-out[-1][2]) < .15:
            out[-1][1] = b
            out[-1][2] = out[-1][3] = max(h, out[-1][2])
        else:
            out.append([a, b, h, h])
    return [tuple(v) for v in out]


def upright(T, F, a, b, off, foot, top, mat, rng, front=True, joint=3.2, wear=1.):
    """one upright face between the lengths a and b: foot(s), top(s); darker and greener at the foot,
    streaks below the edge, joints, holes of the formwork or courses of brick and stone"""
    S0, S2 = T.get(0, F.plan(a, 0)), T.get(2, F.plan(a, 0))
    base = np.array(INK[mat], 'f8')
    tag = 4 if mat in ('stone', 'pale', 'blocks', 'old') else 0
    cuts = [v for v in F.v if a+.05 < v < b-.05]
    m = max(int(round((b-a)/joint)), 1)
    seams = [a+(b-a)*k/m for k in range(1, m)] if mat not in COURSES and mat != 'ribbed' else []
    s = np.unique(np.round(np.r_[a, b, cuts, seams], 4))
    fine = [s[0]]
    for u, v in zip(s[:-1], s[1:]):
        n = max(int(round((v-u)/.95)), 1)
        fine += [u+(v-u)*(k+(rng.uniform(-.18, .18) if k < n else 0))/n for k in range(1, n+1)]
    s = np.array(fine)
    f, t = np.array([foot(v) for v in s]), np.array([top(v) for v in s])
    h = np.maximum(t-f, .05)
    lv = [f-.4, f, f+np.minimum(.13, h*.2), f+np.minimum(.5, h*.5), np.maximum(t-.3, f+h*.6), t]
    tone = [.6, .68, .83, .96, 1., .93]
    c = np.zeros((len(lv), len(s), 4))
    for k, w in enumerate(tone):
        r = 1+rng.normal(0, .028, len(s))
        if k == 5:
            r *= np.where(rng.random(len(s)) < .3, .86, 1.)
        if k in (2, 3):
            r *= np.where(rng.random(len(s)) < .22, .9, 1.)
        w = 1-(1-w)*wear
        c[k, :, :3] = base*(w*r)[:, None]
        c[k, :, 1] += (4., 4., 3., 1., 0, 0)[k]*wear       # a breath of green at the foot
        c[k, :, 3] = tag
    sign = -1 if front else 1
    P = lambda i, y: F.at(s[i], off, y)
    for i in range(len(s)-1):
        n = F.back((s[i]+s[i+1])/2)*sign
        for k in range(len(lv)-1):
            S0.face([P(i, lv[k][i]), P(i+1, lv[k][i+1]), P(i+1, lv[k+1][i+1]), P(i, lv[k+1][i])], n, [c[k, i], c[k, i+1], c[k+1, i+1], c[k+1, i]])
    out = off+sign*.003
    for v in seams:
        n, u = F.back(v)*sign, F.along(v)*.006
        p, q = F.at(v, out, foot(v)-.05), F.at(v, out, top(v))
        S2.quad(p-u, p+u, q+u, q-u, n, (*(base*.5).astype(int), 0))
    if mat in ('concrete', 'white') and joint > 1.:
        for i in range(int((b-a)/1.2)):
            v = a+.6+1.2*i
            for y in np.arange(foot(v)+.45, top(v)-.2, 1.2):
                n, u = F.back(v)*sign, F.along(v)*.017
                p = F.at(v, out, y)
                S2.quad(p-u, p-UP*.017, p+u, p+UP*.017, n, (*(base*.55).astype(int), 0))
    if mat == 'ribbed':
        S1 = T.get(1, F.plan(a, 0))
        for v in np.arange(a+.08, b-.04, .17):
            S1.bar(F.at(v, off+sign*.02, foot(v)-.1), F.at(v, off+sign*.02, top(v)-.02), .07, .05, (*(base*rng.uniform(.95, 1.03)).astype(int), 0))
    if mat in COURSES:
        L, H, J, D, pal = COURSES[mat]
        y0 = min(foot(a), foot(b))-.06
        for r in range(int((max(top(a), top(b))-y0)/(H+J))+1):
            y = y0+r*(H+J)
            v = a-(L+J)*(.5*(r % 2)+(rng.uniform(0, .5) if mat not in BRICK else 0))
            while v < b:
                l = L*(1 if mat in BRICK else rng.uniform(.6, 1.25))
                p, q = max(v, a), min(v+l, b)
                e = [z for z in cuts if p < z < q]
                if e:
                    q = e[0]
                y1 = min(y+H, top((p+q)/2)-.004)
                if q-p > .02 and y1-y > .02 and y1 > foot((p+q)/2)-.05:
                    n = F.back((p+q)/2)*sign
                    d = off+sign*(D if mat in (*BRICK, 'board') else rng.uniform(.004, D))
                    low = np.clip((y-foot((p+q)/2))/.5, 0, 1)
                    ink = np.array(pal[rng.integers(len(pal))])*rng.uniform(.93, 1.07)*(.78+.22*low)
                    if mat in ('stone', 'pale'):
                        n = n+rng.normal(0, .07, 3)
                    S2.quad(F.at(p, d, y), F.at(q, d, y), F.at(q, d, y1), F.at(p, d, y1), n, (*np.clip(ink, 0, 255).astype(int), tag))
                v += l+J if not e else q-v+J
    return S0


def lid(T, F, a, b, o0, o1, top, ink, rng, tag=0):
    """level or sloping top between two offsets"""
    S = T.get(0, F.plan(a, 0))
    s = np.unique(np.r_[np.linspace(a, b, max(int((b-a)/1.1), 1)+1), [v for v in F.v if a < v < b]])
    g = np.array(ink, 'f8')*rng.uniform(.9, 1.06, (len(s), 1))
    for i in range(len(s)-1):
        c = np.c_[np.array([g[i], g[i+1], g[i+1]*.97, g[i]*.97]), np.full(4, tag)]
        S.face([F.at(s[i], o0, top(s[i])), F.at(s[i+1], o0, top(s[i+1])), F.at(s[i+1], o1, top(s[i+1])), F.at(s[i], o1, top(s[i]))], UP, c)


def body(T, F, seg, foot, rear, th, mat, rng, cap=False, band_=None):
    """wall piece: seg = (from, to, level, level) of its top; foot(s) low side, rear(s) ground behind"""
    a, b, ya, yb = seg
    top = lambda s: ya+(yb-ya)*(s-a)/max(b-a, 1e-6)
    d = .07 if cap else 0.
    t2 = lambda s: top(s)-d
    upright(T, F, a, b, 0., foot, t2, mat, rng)
    upright(T, F, a, b, th, lambda s: min(rear(s), t2(s)-.02), t2, mat if mat != 'blocks' else 'stone', rng, front=False)
    ink = np.array(INK[mat])*1.04
    if cap:
        o0, o1 = -.035, th+.035
        lid(T, F, a, b, o0, o1, top, COPING, rng)
        S, S2 = T.get(0, F.plan(a, 0)), T.get(2, F.plan(a, 0))
        s = np.unique(np.r_[a, b, [v for v in F.v if a < v < b]])
        for u, v in zip(s[:-1], s[1:]):
            n = F.back((u+v)/2)
            for o, k in ((o0, -1), (o1, 1)):
                S.quad(F.at(u, o, t2(u)), F.at(v, o, t2(v)), F.at(v, o, top(v)), F.at(u, o, top(u)), n*k, (*COPING, 0))
                S.quad(F.at(u, o, t2(u)), F.at(v, o, t2(v)), F.at(v, o-k*.04, t2(v)), F.at(u, o-k*.04, t2(u)), -UP, (*COPING, 0))
        for v in np.arange(a+1.1, b-.4, 1.1):
            u, n = F.along(v)*.005, UP*.002
            p, q = F.at(v, o0, top(v)), F.at(v, o1, top(v))
            S2.quad(p-u+n, p+u+n, q+u+n, q-u+n, UP, (0x55, 0x53, 0x4e, 0))
    else:
        lid(T, F, a, b, 0., th, top, ink if band_ is None else band_, rng)
        if band_ is not None:
            S = T.get(0, F.plan(a, 0))
            s = np.unique(np.r_[a, b, [v for v in F.v if a < v < b]])
            for u, v in zip(s[:-1], s[1:]):
                S.quad(F.at(u, -.006, top(u)-.16), F.at(v, -.006, top(v)-.16), F.at(v, -.006, top(v)), F.at(u, -.006, top(u)), -F.back((u+v)/2), (*band_, 0))
    S = T.get(0, F.plan(a, 0))
    for v, k in ((a, -1), (b, 1)):
        n, low = F.along(v)*k, min(foot(v), rear(v))-.35
        g, w = np.r_[np.array(INK[mat])*.72, 0], np.r_[np.array(INK[mat])*.97, 0]
        S.face([F.at(v, 0, low), F.at(v, th, low), F.at(v, th, t2(v)), F.at(v, 0, t2(v))], n, [g, g, w, w])
        if cap:
            S.quad(F.at(v, -.035, t2(v)), F.at(v, th+.035, t2(v)), F.at(v, th+.035, top(v)), F.at(v, -.035, top(v)), n, (*COPING, 0))


def mouth(T, F, seg, foot, rear, th, open_, rng, mat='concrete'):
    """garage mouth: beam and piers with a closed roller door half a metre behind the face"""
    a, b, ya, yb = seg
    top = lambda s: ya+(yb-ya)*(s-a)/max(b-a, 1e-6)
    m0, m1, h = open_
    u, v = a+m0, b-m1
    low = float(np.median([foot(s) for s in np.linspace(u, v, 7)]))
    sill = min(low+h, min(ya, yb)-.32)
    if v-u < .9 or sill-low < 1.5:
        body(T, F, seg, foot, rear, th, mat, rng)
        return 'wall without opening: room for %.1f x %.1f m only' % (v-u, sill-low)
    for p, q in ((a, u), (v, b)):
        if q-p > .08:
            body(T, F, (p, q, top(p), top(q)), foot, rear, th, mat, rng)
    upright(T, F, u, v, 0., lambda s: sill+.4, top, mat, rng, wear=.3)
    upright(T, F, u, v, th, lambda s: min(rear(s), top(s)-.02), top, mat, rng, front=False)
    lid(T, F, u, v, 0., th, top, np.array(INK[mat])*1.04, rng)
    S, S2, D = T.get(0, F.plan(u, 0)), T.get(2, F.plan(u, 0)), .62
    S.quad(F.at(u, 0, sill), F.at(v, 0, sill), F.at(v, D, sill), F.at(u, D, sill), -UP, (*[int(c*.62) for c in INK[mat]], 0))
    S.quad(F.at(u, 0, sill), F.at(v, 0, sill), F.at(v, 0, sill+.02), F.at(u, 0, sill+.02), -F.back((u+v)/2), (*INK[mat], 0))
    for s, k in ((u, 1), (v, -1)):
        S.quad(F.at(s, 0, foot(s)-.3), F.at(s, D, foot(s)-.3), F.at(s, D, sill), F.at(s, 0, sill), F.along(s)*k, (*[int(c*.75) for c in INK[mat]], 0))
    n = -F.back((u+v)/2)
    grey = np.array((0x6a, 0x6b, 0x69))*rng.uniform(.85, 1.1)
    S.face([F.at(u, D, low-.3), F.at(v, D, low-.3), F.at(v, D, sill), F.at(u, D, sill)], n, np.c_[[grey*.6, grey*.6, grey*.8, grey*.8], np.zeros(4)])
    for y in np.arange(low+.28, sill-.05, .3):
        S2.quad(F.at(u, D-.004, y), F.at(v, D-.004, y), F.at(v, D-.004, y+.022), F.at(u, D-.004, y+.022), n, (*(grey*.35).astype(int), 0))
    S.quad(F.at(u, .02, low+.012), F.at(v, .02, low+.012), F.at(v, D, low+.012), F.at(u, D, low+.012), UP, (*[int(c*.7) for c in INK[mat]], 0))
    return None


class Tiles:
    """one file a tier and a square of 128 m"""

    def __init__(self):
        self.t = {}

    def get(self, tier, p):
        k = (tier, int(np.floor(p[0]/128)), int(np.floor(p[1]/128)))
        if k not in self.t:
            self.t[k] = Faces()
        return self.t[k]


def cloud(x, z):
    """soft irregular pattern, -1 to 1"""
    return (np.sin(1.9*x+1.3*np.sin(.7*z))*np.sin(1.6*z+1.1*np.sin(.9*x))+.7*np.sin(4.7*x-2.9*z+np.sin(3.1*z))*np.sin(3.3*x+4.1*z))/1.7


def earth(S, t, name, size=0):
    """one triangle of ground, in small pieces with uneven colour (asphalt: in its one colour, lib.ASPHALT); size: paved
    with slabs of so many metres"""
    t = np.array(t)
    LAID.append(t)
    a = np.c_[t[:, [0, 2]], np.ones(3)]
    if size and abs(np.linalg.det(a)) > 1e-3:
        e = np.linalg.solve(a, t[:, 1])
        for w, col, down in slab_pieces(sh.Polygon(t[:, [0, 2]]), size):
            S.fan(np.c_[w[:, 0], np.c_[w, np.ones(len(w))]@e-down, w[:, 1]], col)
        return
    t = t[None]
    for _ in range(4):
        e = np.linalg.norm(t-np.roll(t, -1, 1), axis=2)
        k = e.max(1) > .8
        if not k.any():
            break
        q, l = t[k], e[k].argmax(1)
        i = np.arange(len(q))
        a, b, c = q[i, l], q[i, (l+1) % 3], q[i, (l+2) % 3]
        m = (a+b)/2
        t = np.concatenate([t[~k], np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    if name == 'road':
        g = np.cross(t[0, 1]-t[0, 0], t[0, 2]-t[0, 0])
        return S.loose(t, ASPHALT, g*(np.sign(g[1]) or 1))
    p = t.reshape(-1, 3)
    v = cloud(p[:, 0], p[:, 2])[:, None]
    if name == 'lawn':
        c = np.array(LAWN)*(1+.16*v)+np.array((9., 3, 0))*np.maximum(cloud(p[:, 0]*.6+9, p[:, 2]*.6), 0)[:, None]
    else:
        c = np.array(dict(walk=PAVING, gravel=GRAVEL).get(name, SOIL))*(1+(.05 if name == 'walk' else .14)*v)
    g = np.cross(t[0, 1]-t[0, 0], t[0, 2]-t[0, 0])
    g *= np.sign(g[1]) or 1
    f = np.arange(len(p)).reshape(-1, 3)
    if np.cross(t[0, 1]-t[0, 0], t[0, 2]-t[0, 0])[1] < 0:
        f = f[:, ::-1]
    S.mesh(p, np.repeat([g/(np.linalg.norm(g)+1e-12)], len(p), 0), np.c_[c, np.full(len(p), 3)], f)     # 3: no texture


class Fill:
    """What lies behind the walls. low(): corners of ground triangles that cross a wall go down;
    lay(): earth, lawn or paving where these triangles lay, up to the wall"""

    def __init__(self, G):
        self.G, self.first, self.sunk, self.owner = G, G.y.copy(), {}, {}

    def low(self, w, F, lo, hi, a, b, th):
        """lo, hi: level by length. Only along [a, b]"""
        G = self.G
        s = G.near(F.g.bounds, .2)
        q = sh.polygons(G.x[G.i[s]][:, :, [0, 2]])
        part = substring(F.g, a, b)
        # a corner at the upper level right before the wall would stand up as a spike
        v = np.unique(G.i[s[sh.dwithin(q, part, 1.2)]])
        t, d = F.beside(G.x[v, 0], G.x[v, 2])
        c = sh.distance(sh.points(G.x[v][:, [0, 2]]), part)
        k = (d < -.02) & (c < 1.2) & (c < -d+.25)
        for i, g in zip(v[k], lo(t[k])):
            if G.y[i] > g+.25:
                j = G.same([i])
                G.y[j] = g
                self.sunk.setdefault(int(G.at[i]), set()).add((w['id'], w['part']))
        hit = s[sh.intersects(q, part.buffer(.02))]
        if not len(hit):
            return 0
        v = np.unique(G.i[hit])
        t, d = F.beside(G.x[v, 0], G.x[v, 2])
        front, back = v[d < -.3], d >= -.3                 # close before the face belongs to its foot
        # only triangles that also have a corner in front fall over the wall
        cross = hit[np.isin(G.i[hit], front).any(1)]
        back &= np.isin(v, G.i[cross])
        y = lo(t[back])-.06
        v = v[back]
        n = 0
        for i, g in zip(v, y):
            j = G.same([i])
            if G.y[j[0]] > g:
                G.y[j] = g
                n += len(j)
                self.sunk.setdefault(int(G.at[i]), set()).add((w['id'], w['part']))
        return n

    def before(self, walls, deep=7.):
        """the lower ground before each wall, but not behind another one (light wells, corners, terraces)"""
        half = lambda F, k: sh.make_valid(F.g.buffer(k*F.side*deep, single_sided=True, join_style='mitre'))
        front, back, out = [half(w[0], 1) for w in walls], [half(w[0], -1) for w in walls], []
        tree = sh.STRtree([w[0].g for w in walls])

        def side(c, n):                                    # the half of a square at c that lies before a wall
            t = np.array([n[1], -n[0]])
            return sh.Polygon([c-t*deep, c+t*deep, c+(t-n)*deep, c-(t+n)*deep])
        for a, (F, hi, th, _, lo, _) in enumerate(walls):
            q = front[a]
            for b in tree.query(F.g, 'dwithin', deep):
                if b != a and F.g.distance(walls[b][0].g) > .3:  # high ground, not a terrace at the foot of this wall
                    O, high = walls[b][:2]
                    u, v = (F.g.project(sh.Point(c)) if k == 0 else O.g.project(sh.Point(c)) for k, c in enumerate(sh.get_coordinates(sh.shortest_line(F.g, O.g))))
                    if F.back(u)@O.back(v) < .5 and high(v) > (lo(u)+hi(u))/2:
                        q = q.difference(back[b])
            for b in tree.query(F.g, 'dwithin', .3):       # round an outer corner the lower ground goes on
                if b != a:
                    O = walls[b][0]
                    c = sh.get_coordinates(sh.shortest_line(F.g, O.g))[0]
                    m, n = F.back(F.g.project(sh.Point(c)))[[0, 2]], O.back(O.g.project(sh.Point(c)))[[0, 2]]
                    q = q.union(side(c, m).intersection(side(c, n)))
            # the body of the wall covers its own thickness
            body_ = F.g.buffer(-F.side*(th-.04), single_sided=True, join_style='mitre')
            out.append(sh.make_valid(sh.union_all([q, sh.make_valid(body_), F.g.buffer(.01, cap_style='flat')])))
        return out

    def lay(self, T, walls):
        """walls: (frame, hi(s), th, cover, lo(s), key) of those that hold ground"""
        G = self.G
        if not self.sunk:
            return {}
        down = np.isin(G.at, np.array(list(self.sunk)))
        front, tree, area, own = self.before(walls), sh.STRtree([w[0].g for w in walls]), {}, {w[5]: k for k, w in enumerate(walls)}
        for t in np.flatnonzero(down[G.i].any(1)):
            c = G.x[G.i[t]].copy()
            c[:, 1] = self.first[G.i[t]]
            p = sh.Polygon(c[:, [0, 2]])
            if p.area < 1e-5:
                continue
            A = np.c_[c[:, [0, 2]], np.ones(3)]
            try:
                e, low = np.linalg.solve(A, c[:, 1]), np.linalg.solve(A, G.y[G.i[t]])
            except np.linalg.LinAlgError:
                continue
            whole = lambda g: [x for x in sh.get_parts(sh.make_valid(g)) if x.geom_type == 'Polygon' and x.area > 1e-3]
            over = [int(k) for k in tree.query(p, 'dwithin', 3.)]
            mine = {own[o] for v in G.i[t] for o in self.sunk.get(int(G.at[v]), ()) if o in own}
            parts = [(p, ())]
            for k in mine | set(over):
                parts = [(x, g) for q, f in parts for u, g in ((q.difference(front[k]), f), (q.intersection(front[k]), f+(k,))) for x in whole(u)]
            # what lies before all these walls is the lower ground, before one of them a terrace at its foot
            parts = [(q, f) for q, f in parts if not mine <= set(f)]

            def rise(r, before=()):
                """level of the cover: that of the old triangle, at a wall that of the ground behind it"""
                y = r@e[:2]+e[2]
                for k in over:
                    F, hi, th, _, lo, _ = walls[k]
                    u, d = F.beside(r[:, 0], r[:, 1])
                    y = np.minimum(y, lo(u)-.03) if k in before else np.where((d > -.02) & (d < th+.05), hi(u)-.005, y)
                for k in over if before else ():           # close behind a wall its own level counts more
                    if k not in before:
                        F, hi = walls[k][:2]
                        u, d = F.beside(r[:, 0], r[:, 1])
                        y = np.where((d > .02) & (d < 1.8) & (u > .02) & (u < F.length-.02), np.maximum(y, hi(u)-.005), y)
                return y
            kind = int(G.k[t])
            near_ = min(over, key=lambda k: walls[k][0].g.distance(p)) if over else None
            name, size = KIND.get(kind, 'lawn'), SLAB.get(kind, 0)
            if name == 'bed' or name == 'lawn' and near_ is not None and walls[near_][3] == 'soil' and walls[near_][0].g.distance(p) < .05:
                name = 'soil'
            rim = p.exterior
            # grass and earth: the page lays them into the ground, see lib.Sod; earth on a lawn is its own surface,
            # and so is what lies below the body of a wall, or grass would grow up through its top
            green = name in ('lawn', 'soil') and (6 if name == 'soil' and kind != 6 else 255)
            body = sh.union_all([walls[k][0].strip(-.02, walls[k][2]) for k in over]) if green == 255 and kind != 6 else sh.Polygon()
            for q, f_ in parts:
                for g, sort in [(x, s) for u, s in ((q.difference(body), green), (q.intersection(body), 6)) for x in whole(u)] if q.intersects(body) else [(q, green)]:
                    for h in sh.get_parts(sh.constrained_delaunay_triangles(g)) if len(g.exterior.coords) > 4 or len(g.interiors) else [g]:
                        r = sh.get_coordinates(h.exterior)[:-1]
                        y = rise(r, f_)
                        if (y-(r@low[:2]+low[2])).max() < .015:
                            continue
                        area[name] = area.get(name, 0)+h.area
                        if sort:
                            G.sod(t, [np.c_[r[:, 0], y, r[:, 1]][:3]], sort)
                            continue
                        earth(T.get(0, r[0]), np.c_[r[:, 0], y+.004, r[:, 1]], name, size)
                # beside the end of a wall the cover breaks off: a short bank down to the lower ground
                r = sh.get_coordinates(q.exterior)
                for u, v in zip(r[:-1], r[1:]):
                    m, l = (u+v)/2, np.linalg.norm(v-u)
                    if l < .03 or rim.distance(sh.Point(m)) < 2e-3 or any(walls[k][0].g.distance(sh.Point(m)) < walls[k][2]+.05 for k in over):
                        continue
                    y = rise(np.array([u, v]), f_)
                    drop = y-(np.array([u, v])@low[:2]+low[2])
                    if drop.max() < .04:
                        continue
                    n = np.array([v[1]-u[1], u[0]-v[0]])/l
                    if q.contains(sh.Point(m+n*.01)):
                        n = -n
                    w = np.array([u, v])+n*np.clip(drop, 0, 1.3)[:, None]*.45
                    f = w@low[:2]+low[2]-.03
                    S = T.get(0, u)
                    for tri in ((0, 1, 2), (0, 2, 3)):
                        P = np.array([(u[0], y[0]+.004, u[1]), (v[0], y[1]+.004, v[1]), (w[1, 0], f[1], w[1, 1]), (w[0, 0], f[0], w[0, 1])])[list(tri)]
                        if np.linalg.norm(np.cross(P[1]-P[0], P[2]-P[0])) > 1e-5:
                            if green:
                                G.sod(t, [P-np.c_[0*P[:, 0], .004*(np.array(tri) < 2), 0*P[:, 0]]], green)
                                continue
                            earth(S, P, name, size)
        return {k: round(v, 1) for k, v in area.items()}

    def rise(self, w, F, top):
        """Lawn behind a wall that holds no ground: the triangles of the ground are too coarse for the step the survey has at
        the wall, and a trough stays behind it. The lawn is laid from the back of the wall, at the level of the survey
        but below the top, down to the ground w['lawn'] metres behind. top: lowest top of the wall. Returns m2"""
        G, wide, th, done = self.G, w['lawn'], w['th'], 0.
        s, _, hi = levels(w)
        hi = np.minimum(nd.maximum_filter1d(hi, max(int(3/max(s[1]-s[0], .1)) | 1, 3), mode='nearest'), top-.03)
        strip = sh.make_valid(F.g.buffer(-F.side*(th+wide), single_sided=True, join_style='mitre')).difference(
            sh.make_valid(F.g.buffer(-F.side*(th-.03), single_sided=True, join_style='mitre')).buffer(1e-4))
        for t in G.near(strip.bounds, .1):
            c = G.x[G.i[t]].copy()
            c[:, 1] = G.y[G.i[t]]
            p = sh.Polygon(c[:, [0, 2]])
            if p.area < 1e-5 or not p.intersects(strip):
                continue
            e = np.linalg.solve(np.c_[c[:, [0, 2]], np.ones(3)], c[:, 1])
            g = p.intersection(strip)
            b = np.floor(np.array(g.bounds)/.8).astype(int)
            for q in [q for i in range(b[0], b[2]+1) for k in range(b[1], b[3]+1) for q in sh.get_parts(g.intersection(sh.box(i*.8, k*.8, i*.8+.8, k*.8+.8)))]:
                if q.geom_type != 'Polygon' or q.area < 2e-4:
                    continue
                r = sh.get_coordinates(q.exterior)[:-1]
                u, d = F.beside(r[:, 0], r[:, 1])
                low = r@e[:2]+e[2]
                f = np.clip((th+wide-d)/(wide/2), 0, 1)*np.clip(u/.8, 0, 1)
                y = np.maximum(low, low+(np.interp(u, s, hi)-low)*f)
                if (y-low).max() < .008:
                    continue
                done += q.area
                G.sod(t, [np.c_[r[:, 0], y, r[:, 1]][[0, k, k+1]] for k in range(1, len(r)-1)], 255 if KIND.get(int(G.k[t])) == 'lawn' else 5)
        return done


def crossings(F):
    """lengths of a wall that flights of the list go through"""
    global _flights
    if '_flights' not in globals():
        _flights = []
        for r in measured():
            if r['kind'] == 'steps' and r['use'].startswith('build') and r.get('foot') and r.get('top'):
                for q in r.get('flights') or [r]:
                    if q.get('foot') and q.get('top'):
                        a, b = (np.array([p[:2] for p in q[k]], 'f8') for k in ('foot', 'top'))
                        _flights.append((r['id'], sh.MultiPoint(np.r_[a, b]).convex_hull, b.mean(0)-a.mean(0)))
    out = []
    for id, g, d in _flights:
        q = F.g.intersection(g.buffer(.05))
        for p in sh.get_parts(q):
            if p.geom_type != 'LineString' or p.length < .5:
                continue
            s = sorted(F.g.project(sh.Point(c)) for c in (p.coords[0], p.coords[-1]))
            u = F.along(sum(s)/2)
            if np.linalg.norm(d) > .1 and abs(u[0]*d[0]+u[2]*d[1])/np.linalg.norm(d) > .75:
                continue                                   # the wall runs beside the flight
            out.append((max(s[0]-.02, 0), min(s[1]+.02, F.length), id))
    return out


def openings(w, F):
    """parts of a wall that stay open: flights, measured gaps, recesses"""
    out = crossings(F)
    out += [(a, b, 'gap') for a, b in w.get('gap', [])]
    for r in w['recess']:
        s = sorted(F.g.project(sh.Point(c)) for c in (r[0], r[-1]))
        out.append((*s, 'recess'))
    return sorted(out)


def rest(a, b, gaps, least=.35):
    out = []
    for g in gaps:
        if g[0]-a > least:
            out.append((a, g[0]))
        a = max(a, g[1])
    if b-a > least:
        out.append((a, b))
    return out


def prep(G, P):
    """for trials without ground.py: the two sides of a wall at the levels of the survey"""
    for turn in (1, 0):                                    # the low sides last
        for w in P:
            if w.get('kind') in ('free', 'seat', 'low', 'stones', 'bed') and not turn:
                continue
            F = Frame(w['line'], w['side'])
            s, lo, hi = levels(w)
            q = F.g.buffer(4.)
            v = np.flatnonzero(sh.contains_xy(q, G.x[:, 0], G.x[:, 2]))
            t, d = F.beside(G.x[v, 0], G.x[v, 2])
            m = d > 0 if turn else d <= 0.
            v, t, d = v[m], t[m], np.abs(d[m])
            sv = survey(G.x[v, 0], G.x[v, 2])+level(G.x[v, 0], G.x[v, 2])
            y = np.where(d < 1.8, np.interp(t, s, hi if turn else lo), sv)
            G.y[v] = np.where(np.isfinite(y), y, G.y[v])


class Near(Old):
    """Old for one wall after the other, every file read once"""

    def __init__(self, public, box):
        self.public, self.f, self.placed, self.read, self.out = Path(public), [], {}, {}, []
        q = codec.area([int(np.floor(box[0]))-4, int(np.floor(box[1]))-4, int(np.ceil(box[2]))+4, int(np.ceil(box[3]))+4])
        self.list, self.rows = q['props'], [r for r in q['plants'] if r['name'] != 'trunks' and r['kind'] != 'tree']

    def at(self, b):
        self.f = []
        for r in self.list:
            q = r['box']
            if q[0] > b[2] or q[2] < b[0] or q[1] > b[3] or q[3] < b[1]:
                continue
            if r['path'] not in self.read:
                file = codec.load(r['path'], self.public)
                t = codec.Tile(file.raw)
                p = t.xyz.astype('f8')
                self.read[r['path']] = dict(path=r['path'], tier=r['tier'], file=file, t=t, p=p, y=p[:, 1].copy(), tag=t.rgba[:, 3])
            f = self.read[r['path']]
            f['near'] = (f['p'][:, 0] > b[0]) & (f['p'][:, 0] < b[2]) & (f['p'][:, 2] > b[1]) & (f['p'][:, 2] < b[3])
            if f['near'].any():
                self.f.append(f)

    def walls(self, F, foot):
        """how much of a line has upright faces of an old object beside it, and which files"""
        s = np.linspace(.1, F.length-.1, max(int(F.length/.25), 3))
        p = F.plan(s, 0)
        hit, names = np.zeros(len(s), bool), {}
        for f in self.f:
            if f['tier'] > 1:
                continue
            i = f['t'].index
            i = i[f['near'][i].all(1) & (f['tag'][i[:, 0]] >> 4 & 3 == 0) & (f['tag'][i[:, 0]] & 15 < 7)]
            if not len(i):
                continue
            q = f['p'][i]
            n = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])
            k = (np.abs(n[:, 1]) < .3*np.linalg.norm(n, axis=1)) & (np.ptp(f['y'][i], axis=1) > .22)
            q, y = q[k], f['y'][i[k]]
            for a, b in ((0, 1), (1, 2), (2, 0)):
                e = np.linalg.norm(q[:, a][:, [0, 2]]-q[:, b][:, [0, 2]], axis=1) > .3
                if not e.any():
                    continue
                g = sh.linestrings(np.stack([q[e, a][:, [0, 2]], q[e, b][:, [0, 2]]], 1))
                tree = sh.STRtree(g)
                j, l = tree.query(sh.points(p), 'dwithin', .55)
                lv = foot(s[j])
                ok = (y[e][l].max(1) > lv+.2) & (y[e][l].min(1) < lv+1.3)
                hit[j[ok]] = True
                if ok.any():
                    names[f['path']] = names.get(f['path'], 0)+int(ok.sum())
        return float(hit.mean()), sorted(names, key=lambda k: -names[k])[:3]

    def save(self, target, down=6.):
        """plants rooted in a wall go under the ground, then every changed file is written"""
        area = sh.union_all(self.out)
        sh.prepare(area)
        for r in self.rows if self.out else []:
            f = codec.load(r['path'], self.public)
            t = codec.Plants(f.raw)
            p = t.xyz
            b = area.bounds
            i = np.flatnonzero((p[:, 0] > b[0]) & (p[:, 0] < b[2]) & (p[:, 2] > b[1]) & (p[:, 2] < b[3]))
            i = i[sh.intersects_xy(area, p[i, 0], p[i, 2])]
            if len(i):
                d = np.zeros(t.n)
                d[i] = -down
                self.placed[r['path']] = dict(file=f, t=t, d=d)
        self.f = list(self.read.values())
        return super().save(target)


def held(G, F, off, near_=(.1, 4.5)):
    """how far the ground of the model lies from the survey at its corners on one side: median, count"""
    b = F.g.buffer(5).bounds
    v = np.flatnonzero((G.x[:, 0] > b[0]) & (G.x[:, 0] < b[2]) & (G.x[:, 2] > b[1]) & (G.x[:, 2] < b[3]) & (G.kind != 20))
    if not len(v):
        return 0., 0
    s, d = F.beside(G.x[v, 0], G.x[v, 2])
    d = d*off
    k = (d > near_[0]) & (d < near_[1]) & (s > .05) & (s < F.length-.05)
    q = G.y[v[k]]-survey(G.x[v[k], 0], G.x[v[k], 2])-level(G.x[v[k], 0], G.x[v[k], 2])
    q = q[np.isfinite(q)]
    return (float(np.median(q)), len(q)) if len(q) >= 3 else (0., len(q))


def plan(w, G, old=None):
    """levels, openings and top of one piece from the ground as it is now"""
    F, k = Frame(w['line'], w['side']), w.get('kind')
    info = dict(id=w['id'], part=w['part'], area=w['area'], kind=k or 'wall', built=False, length=round(F.length, 1), notes=list(w.get('notes', [])))
    j = dict(w=w, F=F, info=info, k=k, th=w['th'])
    hit = G.patch(F.g.buffer(4).bounds)[0]
    s, lo, hi = levels(w)
    p = np.array([[F.plan(v, o) for o in (-.25, -.6, -1.)] for v in s])
    r = np.array([[F.plan(v, w['th']+o) for o in (.5, 1., 1.6)] for v in s])
    g, gb = hit(p[..., 0], p[..., 1]), hit(r[..., 0], r[..., 1])
    if not np.isfinite(g).any() and not np.isfinite(gb).any():
        info['why'] = 'no ground of the model beside it'
        return j
    fill_ = lambda v: np.interp(s, s[np.isfinite(v)], v[np.isfinite(v)]) if np.isfinite(v).any() else None
    with np.errstate(all='ignore'):
        front, rear = fill_(np.nanmin(g, 1)), fill_(np.nanmedian(gb, 1))
    front, rear = front if front is not None else fill_(lo), rear if rear is not None else fill_(hi)
    if front is None or rear is None:
        info['why'] = 'no level on one side, neither in the model nor in the survey'
        return j
    info['ground'] = [round(float(np.median(front)), 2), round(float(np.median(rear)), 2)]
    if k not in FLAT and k not in ('stones', 'bed'):
        # the triangles of the ground smear the step, the survey has it; the model may lie higher or lower
        # as a whole. Only as far as the ground beside the line shows it too
        (a, n), (b, m) = held(G, F, -1), held(G, F, 1)
        u, v = float(np.nanmedian(front-lo)), float(np.nanmedian(rear-hi))
        a = 0. if abs(a) < .06 else max(a, min(u, 0)) if a < 0 else min(a, max(u, 0))
        b = 0. if abs(b) < .06 else min(b, max(v, 0)) if b > 0 else max(b, min(v, 0))
        if max(abs(a), abs(b)) > .25:
            info['notes'].append(f'ground of the model off the survey by {a:+.2f} below, {b:+.2f} behind')
        if fill_(lo) is not None:
            front = fill_(lo)+a
        if fill_(hi) is not None:
            rear = np.maximum(fill_(hi)+b, front)
    sm = lambda v: nd.gaussian_filter1d(nd.median_filter(v, 5, mode='nearest'), 1., mode='nearest')
    front, rear = sm(front), sm(rear)
    info.update(survey=[round(float(np.nanmedian(lo)), 2), round(float(np.nanmedian(hi)), 2)], drop=round(float(np.median(rear-front)), 2))
    j.update(s=s, front=front, rear=rear, foot=lambda v: float(np.interp(v, s, front)), back=lambda v: float(np.interp(v, s, rear)))
    if k in ('stones', 'bed'):
        return j
    gaps = openings(w, F)
    if gaps:
        info['gaps'] = [[round(float(a), 1), round(float(b), 1), c] for a, b, c in gaps]
    if k == 'tiers':
        q = w['base']+w['rise']*w['tier']
        y = np.full(len(s), q+w['rise'])
        j.update(foot=lambda v: q-.02, back=lambda v: q+w['rise']-.06, th=w['depth'])
    elif w.get('h') is not None:
        y = front+w['h']
        if k not in FLAT:
            y = np.minimum(y, np.maximum(rear+.12, front+.25))
    else:
        y = rear+w.get('up', .03)
    segs = [(max(a[0], 0.), min(b[0], F.length), a[1], b[1]) for a, b in zip(w.get('tops', []), w.get('tops', [])[1:])]
    for a, b in rest(0, F.length, gaps) if not segs else []:
        m = (s >= a-.3) & (s <= b+.3)
        first = len(segs)
        for g in profile(s[m], y[m], w.get('top'), w.get('m') in ('stone', 'pale', *BRICK)):
            f = lambda v: g[2]+(g[3]-g[2])*(v-g[0])/max(g[1]-g[0], 1e-6)
            u, v = max(g[0], a), min(g[1], b)
            if v-u > .05:
                segs.append((u, v, f(u), f(v)))
        if len(segs) > first:                              # to the ends of the kept part
            segs[first] = (a, *segs[first][1:])
            segs[-1] = (segs[-1][0], b, *segs[-1][2:])
    if not segs:
        info['why'] = 'flights take the whole line'
        return j
    j.update(segs=segs, gaps=gaps, keep=rest(0, F.length, gaps))
    return j


def join(jobs):
    """walls that meet at nearly one level get the same top"""
    by = {(j['w']['id'], j['w']['part']): j for j in jobs if 'segs' in j}
    for j in by.values():
        for e, o in j['w'].get('meets', {}).items():
            o = by.get(tuple(o))
            if o is None or j['k'] == 'tiers' or j['k'] != o['k']:
                continue
            q = o['F'].g.project(sh.Point(j['w']['line'][e]))
            y = next((g[2]+(g[3]-g[2])*(q-g[0])/max(g[1]-g[0], 1e-6) for g in o['segs'] if g[0]-.4 <= q <= g[1]+.4), None)
            g = list(j['segs'][e])
            i = 2 if e == 0 else 3
            if y is not None and .001 < abs(g[i]-y) < .3:
                if abs(g[2]-g[3]) < .01:
                    g[2] = g[3] = y
                else:
                    g[i] = y
                j['segs'][e] = tuple(g)


def build(P, G, T, old=None, seed=7):
    """builds the pieces P; returns rows for log.json, plants, tests of walking"""
    fill, plants, push, holds = Fill(G), [], [], []
    H = sh.STRtree(footprints()[0])
    # 1. levels of every piece from the ground as it is now
    jobs = [plan(w, G) for w in P]
    join(jobs)
    # 2. ground triangles that fall over a wall
    for j in jobs:
        w, F, k = j['w'], j['F'], j['k']
        if 'segs' not in j or k in FLAT or k == 'tiers' and w['tier'] or np.percentile(j['rear']-j['front'], 85) < .22:
            continue
        s = j['s']
        top = np.max([np.where((s >= g[0]-.3) & (s <= g[1]+.3), np.interp(s, g[:2], g[2:]), -np.inf) for g in j['segs']], 0)
        hi = np.where(np.isfinite(top), np.minimum(j['rear'], top-.02), j['rear'])
        lo, hi = (lambda v, a=s, b=j['front']: np.interp(v, a, b)), (lambda v, a=s, b=hi: np.interp(v, a, b))
        j['info']['ground_corners'] = sum(fill.low(w, F, lo, hi, a, b, w['th']) for a, b in rest(0, F.length, j['gaps'], .1))
        holds.append((F, hi, w['th'], 'soil' if w.get('p') in ('shrubs', 'dense', 'ivy', 'hedge') else 'lawn', lo, (w['id'], w['part'])))
    laid = fill.lay(T, holds)
    for j in jobs:
        if j['w'].get('lawn') and 'segs' in j:
            j['info']['lawn'] = round(fill.rise(j['w'], j['F'], min(min(g[2:]) for g in j['segs'])), 1)
    for j in jobs:                                         # ground that still stands up right before a wall
        if j['k'] in FLAT or 'segs' not in j:
            continue
        a = G.near(j['F'].g.bounds, 1.)
        v = np.unique(G.i[a])
        s, d = j['F'].beside(G.x[v, 0], G.x[v, 2])
        c = sh.distance(sh.points(G.x[v][:, [0, 2]]), j['F'].g)
        k = (d < -.02) & (c < 1.2) & (c < -d+.05)
        j['info']['humps'] = len(np.unique(G.at[v[k][G.y[v[k]] > np.interp(s[k], j['s'], j['front'])+.5]]))
    # 3. the walls themselves
    for j in jobs:
        w, F, info, k, th, mat = j['w'], j['F'], j['info'], j['k'], j['th'], j['w'].get('m', 'concrete')
        if 'why' in info:
            continue
        rng = np.random.default_rng([seed, sum(map(ord, w['id'])), w['part']])
        s, foot, rear = j['s'], j['foot'], j['back']
        b = F.g.buffer(4).bounds
        hit = G.patch(b)[0]
        above = lambda x, z: np.fmax(hit(x, z), np.interp(F.beside(np.atleast_1d(x), np.atleast_1d(z))[0], s, j['rear']))
        if old is not None:
            old.at(b)
            info['model_has'], info['in'] = old.walls(F, lambda v: np.interp(v, s, j['front']))
            info['model_has'] = round(info['model_has'], 2)
        if k not in FLAT and k not in ('stones', 'bed'):   # how far the ground covers the foot
            c = np.array([F.plan(v, -.3) for v in s])
            c = hit(c[:, 0], c[:, 1])-j['front']
            info['foot_under_ground'] = round(float(np.nanmedian(c)), 2) if np.isfinite(c).any() else None
            y_ = np.max([np.where((s >= g[0]-.01) & (s <= g[1]+.01), np.interp(s, g[:2], g[2:]), -np.inf) for g in j['segs']], 0)
            m = np.isfinite(y_) & np.isfinite(c)
            if m.any():                                    # upright() goes .4 below the foot
                info['floats'] = round(float((c[m] < -.36).mean()), 2)
                if (c[m] < -.1).any():                     # the wall stands on the ground, not above it
                    j['front'] = np.where(m, j['front']+np.clip(np.nan_to_num(c), -2.5, 0), j['front'])
                    foot = j['foot'] = lambda v, a=s, b=j['front']: float(np.interp(v, a, b))
                info['buried'] = round(float((c[m] > np.maximum(.35, .4*(y_[m]-j['front'][m]))).mean()), 2)
        if k == 'stones':
            n = stones.row(T.get(0, F.plan(F.length/2, 0)), w['line'], hit, w['size_'], w['rows'], rng, w['side'])
            info.update(built=True, stones=n, face=np.round(w['line'], 2).tolist())
            if w.get('p'):
                plants += stones.shrubs(w['line'], w['side'], hit, rng, 'shrubs', (.75, 1.3), .8)
            continue
        if k == 'bed':
            q = sh.make_valid(sh.Polygon(np.r_[w['line'], w['upper'][::-1]]))
            info.update(built=True, stones=stones.bed(T.get(0, F.plan(F.length/2, 0)), q, hit, rng), face=np.round(w['line'], 2).tolist())
            u = np.array(w['upper'])
            y = hit(u[:, 0], u[:, 1])
            if np.isfinite(y).all():
                info['rail'] = round(rails.rail(T.get(1, u[0]), np.c_[u[:, 0], y, u[:, 1]], 1.07, 'tube'), 1)
            continue
        segs, keep = j['segs'], j['keep']
        show = [max(0., (a+b_)/2-foot((p+q)/2)) for p, q, a, b_ in segs]
        info['top'] = [round(float(segs[0][2]), 2), round(float(segs[-1][3]), 2)]
        info['shows'] = [round(min(show), 2), round(max(show), 2)]
        if max(show) < .12:
            info['why'] = f'nothing of it would show: ground {foot(F.length/2):.2f} below and {rear(F.length/2):.2f} behind'
            continue
        if mat == 'blocks':
            for a, b_, ya, yb in segs:
                v = a
                while v < b_-.25:
                    l = min(rng.uniform(.7, 1.15), b_-v)
                    c, d, y0 = v+l/2, max((ya+yb)/2-foot(v+l/2), .3), foot(v+l/2)
                    n = max(int(round(d/.52)), 1)
                    for r in range(n):
                        stones.block(T.get(0, F.plan(c, 0)), F.at(c, .05*r, y0-(.12 if r == 0 else 0)+d/n*r), F.along(c), -F.back(c), l-.03, d/n+(.12 if r == 0 else -.015), th, rng)
                    v += l
        else:
            for g in segs:
                if k == 'mouth':
                    q = mouth(T, F, g, foot, rear, th, w.get('open', [.3, .3, 2.3]), rng, mat)
                    if q:
                        info['notes'].append(q)
                else:
                    body(T, F, g, foot, rear, th, mat, rng, bool(w.get('cap')), (0x35, 0x58, 0x86) if w.get('band') == 'blue' else None)
        if w.get('ledge'):                                 # the lower strip before the seat walls of the school
            for a, b_, ya, yb in segs:
                L = Frame(offset(w['line'], -w['side']*.45), w['side'])
                body(T, L, (a, b_, foot(a)+.16, foot(b_)+.16), lambda v: foot(v), lambda v: foot(v)+.1, .45, mat, rng)
        for e, k_ in ((0, 0), (-1, -1)):                   # a return into the higher ground at open ends
            v = 0. if e == 0 else F.length
            y_ = segs[k_][2 if e == 0 else 3]
            if w.get('meets', {}).get(e) or k in FLAT or k in ('tiers', 'mouth') or mat == 'blocks' or rear(v)-foot(v) < .5 or keep[k_][k_] != v or w.get('h') is not None:
                continue
            p, n = F.plan(v, 0), F.back(v)
            q = p+n[[0, 2]]*1.3
            if len(H.query(sh.LineString([p, q]).buffer(.3), 'intersects')):
                continue
            u = F.along(v)[[0, 2]]*(1 if e == 0 else -1)
            R = Frame(np.array([p, q]), 1)
            R = Frame(np.array([p, q]), 1 if (R.back(.5)[[0, 2]]@u) > 0 else -1)
            body(T, R, (0, 1.3, y_, y_), lambda t, a=foot(v), c=rear(v): a+(c-a)*min(t/1.3, 1), lambda t, c=rear(v): c, th, mat, rng, bool(w.get('cap')))
        if w.get('pier') or w.get('piers'):
            for c in w.get('piers') or [F.plan(v, th/2) for v in (.25, F.length-.25)]:
                y0 = float(np.nanmin(hit(np.array([c[0]]), np.array([c[1]])))) if w.get('piers') else foot(0.)
                pier(T, c, F.along(F.length/2), y0, (segs[0][2] if w.get('pier') else y0+1.1)+.25, 'brick' if w.get('piers') or mat == 'concrete' else mat, rng)
        info.update(built=True, face=np.round(w['line'], 2).tolist(), low=round(foot(F.length/2), 2), high=round(rear(F.length/2), 2), size=w['size'], material=mat)
        # railing where one can stand above a drop
        r = w.get('r', 'tube')
        if r:
            n = 0.
            for a, b_, ya, yb in segs:
                q = np.unique(np.r_[np.linspace(a, b_, max(int((b_-a)/.5), 1)+1), [v for v in F.v if a < v < b_]])
                f = lambda v: ya+(yb-ya)*(v-a)/max(b_-a, 1e-6)
                on = np.array([(f(v)-foot(v) > .6 or r in ('mesh', 'hand', 'white')) for v in q])
                lab, m = nd.label(on)
                for i in range(1, m+1):
                    z = q[lab == i]
                    if z[-1]-z[0] < .8:
                        continue
                    z = np.unique(np.r_[z[0]+(.12 if z[0] == a else 0), [v for v in F.v if z[0]+.2 < v < z[-1]-.2], z[-1]-(.12 if z[-1] == b_ else 0)])
                    off = w['roff'] if w.get('roff') else th/2
                    run = np.array([F.at(v, off, f(v) if not w.get('roff') else rear(v)) for v in z])
                    up = max(1.07-max(float(np.median([f(v)-rear(v) for v in z])), 0), .5) if r != 'hand' else .5
                    n += rails.rail(T.get(1, F.plan(z[0], 0)), run, up if not w.get('roff') else 1.07, r)
            info['rail'] = round(n, 1)
        # planting
        if w.get('p') and k != 'tiers' or w.get('p') and w.get('tier') == max(z['tier'] for z in P if z['id'] == w['id']):
            for a, b_, *_ in segs:
                if b_-a < .8:
                    continue
                line = lambda o: np.array([F.plan(v, o) for v in np.unique(np.r_[a+.1, [v for v in F.v if a+.3 < v < b_-.3], b_-.1])])
                if w['p'] == 'hedge':
                    info['hedge'] = info.get('hedge', 0)+stones.hedge(T.get(1, F.plan(a, 0)), line(th+.42+w.get('poff', 0)), above if w.get('h') is None else hit, rng, height=.9)
                else:
                    o = dict(shrubs=(th+.4,), dense=(th+.4, th+1.05, th+1.7), ivy=(th+.25,), tall=(th+.4,), reeds=(th+.3,))[w['p']]
                    plants += stones.shrubs(line(0.), w['side'], above if w.get('h') is None else hit, rng, w['p'], o)
        if w.get('q'):
            for a, b_, *_ in segs:
                line = np.array([F.plan(v, 0.) for v in np.unique(np.r_[a+.1, [v for v in F.v if a+.3 < v < b_-.3], b_-.1])])
                if w['q'] == 'hedge':
                    info['hedge'] = info.get('hedge', 0)+stones.hedge(T.get(1, F.plan(a, 0)), np.array([F.plan(v, -.5) for v in (a+.1, b_-.1)]), hit, rng, height=.8)
                else:
                    plants += stones.shrubs(line, -w['side'], hit, rng, w['q'], (.35,), .6 if w['q'] != 'tall' else .8, (.6, 1.2) if w['q'] == 'tall' else (.45, .9))
        # old things in the body of the wall go down, plants on lowered ground stand on the fill
        if old is not None and k not in ('tiers',):
            q = sh.union_all([sh.make_valid(sh.Polygon(np.r_[[F.plan(v, -.02) for v in z], [F.plan(v, th+.05) for v in z][::-1]])) for z in [np.unique(np.r_[a, [v for v in F.v if a < v < b_], b_]) for a, b_, *_ in segs]])
            down = lambda x, z: np.full(len(x), -6.)
            info['pieces_removed'] = old.lift(q, down, .02)[0]
            old.out.append(q)
        # pushes against it
        for a, b_, ya, yb in segs:
            v = (a+b_)/2
            if b_-a < 1.2 or (ya+yb)/2-foot(v) < .5:
                continue
            p, n = F.plan(v, 0.), F.back(v)[[0, 2]]
            push.append(dict(name=f"{w['id']} {w['part']} from below", **{'from': np.round(p-n*1.2, 3).tolist()}, to=np.round(p+n*.2, 3).tolist(), y=foot(v), half=(b_-a)/2, line=1.2+(th if k == 'mouth' else 0), top=[min(ya, yb), max(ya, yb)]))
            if info.get('rail'):
                push.append(dict(name=f"{w['id']} {w['part']} from above", **{'from': np.round(p+n*(th+1.3), 3).tolist()}, to=p.tolist(), y=rear(v), half=(b_-a)/2, line=th+1.3, top=[min(ya, yb), max(ya, yb)]))
    return [j['info'] for j in jobs], plants, push, laid


def pier(T, c, u, y0, y1, mat, rng, size=.46):
    """square pillar with a stone cap"""
    v = u[[0, 2]]*size/2
    n = np.array([v[1], -v[0]])
    F = Frame(np.array([c-v+n, c+v+n]), 1)
    if F.back(0)[[0, 2]]@n > 0:
        F = Frame(F.line, -1)
    body(T, F, (0, size, y1, y1), lambda s: y0, lambda s: y0, size, mat, rng, True)


def banks(T, G, area, old=None, seed=11):
    """places where the description has shrubs or stones on a slope and no wall (banks.json)"""
    log, plants, houses = [], [], footprints()[0]
    H = sh.STRtree(houses)
    for b in json.loads((HERE/'banks.json').read_text(encoding='utf8')):
        if b['area'] != area:
            continue
        rng, g = np.random.default_rng([seed, sum(map(ord, b['id']))]), sh.LineString(b['line'])
        q = g.buffer(b['wide'], cap_style='flat' if len(b['line']) > 1 else 'round')
        q = q.difference(sh.union_all(houses[H.query(q)]).buffer(.4))
        hit, kind = G.patch(q.bounds)
        soft = lambda x, z: bool(~np.isin(kind(np.atleast_1d(x), np.atleast_1d(z)), (*HARD, 20, 255))[0])
        ground = lambda x, z: np.where(np.isin(kind(x, z), (*HARD, 20, 255)), np.nan, hit(x, z))
        row = dict(id=b['id'], part=0, area=area, kind='bank', built=False, length=round(g.length, 1), notes=[])
        if b.get('stones'):
            S = T.get(0, q.centroid.coords[0])
            row['stones'] = stones.row(S, b['line'], ground, b['stones'], 1, rng) if b.get('row') else stones.bed(S, q, ground, rng, (.35, b['stones']), 1.7)
        add = stones.bank(q, ground, rng, b.get('plants', 'shrubs'), b.get('apart', .95), soft)
        plants += add
        row.update(plants=len(add), built=len(add)+row.get('stones', 0) > 0, face=np.round(b['line'], 2).tolist())
        if not row['built']:
            row['why'] = 'only paving or no ground of the model in the strip'
        log.append(row)
    return log, plants


def tiers(P, G):
    """level of the lowest ground before rows of seat steps"""
    for w in P:
        if w.get('kind') == 'tiers' and w['tier'] == 0:
            F = Frame(w['line'], w['side'])
            hit = G.patch(F.g.buffer(4).bounds)[0]
            p = np.array([F.plan(v, -.6) for v in np.linspace(0, F.length, 30)])
            y = float(np.nanmedian(hit(p[:, 0], p[:, 1])))
            for o in P:
                if o['id'] == w['id']:
                    o['base'] = y


def write(T, letter, work):
    out = []
    count = {}
    for (tier, i, j), S in sorted(T.t.items()):
        if not S.m:
            continue
        k = count[tier] = count.get(tier, -1)+1
        name = f'w{tier}_{letter}_{k}'
        p, c, n, f = S.arrays()
        p.tofile(work/f'{name}.p.f32'), c.tofile(work/f'{name}.c.u8'), n.tofile(work/f'{name}.n.i8'), f.tofile(work/f'{name}.i.u32')
        lo, hi = p.min(0), p.max(0)
        out.append(dict(name=name, key=[tier, 920+'ABCDEFGH'.index(letter), k], box=[int(np.floor(lo[0])), int(np.floor(lo[2])), int(np.ceil(hi[0])), int(np.ceil(hi[2]))], span=float(hi[1]-lo[1]), corners=len(p), triangles=len(f)))
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument('area'), a.add_argument('work'), a.add_argument('public', nargs='?'), a.add_argument('overlay', nargs='?')
    a.add_argument('--ids'), a.add_argument('--prep', action='store_true'), a.add_argument('--no-old', action='store_true')
    o = a.parse_args()
    if o.area == 'ground':
        P = pieces()
        r = strips(P)
        Path(o.work).write_text('[\n'+',\n'.join(json.dumps(q) for q in r)+'\n]\n')
        print(len(r), 'polygons for', len({q['id'].split(' ')[0] for q in r}), 'walls')
        for w in P:
            for m in w.get('notes', []):
                print(w['id'], w['part'], m)
        return
    work, ids = Path(o.work), set(o.ids.split(',') if o.ids else LOCAL.get('only') or ()) or None
    P = [w for w in pieces() if w['area'] == o.area and (ids is None or w['id'] in ids)]
    G, T = Ground(work), Tiles()
    if o.prep:
        prep(G, P)
    tiers(P, G)
    box = sh.union_all([sh.LineString(w['line']) for w in P]).bounds
    old = None if o.no_old else Near(o.public, box)
    log, plants, push, laid = build(P, G, T, old)
    if ids is None:
        spec = json.loads(SPEC.read_text(encoding='utf8'))
        for r in measured():                               # records that are a part of another wall
            q = spec.get(r['id'], {}).get('of')
            if q and r['area'] == o.area and r['use'].startswith('build'):
                whole = next((e for e in log if e['id'] == q and e['built']), None)
                log.append(dict(id=r['id'], part=0, area=o.area, kind='part', length=0, built=whole is not None, notes=[f'part of {q}'], why=None if whole else f'part of {q}, which is not built', face=whole and whole['face']))
        more = banks(T, G, o.area)
        log += more[0]
        plants += more[1]
    tiles = write(T, o.area, work)
    G.y.astype('<f4').tofile(work/'y.f32')
    G.save_sods(work)
    np.zeros(3*len(G.y), 'i1').tofile(work/'ns.i8')
    np.zeros(len(G.y), 'u1').tofile(work/'flat.u8')
    np.array(LAID, '<f4').reshape(-1, 3, 3).tofile(work/'laid-walls.f32')
    (work/'stands-walls.json').write_text(json.dumps([g.wkb_hex for g in old.out] if old is not None else []))
    n = old.save(o.overlay) if old is not None else 0
    clean_ = lambda v: np.asarray(v).tolist()
    (work/'new.json').write_text(json.dumps(dict(tiles=tiles, plants=plants), default=clean_))
    (work/'walk.json').write_text(json.dumps(dict(lines=[], walls=push), default=clean_))
    (work/'log.json').write_text(json.dumps(log, indent=1, default=clean_))
    for r in log:
        if not r['built'] or r['notes']:
            print(r['id'], r['part'], 'built' if r['built'] else 'NOT BUILT: '+r.get('why', '?'), *r['notes'], sep=' | ')
    print(sum(r['built'] for r in log), 'of', len(log), 'pieces;', sum(t['triangles'] for t in tiles), 'triangles in', len(tiles), 'files; plants', len(plants), '; old files changed', n, '; laid behind walls (m2)', laid)


if __name__ == '__main__':
    main()
