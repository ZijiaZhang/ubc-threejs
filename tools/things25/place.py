"""Puts the things of list.json where the 2025 photo has them.

    python place.py <public in> <overlay out> [--main] [--base <complete public>] [--work <folder>] [--live <folder>]

<public in> may hold changed files only (several folders as "a;b;c", the first that has a file wins); what it lacks comes from --base (default: "present" in
tools/ground25/local.json). Nothing there is written. The overlay gets the changed object files, new
ones (columns 950 to 979 of props/index.json), rows for lamps and for the plants of planters, the walking
barriers of what went away and the index files; <overlay out>/../things25.json says what stands where and what was left out and why.
Every height comes from <public in>. --main: only things along the main walks. --work: keeps the
triangles read from <public in> for the next run with the same input. --live: what visitors have now, public/ with the
lamps, their shadow layers and the barriers, and its things25.json; things that did not change since then keep
the layers and barriers that were made for them later.
New things: meshes of kinds.py. Things of the model move as they are, with the share of baked light of
their corners. A new lamp may take the row of the one in whose place it
stands, and the street names that hung there. Things that go sink into the ground, 6 m or their own height and a metre more: the numbers of corners stay, and without
their line in list.json they are back."""
import argparse
import collections
import time

import kinds
from site25 import *

DOWN = 6.                                  # at least so far hidden things go down
SINK = .025                                # so far a level thing may sit in rising ground
NUDGE = [(0., 0.)]+[(r*math.cos(a), r*math.sin(a)) for r in (.1, .18, .25) for a in np.arange(8)*math.pi/4]
BLOCK, COLUMN = (256., 128., 128.), 950        # squares for the three distances
FRONT = ('bench', 'guide post or board', 'bus shelter', 'seating group', 'post box', 'bin', 'emergency phone', 'bus stop')
ALONG = ('bench', 'bike rack', 'picnic table', 'planter', 'bin', 'bus stop', 'post box', 'emergency phone', 'hydrant')
EDGE = 'an edge, steps or a steep slope there'
t0 = time.time()


def log(*a):
    print(f'{time.time()-t0:6.1f}', *a, flush=True)


class Places:
    """what stands already, and whether a new outline fits"""

    def __init__(self, W):
        self.W, self.poly, self.box, self.name = W, [], [], []
        self.doors, self.stones = sh.STRtree(doors()), set()

    def add(self, name, poly, y0, y1):
        self.poly.append(poly), self.box.append((*poly.bounds, y0, y1)), self.name.append(name)

    def local(self, poly):
        b = poly.bounds
        return self.W.near.t[self.W.near.box(b[0]-.4, b[1]-.4, b[2]+.4, b[3]+.4)]

    def clash(self, cls, poly, y0, y1, tri, parts=None, tree=False, road=False):
        """reason why the outline does not fit; parts: (outline, ground, top) of parts on their own ground;
        tree: may stand round a tree; road: may stand on a road"""
        W, p = self.W, thin(poly)
        b = p.bounds
        for q, (a0, c0, a1, c1, u, v), n in zip(self.poly, self.box, self.name):
            if a0 < b[2] and a1 > b[0] and c0 < b[3] and c1 > b[1] and u < y1 and v > y0 and q.intersects(p):
                if cls == 'big stones' and n in self.stones and q.intersection(p).area < .35*min(p.area, q.area):
                    continue                                    # boulders lean on each other
                return 'stands in '+n
        d = np.hypot(W.trunk[:, 0]-p.centroid.x, W.trunk[:, 2]-p.centroid.y)
        for k in np.flatnonzero(d < 1.+max(b[2]-b[0], b[3]-b[1])) if not tree else []:
            if abs(W.trunk[k, 1]-y0) < 2.5 and p.distance(sh.Point(W.trunk[k, 0], W.trunk[k, 2])) < .3:
                return 'a tree of the model stands there'
        c = p.representative_point()
        a = np.arange(8)*np.pi/4
        h = W.roofs.down(np.r_[c.x, c.x+2.5*np.cos(a)], np.r_[c.y, c.y+2.5*np.sin(a)], 400.)[1]
        if (np.nan_to_num(h, nan=-99.) > y0+2.5).all():
            return 'under a roof of the model: the photo shows it on top'
        if cls != 'bollards' and len(self.doors.query(p, 'intersects')):
            return 'in the way of a door'
        if len(W.outline.query(c, 'intersects')) and not W.covered(c.x, c.y, y0):
            h = W.roofs.down([c.x], [c.y], 400.)[1][0]
            if np.isfinite(h) and h > y0+.3:
                return 'inside a building of the model'
        k = W.surface([c.x], [c.y])[1][0]
        if k in WATER:
            return 'in the water'
        if cls != 'bollards' and not road and k in ROAD and len(W.road.query(c, 'intersects')):
            r = sh.union_all(W.road.geometries[W.road.query(c.buffer(3.), 'intersects')])
            if r.boundary.distance(c) > 1.3 and (W.surface(c.x+np.cos(a)*1.3, c.y+np.sin(a)*1.3)[1] == k).sum() >= 7:
                return 'on a lane of a road'
        lo, hi = tri.min(1), tri.max(1)
        for q, y0, y1 in parts or [(poly, y0, y1)]:
            q = thin(q)
            b = q.bounds
            t = tri[(hi[:, 1] > y0+.13) & (lo[:, 1] < y1) & (lo[:, 0] < b[2]) & (hi[:, 0] > b[0]) & (lo[:, 2] < b[3]) & (hi[:, 2] > b[1])]
            if any(s is not None and s.intersects(q) for s in cut(t, y0+.13, y1)):
                return 'something of the model stands there'

    def beside(self, poly, y0, r=.35):
        """something as high as a post close by"""
        q = poly.buffer(r)
        t = self.local(q)
        t = t[(t[:, :, 1].max(1) > y0+.45) & (t[:, :, 1].min(1) < y0+.7)]
        return any(s is not None and s.intersects(q) for s in cut(t, y0+.45, y0+.7))


def thin(p):
    q = p.buffer(-.02)
    return p if q.is_empty else q


def split(p, i, part, base):
    """outline, highest ground and top of every part"""
    out = []
    for k in np.unique(part[i[:, 0]]):
        t = i[part[i[:, 0]] == k]
        q = p[np.unique(t)]
        y = float(base[part == k].max())
        out.append((outline(p, t, y+2., np.ptp(q[:, [0, 2]], axis=0).max() > 1.6), y, min(float(q[:, 1].max()), y+2.2)))
    return out


def outline(p, i, low, big):
    """outline on the map of what is below `low`"""
    f = i[(p[i][:, :, 1] < low).any(1)]
    if not len(f):
        return convex(p[:, [0, 2]]).buffer(.01)
    if not big:
        return convex(p[np.unique(f)][:, [0, 2]]).buffer(.01)
    q = p[f][:, :, [0, 2]]
    q = q[np.unique(np.rint(np.sort(q.reshape(len(q), 6), 1)*200), axis=0, return_index=True)[1]]
    return sh.union_all(sh.buffer(sh.convex_hull(sh.multipoints(q.reshape(-1, 2), indices=np.repeat(np.arange(len(q)), 3))), .012, quad_segs=1))


def shift(o, d):
    return sh.transform(o, lambda a: a+d)


def clusters(p, i, gap=.06):
    """number of the free-standing part of every corner (parts whose boxes touch belong together)"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    same = np.unique(np.rint(p*4096).astype('i8'), axis=0, return_inverse=True)[1].ravel()
    m = same.max()+1
    a, b = same[i[:, [0, 1]]].ravel(), same[i[:, [1, 2]]].ravel()
    k = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (m, m)), False)[1][same]
    while True:
        c = k.max()+1
        lo, hi = np.full((c, 2), np.inf), np.full((c, 2), -np.inf)
        np.minimum.at(lo, k, p[:, [0, 2]]), np.maximum.at(hi, k, p[:, [0, 2]])
        t = sh.STRtree(sh.box(lo[:, 0]-gap/2, lo[:, 1]-gap/2, hi[:, 0]+gap/2, hi[:, 1]+gap/2))
        a, b = t.query(t.geometries, 'intersects')
        j = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (c, c)), False)[1]
        if j.max()+1 == c:
            return k
        k = j[k]


def reach(p, base, G):
    """feet over falling ground go down to it: corners near the foot follow, the rest stays"""
    l = p[:, 1]-base
    m = np.flatnonzero(l < .15)
    d = np.maximum(0, base[m]+np.minimum(l[m], 0)-(G(p[m, 0], p[m, 2])-.003))
    d[d < .0045] = 0
    p[m, 1] -= d*np.clip((.15-l[m])/.12, 0, 1)
    return float(d.max(initial=0))


class Floor:
    """the ground a thing stands on: the ground, paving on it, or a terrace"""

    def __init__(self, W, x, z, r, single):
        self.W, self.y = W, W.deck(x, z, r) if single else None

    def __call__(self, x, z):
        y = self.W.surface(x, z)[0]
        if self.y is None:
            return y
        h = self.W.f.down(np.atleast_1d(x), np.atleast_1d(z), self.y+.1)[1]
        return np.where(np.abs(h-self.y) < .12, h, y)


def stand(t, x, z, angle, W):
    """one thing on its ground: dict of kinds.place with base (level of the ground per corner), or a reason"""
    size = np.ptp(t['vertices'][:, [0, 2]], axis=0).max()
    line, at = np.unique(t['line'], axis=0, return_inverse=True)
    at = at.ravel()
    sweep = len(line) > 2*len(t['at'])
    G = Floor(W, x, z, min(size/2, 1.5), len(line) == 1)
    w = turned(line, angle)+[x, z]
    g = G(w[:, 0], w[:, 1])
    low = t['vertices'][:, 1] < .05
    foot = t['vertices'][low][:, [0, 2]]
    v = turned(foot, angle)+[x, z]
    y = G(v[:, 0], v[:, 1])
    if not np.isfinite(g).all() or not np.isfinite(y).all():
        return 'no ground there'
    up, down, wide = np.full(len(line), -np.inf), np.full(len(line), np.inf), np.zeros(len(line))
    np.maximum.at(up, at[low], y), np.minimum.at(down, at[low], y)
    np.maximum.at(wide, at[low], np.hypot(*(foot-t['line'][low]).T))
    up, down = np.where(np.isfinite(up), up, g), np.where(np.isfinite(down), down, g)
    if sweep:
        d = np.hypot(*(w[:, None]-w[None]).transpose(2, 0, 1))
        if not t['even'] and ((np.abs(g[:, None]-g[None])[(d > 0) & (d < .9)] > .22).any() or (up-down).max() > .3):
            return EDGE
        far = t['even'] or 1.1                                  # an even thing passes over hollows
        s = np.where(d < 3.2*far, np.exp(-(d/far)**2), 0)
        g = (s@(np.maximum(g, up-SINK) if t['even'] else g))/s.sum(1)
    elif (up-down > (.12+.4*wide if t['cls'] == 'big stones' else np.maximum(.075, .06+.14*wide))).any():
        return EDGE
    base = g if t['even'] else np.maximum(g, up-SINK)
    tree = sh.STRtree(sh.points(w))
    out = kinds.place(t, x, z, lambda a, b: base[tree.nearest(sh.points(a, b))], angle)
    out['base'], out['slope'] = np.rint(base*8192)[at]/8192, 0.
    p = out['vertices']
    if t['cls'] == 'big stones':                              # leans half with the slope
        r = max(size, .6)
        q = np.array([[-.5, 0], [.5, 0], [0, -.5], [0, .5]])*r
        h = G(x+q[:, 0], z+q[:, 1])
        s = np.clip(np.nan_to_num([h[1]-h[0], h[3]-h[2]])/r*.5, -.14, .14)
        rise = (p[:, [0, 2]]-[x, z])@s
        p[:, 1] += rise
        out['base'] = out['base']+rise
        out['slope'] = float(np.hypot(*s))
    out['down'] = reach(p, out['base'], G)
    p[:] = np.rint(p*8192)/8192
    return out


class Sides:
    """which way a thing looks where nothing says so"""

    def __init__(self, W, places):
        self.W = W
        rings = [np.array(r, 'f8') for k in ('paths', 'roads') for r in places[k] if len(r) > 2]+[np.array(r+r[:1], 'f8') for b in places['buildings'] for r in b['polygons'] if len(r) > 2]
        s = np.concatenate([np.stack([r[:-1], r[1:]], 1) for r in rings])
        self.s = s[np.hypot(*(s[:, 1]-s[:, 0]).T) > 1.2]
        self.tree = sh.STRtree(sh.linestrings(self.s))

    def along(self, x, z):
        """direction of the next edge of a path or building"""
        a, b = self.s[self.tree.nearest(sh.Point(x, z))]
        return math.degrees(math.atan2(-(b-a)[1], (b-a)[0])) % 180

    def score(self, x, z, a, kinds_, far):
        a, d = math.radians(a), np.array(far)
        X, Z = x+d*math.cos(a), z-d*math.sin(a)
        k = self.W.surface(X, Z)[1]
        h, y = self.W.roofs.down(X, Z, 400.)[1], self.W.g.down(X, Z, 400.)[1]
        return float(np.isin(k, kinds_).sum()-2*(np.nan_to_num(h, nan=-99.) > np.nan_to_num(y)+1.).sum())

    def angle(self, r, seed):
        a, cls, kind = r['angle'], r['cls'], r['kind']
        if kinds.heading(kind):
            return kinds.turn(kind, a)
        if cls == 'street lamp':
            if a is not None and 'double' in kind:
                return a
            head = kinds.points(kind)
            if len(head) == 1:                                  # the place of the lamp head
                return math.degrees(math.atan2(r['z']-head[0][1], head[0][0]-r['x'])) % 360
            test = [a, a+180] if a is not None else np.arange(0, 360, 30)
            k = ROAD if 'road' in kind or 'tall' in kind else HARD
            return float(max(test, key=lambda q: (self.score(r['x'], r['z'], q, k, (1, 2, 3.5, 5, 7)), -q)))
        if a is None:
            a = self.along(r['x'], r['z']) if cls in ALONG else float(np.random.default_rng(seed).uniform(0, 180))
        if cls in FRONT:
            k = ROAD if cls in ('bus shelter', 'bus stop') else HARD
            f = [self.score(r['x'], r['z'], q-90, k, (.9, 1.6, 2.6, 4.)) for q in (a, a+180)]
            a += 180*(f[1] > f[0])
        return a % 360


class Moves:
    """corners of the model that move or go"""

    def __init__(self, S):
        self.S, self.T, self.mask = S, {}, {}

    def pick(self, r):
        out = {}
        for path, q in r['corners'].items():
            if path not in self.T:
                f = self.S.load(path)
                self.T[path] = dict(file=f, t=codec.Tile(f.raw), p=None, n=None, hidden=None)
            if self.T[path]['t'].n != r['of'][path]:
                return None
            out[path] = np.concatenate([np.arange(s, s+n) for s, n in zip(q[::2], q[1::2])])
        for path, i in out.items():
            self.mask.setdefault(path, np.zeros(self.T[path]['t'].n, bool))[i] = True
        return out

    def hide(self, c, down=DOWN):
        for path, i in c.items():
            t = self.T[path]
            t['p'] = t['t'].xyz.copy() if t['p'] is None else t['p']
            t['hidden'] = np.zeros(t['t'].n, bool) if t['hidden'] is None else t['hidden']
            t['p'][i, 1] -= down
            t['hidden'][i] = True

    def carry(self, c, d):
        for path, i in c.items():
            t = self.T[path]
            t['p'][i] = np.rint((t['t'].xyz[i]+d)*8192)/8192
            t['hidden'][i] = False

    def mesh(self, c):
        T = self.T
        p, n, ink = (np.concatenate([getattr(T[f]['t'], k)[i] for f, i in c.items()]) for k in ('xyz', 'ns', 'rgba'))
        tri, level, m = [], [], 0
        for f, i in c.items():
            no = np.full(T[f]['t'].n, -1)
            no[i] = np.arange(len(i))+m
            q = no[T[f]['t'].index]
            q = q[(q >= 0).all(1)]
            tri.append(q), level.append(np.full(len(q), int(Path(f).name[0])))
            m += len(i)
        return p, n, ink, np.concatenate(tri), np.concatenate(level)

    def set(self, c, p, n):
        m = 0
        for f, i in c.items():
            t = self.T[f]
            t['p'] = t['t'].xyz.copy() if t['p'] is None else t['p']
            t['n'] = t['t'].ns.copy() if t['n'] is None else t['n']
            t['p'][i], t['n'][i] = p[m:m+len(i)], n[m:m+len(i)]
            m += len(i)


class Old:
    """one thing of the model on its way to another place"""

    def __init__(self, r, mesh, W, P):
        self.r, self.W, self.P = r, W, P
        self.p, self.n, self.ink, self.tri, self.level = mesh
        p, self.at, self.size = self.p, np.array(r['at']), r['size'][0]
        self.part = clusters(p, self.tri) if self.size > 3.2 else np.zeros(len(p), int)
        k = range(self.part.max()+1)
        self.mid = np.array([(p[self.part == j].min(0)+p[self.part == j].max(0))[[0, 2]]/2 for j in k]) if len(k) > 1 else self.at[None]
        foot = np.array([p[self.part == j, 1].min() for j in k])
        was = W.surface(self.mid[:, 0], self.mid[:, 1])[0]
        self.was = np.where(np.isfinite(was) & (foot <= was+.004), was, foot)      # what floated stands now
        self.l = p[:, 1]-self.was[self.part]

    def here(self):
        return outline(self.p, self.tri, self.was.max()+2., self.size > 1.6), float(self.was.min()), float(self.p[:, 1].max())

    def lay(self, to, turn):
        why = first = shape = None
        for d in NUDGE:
            c = np.array(to)+d
            q = self.p.copy()
            q[:, [0, 2]] = turned(self.p[:, [0, 2]]-self.at, turn)+c
            m = turned(self.mid-self.at, turn)+c
            G = Floor(self.W, *c, min(self.size/2, 1.5), len(m) == 1)
            g = G(m[:, 0], m[:, 1])
            low = np.flatnonzero((self.l < .05) & (self.l > -.06))
            y = G(q[low, 0], q[low, 2])
            up, down = g.copy(), g.copy()
            np.maximum.at(up, self.part[low], y), np.minimum.at(down, self.part[low], y)
            if not np.isfinite(g).all() or not np.isfinite(y).all():
                why = 'no ground there'
            elif (up-down).max() > .07+.13*min(self.size, 4.):
                why = EDGE
            else:
                b = np.maximum(g, up-SINK)
                q[:, 1] = self.l+b[self.part]
                shape = shape or (c, outline(q, self.tri, b.max()+2., self.size > 1.6), split(q, self.tri, self.part, b[self.part]) if len(m) > 1 else None, b.max())
                o, up = shift(shape[1], c-shape[0]), float(b.max()-shape[3])
                y0, y1 = float(b.min()), min(float(q[:, 1].max()), float(b.max())+2.2)
                why = self.P.clash(self.r['cls'], o, y0, y1, self.P.local(o), shape[2] and [(shift(e, c-shape[0]), u+up, v+up) for e, u, v in shape[2]], road=self.r.get('road'))
                if why is None:
                    dn = reach(q, b[self.part], G)
                    return dict(p=np.rint(q*8192)/8192, n=np.rint(turned(self.n/127., turn)*127).astype('i1') if turn else self.n, base=b, o=o, y0=y0, y1=y1, at=c, d=d, down=dn)
            first = first or why
        return first


def main():
    a = argparse.ArgumentParser()
    a.add_argument('public'), a.add_argument('out')
    a.add_argument('--main', action='store_true'), a.add_argument('--base'), a.add_argument('--work'), a.add_argument('--live')
    a = a.parse_args()
    S = Site(a.public, a.base or json.loads((TOOL/'local.json').read_text(encoding='utf8'))['present'])
    L = json.loads((HERE/'list.json').read_text(encoding='utf8'))
    if a.main:
        L = {k: [r for r in v if r.get('walk')] if k in ('add', 'move', 'hide') else v for k, v in L.items()}
    note, left, M = [], [], Moves(S)

    def leave(r, x, z, why):
        left.append(dict(id=r['id'], cls=r['cls'], kind=r.get('kind'), x=x, z=z, walk=r.get('walk'), sure=r.get('sure'), why=why))

    def said(r, q, what, want, **k):
        b = q['base']
        note.append(dict(id=r['id'], what=what, cls=r['cls'], x=round(float(q['at'][0]), 3), z=round(float(q['at'][1]), 3), want=want, nudge=round(math.hypot(*q['d']), 2),
                         base=[round(float(np.min(b)), 3), round(float(np.max(b)), 3)], down=round(q['down'], 3), walk=r['walk'], **{q: r[q] for q in ('road', 'look') if r.get(q)}, **k))
    ready = dict(move=[], hide=[])
    for k in ready:
        for r in L[k]:
            c = M.pick(r)
            if c is None:
                leave(r, *(r['at'] if k == 'move' else (r['x'], r['z'])), 'the object file has other corners now, make the list again')
            else:
                ready[k].append((r, c))
                if 'carry' in r:
                    M.pick(dict(r, corners=r['carry']))
    A, before = Area(), []
    for r in L['hide']:
        A.add(r['x'], r['z'], 6.)
    for r in L['add']:
        A.add(r['x'], r['z'], (r['length'] or 2.)/2+3.5)
    for r in L['move']:
        for x, z in [r['at'], r['to']]+[c['to'] for c in r.get('copies', [])]:
            A.add(x, z, r['size'][0]/2+3.5)
    W = World(S, A, M.mask, a.work, log)
    P, side = Places(W), Sides(W, S.json('places.json'))
    log('read')
    new, lamps, moved_lamps, copies, plants, stands, instead = [], [], {}, [], [], {}, {}
    for r, c in ready['move']:
        t = Old(r, M.mesh(c), W, P)
        q = t.lay(r['to'], r['turn'])
        if isinstance(q, str):
            leave(r, *r['to'], q+' (the thing of the model stays where it was)')
            P.add(r['id'], *t.here())
            continue
        P.add(r['id'], q['o'], q['y0'], q['y1'])
        before.append(t.here()[:2])
        M.set(c, q['p'], q['n'])
        said(r, q, 'move', r['to'], was=r['at'], turn=r['turn'])
        if 'lamp' in r:
            moved_lamps[r['lamp']] = q['at']-t.at, float(q['base'][0]-t.was[0])
        copies += [(dict(r, id=r['id']+'bcd'[n]), t, k) for n, k in enumerate(r.get('copies', []))]
    for r, t, k in copies:
        q = t.lay(k['to'], k['turn'])
        if isinstance(q, str):
            leave(r, *k['to'], q)
            continue
        P.add(r['id'], q['o'], q['y0'], q['y1'])
        new.append(dict(id=r['id'], cls=r['cls'], variant=0, vertices=q['p'], normals=q['n'], colours=t.ink, indices=t.tri, levels=t.level))
        said(r, q, 'add', k['to'], kind='second bench of a pair, as the first' if r['cls'] == 'bench' else 'as the first')
    log('moved', len(ready['move'])-len(left), 'of', len(L['move']))

    for r in L['add']:
        seed, why, d = int(r['id'][1:]), kinds.why(r['cls'], r['kind']), (0., 0.)
        if why:
            leave(r, r['x'], r['z'], why)
            continue
        W.upper = 'note' in r
        turn = r['facing'] if 'facing' in r else side.angle(r, seed)
        path, posts = r.get('path'), kinds.told(r['kind'], r['count'], r['x'], r['z'], turn, r.get('look'))
        if path and r['cls'] == 'bike rack':                    # hoops along a bent row
            line = sh.LineString(path)
            path, posts = None, [line.interpolate(k, normalized=True).coords[0] for k in np.linspace(0, 1, r['count'])]
            posts = turned(np.array(posts)-[r['x'], r['z']], -turn).tolist()
        if path:                                                # one line, or the parts of a line
            path = [turned(np.array(q)-[r['x'], r['z']], -turn).tolist() for q in (path if np.ndim(path[0]) > 1 else [path])]
            path = path if len(path) > 1 else path[0]
        t = kinds.make(r['cls'], r['kind'], r['length'], r['width'], r['count'], seed, posts=posts, path=path, look=r.get('look'))
        t['cls'] = r['cls']
        big = np.ptp(t['vertices'][:, [0, 2]], axis=0).max() > 3.2
        first = tri = shape = None
        for d in NUDGE:
            x, z = r['x']+d[0], r['z']+d[1]
            q = stand(t, x, z, turn, W)
            if isinstance(q, str):
                why = q
            else:
                b = q['base']
                shape = shape or (np.array([x, z]), outline(q['vertices'], q['indices'], b.max()+2., True) if big else sh.union_all([sh.Polygon(turned(f, turn)+[x, z]) for f in t['footprints']]),
                                  split(q['vertices'], q['indices'], t['piece'], b) if big or len(t['at']) > 1 else None, b.max())
                o, up = shift(shape[1], np.array([x, z])-shape[0]), float(b.max()-shape[3])
                y0, y1 = float(b.min()), min(float(q['vertices'][:, 1].max()), float(b.max())+2.2)
                tri = P.local(o.buffer(.3)) if tri is None else tri
                why = P.clash(r['cls'], o, y0, y1, tri, shape[2] and [(shift(e, np.array([x, z])-shape[0]), u+up, v+up) for e, u, v in shape[2]], 'tree' in r['kind'], r.get('road'))
                if why is None and r['cls'] == 'bollards' and P.beside(o, y0):
                    why = 'a post of the model stands beside it already'
            first = first or why
            if why is None:
                break
        if why:
            leave(r, r['x'], r['z'], first)
            continue
        P.add(r['id'], o, y0, y1)
        if r['cls'] == 'big stones':
            P.stones.add(r['id'])
        new.append(dict(id=r['id'], cls=r['cls'], variant=t['variant'], **{k: q[k] for k in ('vertices', 'normals', 'colours', 'indices', 'levels')}))
        plants += q['plants']
        lamps += [(r['id'], [x1, y, z1, round(y-float(b.min()), 3), rad, kind]) for x1, y, z1, rad, kind in q['lamps']]
        stands[r['id']] = np.array([x, float(b.max()), z])
        said(r, dict(q, at=(x, z), d=d), 'add', [r['x'], r['z']], kind=r['kind'], angle=round(turn % 360, 1), slope=round(q['slope'], 3))
    W.upper, placed = False, {n['id'] for n in note}
    for r, c in ready['hide']:
        if r.get('when') and r['when'] not in placed:
            leave(r, r['x'], r['z'], f"stays, because {r['when']} could not be put in its place")
            continue
        p, _, _, tri, _ = M.mesh(c)
        g = float(W.surface(r['x'], r['z'])[0][0])
        before.append((outline(p, tri, p[:, 1].min()+2., True), g, r['id']))
        M.hide(c, max(DOWN, math.ceil(p[:, 1].max()-g+1)))         # lamps and flagpoles are higher than 6 m
        if 'lamp' in r:
            instead[r['lamp']] = r['when']
        if 'carry' in r:                                        # the street names go along to the new post
            M.carry(M.pick(dict(r, corners=r['carry'])), stands[r['when']]-[r['x'], g-r['up'], r['z']])
        note.append(dict(id=r['id'], what='hide', cls=r['cls'], x=r['x'], z=r['z'], walk=r['walk'], corners=int(sum(map(len, c.values())))))
    log('new', len(new), 'left out', len(left))
    live = a.live and Live(Path(a.live), S)
    Out(S, Path(a.out), M.T, W, P, live).all(new, lamps, moved_lamps, instead, plants, before, note, left, a.main)


class Live:
    """what visitors have now, made by an earlier run and by the tools that came after it"""

    def __init__(self, folder, S):
        self.S = Site(folder/'public', *S.layers)
        self.placed = {n['id']: n for n in json.loads((folder/'things25.json').read_text(encoding='utf8'))['placed']}

    def changed(self, note):
        """outlines and ground of what stood there and went away or looks otherwise now, and the numbers of what goes only now"""
        key, now = (lambda n: json.dumps({k: v for k, v in n.items() if k not in ('files', 'down')}, sort_keys=True)), {n['id']: n for n in note}
        out, tile = [], {}
        for k, n in self.placed.items():
            if n['what'] == 'hide' or k in now and key(now[k]) == key(n):
                continue
            if n['what'] == 'move':                             # its corners are no longer in the list; so far these were posts only
                out.append((sh.Point(n['x'], n['z']).buffer(.15), n['base'][0]))
                continue
            p, tri, m = [], [], 0
            for path, (s, e) in n['files'].items():
                t = tile[path] = tile.get(path) or codec.Tile(self.S.load(path).raw)
                f = t.index[(t.index[:, 0] >= s) & (t.index[:, 0] < s+e)]
                p.append(t.xyz[s:s+e]), tri.append(f-s+m)
                m += e
            p, tri = np.concatenate(p), np.concatenate(tri)
            out.append((outline(p, tri, n['base'][1]+2., True), n['base'][0]))
        return out, {k for k, n in now.items() if n['what'] == 'hide' and k not in self.placed}


class Out:
    def __init__(self, S, out, T, W, P, live=None):
        self.S, self.out, self.T, self.W, self.P, self.live, self.files = S, out, T, W, P, live, {}
        self.side = out.parent/'things25.json'

    def put(self, path, data):
        if not isinstance(data, bytes):
            data = json.dumps(data, separators=(',', ':'), ensure_ascii=False).encode()
        (self.out/path).parent.mkdir(parents=True, exist_ok=True)
        (self.out/path).write_bytes(data)
        self.files[path] = len(data)

    def all(self, new, lamps, moved_lamps, instead, plants, before, note, left, main_):
        if self.side.is_file():                                 # what the last run wrote
            for f in json.loads(self.side.read_text(encoding='utf8')).get('files', {}):
                (self.out/f).unlink(missing_ok=True)
        was, where, total = self.things(new)
        if lamps or moved_lamps:
            self.lamps(lamps, moved_lamps, instead)
        gone, add = self.plants(plants)
        if self.live:
            was_, gone_ = self.live.changed(note)
            before = was_+[q[:2] for q in before if q[2:] and q[2] in gone_]
        free = self.barriers([q[:2] for q in before])
        for n in note:
            if n['id'] in where:
                n['files'] = where[n['id']]
        count = collections.Counter((n['what'], n['cls']) for n in note)
        report = dict(main=main_, triangles=dict(zip(('far', 'fittings', 'fine'), total[:, 1].tolist())), new_files=int(total[:, 0].sum()), new_bytes=int(total[:, 2].sum()), changed_files_bytes=was,
                      lamps=len(lamps), lamps_moved=len(moved_lamps), plants_added=add, plants_gone=gone, barrier_cells_opened=free,
                      counts={f'{k[0]} {k[1]}': v for k, v in sorted(count.items())}, left_out=len(left), why=dict(collections.Counter(re.sub(r'(?<=stands in )\w+', 'another', q['why']) for q in left).most_common()))
        self.side.parent.mkdir(parents=True, exist_ok=True)
        line = lambda v: '[\n'+',\n'.join(json.dumps(q, ensure_ascii=False) for q in v)+'\n]'
        self.side.write_text(f'{{"report":{json.dumps(report)},\n"files":{json.dumps(self.files)},\n"placed":{line(note)},\n"left":{line(left)}}}\n', encoding='utf8')
        log('done')
        print(json.dumps(report, indent=1))

    def things(self, new):
        S = self.S
        rows, cells, spans = S.json('props/index.json'), S.json('props/cells/index.json'), S.json('props/cells/heights.json')
        if any(COLUMN <= r[1] < COLUMN+30 for r in rows):
            raise SystemExit('columns 950 to 979 are taken: is this a folder that place.py wrote?')
        was = [0, 0]
        for f in S.tiles():
            t = self.T.get(f['path'])
            if t is None or t['p'] is None:
                continue
            data = gzip.compress(moved(t['t'], t['p'], t['n']), 9, mtime=0)
            self.put(f['path'], data)
            was[0] += len(t['file'].bytes)
            was[1] += len(data)
            p = t['p'] if t['hidden'] is None or t['hidden'].all() else t['p'][~t['hidden']]
            lo, hi = np.floor(p.min(0)).astype(int).tolist(), np.ceil(p.max(0)).astype(int).tolist()
            r = rows[f['row']]
            for b in [r[3:7]] if f['n'] is None else [cells[f['key']][f['n']], r[3:7]]:
                b[:4] = [min(b[0], lo[0]), min(b[1], lo[2]), max(b[2], hi[0]), max(b[3], hi[2])]
            r[3:7] = b[:4]
            if f['n'] is None:
                r[8] = len(data)
            else:
                cells[f['key']][f['n']][4] = len(data)
            if f['span'] is not None:
                spans[f['span']] = max(spans[f['span']], math.ceil(np.ptp(p[:, 1])))
        # one file for each square and each of the page's three distances
        heap = collections.defaultdict(list)
        for t in new:
            c = t['vertices'][:, [0, 2]].mean(0)
            for k in range(3):
                if (t['levels'] == k).any():
                    heap[k, COLUMN+int((c[0]+640)//BLOCK[k]), int((c[1]+1024)//BLOCK[k])].append(t)
        where, total = collections.defaultdict(dict), np.zeros((3, 3), int)
        for (k, i, j), q in sorted(heap.items()):
            if not COLUMN <= i < COLUMN+30:
                raise SystemExit('outside of the columns')
            p, n, c, f, m = [], [], [], [], 0
            for t in sorted(q, key=lambda t: (t['cls'], t['variant'], len(t['vertices']))):
                u, v = np.unique(t['indices'][t['levels'] == k], return_inverse=True)
                where[t['id']][f'props/{k}_{i}_{j}.bin'] = [m, len(u)]
                p.append(t['vertices'][u]), n.append(t['normals'][u]), c.append(t['colours'][u]), f.append(v.reshape(-1, 3)+m)
                m += len(u)
            p, n, c, f = map(np.concatenate, (p, n, c, f))
            data = packed(p, c, n, f)
            self.put(f'props/{k}_{i}_{j}.bin', data)
            lo, hi = np.floor(p.min(0)).astype(int).tolist(), np.ceil(p.max(0)).astype(int).tolist()
            rows.append([k, i, j, lo[0], lo[2], hi[0], hi[2], len(f), len(data)])
            if k < 2:
                spans.append(math.ceil(np.ptp(p[:, 1])))
            total[k] += [1, len(f), len(data)]
        self.put('props/index.json', rows), self.put('props/cells/index.json', cells), self.put('props/cells/heights.json', spans)
        return was, where, total

    def lamps(self, lamps, moved_lamps, instead):
        """rows and shadow layers of the lamps. Nothing is baked here: a new lamp gets an empty layer (nothing in
        the way of its light), a moved one keeps its own, and a row that visitors have already the layer it has there;
        tools/campus/lamp_depth.py makes them right. instead: {row of the model: the new lamp that takes it}"""
        L, f = self.S.json('finishes/street-lamps.json'), self.S.load('finishes/lamp-depth.bin')
        for i, (d, dy) in moved_lamps.items():
            L[i][:3] = [round(v+float(e), 3) for v, e in zip(L[i], (d[0], dy, d[1]))]
        size, layer = len(f.raw)//len(L), [f.raw[k:k+len(f.raw)//len(L)] for k in range(0, len(f.raw), len(f.raw)//len(L))]
        rest = list(lamps)
        for i, who in instead.items():
            q = next(q for q in rest if q[0] == who)
            rest.remove(q)
            L[i], layer[i] = q[1], b'\xff'*size
        L, layer = L+[q for _, q in rest], layer+[b'\xff'*size]*len(rest)
        if self.live:
            old, g = self.live.S.json('finishes/street-lamps.json'), self.live.S.load('finishes/lamp-depth.bin').raw
            at = {json.dumps(q): k*size for k, q in enumerate(old)}
            layer = [g[at[json.dumps(q)]:at[json.dumps(q)]+size] if json.dumps(q) in at else b for q, b in zip(L, layer)]
        self.put('finishes/street-lamps.json', L)
        if lamps or self.live:
            self.put('finishes/lamp-depth.bin', gzip.compress(b''.join(layer), 9, mtime=0))

    def plants(self, plants):
        """plants of the model where a solid thing comes go down; plants of the planters come"""
        S, solid, gone, add = self.S, sh.STRtree([q.buffer(.04) for q in self.P.poly]), 0, 0
        under = lambda p: np.isin(np.arange(len(p)), solid.query(sh.points(p[:, 0], p[:, 2]), 'intersects')[0])
        for c in S.json('trees/cells/index.json')['cells']:
            if c['kind'] == 'tree' or not len(solid.query(sh.box(c['x0'], c['z0'], c['x1'], c['z1']))):
                continue
            f = S.load(f"trees/cells/{c['name']}.bin")
            t = codec.Plants(f.raw)
            k = under(t.xyz)
            if k.any():
                raw = t.raised(np.where(k, -DOWN, 0.))
                self.put(f.path, gzip.compress(raw, 9, mtime=0) if f.zipped else raw)
                gone += int(k.sum())
        beds, by = S.json('beds/index.json'), collections.defaultdict(list)
        for q in plants:
            by[math.floor(q['x']/64)*64, math.floor(q['z']/64)*64].append(q)
            beds['models'][q['model']]['count'] += 1
        there = {c[0] for c in beds['cells']}
        for name, x0, z0 in list(beds['cells'])+[[f'c{x}_{z}', x, z] for x, z in sorted(by) if f'c{x}_{z}' not in there]:
            q, raw, k = by.get((x0, z0), []), b'', None
            if name not in there:
                beds['cells'].append([name, x0, z0])
            elif q or len(solid.query(sh.box(x0, z0, x0+64, z0+64))):
                t = codec.Beds(S.load(f'beds/{name}.bin').raw, x0, z0)
                k = under(t.xyz)
                raw = t.raised(np.where(k, -DOWN, 0.)) if k.any() else t.raw
                gone += int(k.sum())
            if q or k is not None and k.any():
                r = np.array([[p['model'], math.floor((p['x']-x0)*1024), round(p['y']*512), math.floor((p['z']-z0)*1024), math.floor(p['turn']*65536), *(round(s*16384) for s in p['size'])] for p in q], 'i8').reshape(-1, 8)
                self.put(f'beds/{name}.bin', gzip.compress(raw+r.astype('<u2').tobytes(), 9, mtime=0))
                add += len(q)
        if by:
            self.put('beds/index.json', beds)
        return gone, add

    def barriers(self, before):
        """barriers.bin (src/covered.js) also lists things that stood near buildings. Where one went away its
        cells open, if nothing else stands within 24 cm; the numbers of cells and levels stay"""
        f = (self.live.S if self.live else self.S).load('ground/barriers.bin')
        raw = bytearray(f.raw)
        n, total = struct.unpack_from('<2I', raw)
        i, j, low, m = np.frombuffer(f.raw, '<i2', 4*n, 8).reshape(4, n).astype(int)
        first = np.r_[0, np.cumsum(m)]
        tag, height = np.frombuffer(raw, 'u1', total, 8+8*n), np.frombuffer(f.raw, 'u1', total, 8+8*n+total)
        there = {(a, b): k for k, (a, b) in enumerate(zip(i.tolist(), j.tolist()))}
        now, change = sh.STRtree(self.P.poly), []
        for o, y in before:
            q = o.buffer(.34)
            b = q.bounds
            t = self.P.local(q)
            for u in range(math.floor(b[0]/1.6), math.floor(b[2]/1.6)+1):
                for v in range(math.floor(b[1]/1.6), math.floor(b[3]/1.6)+1):
                    k = there.get((u, v))
                    if k is None:
                        continue
                    e = np.arange(first[k], first[k+1])
                    c = np.c_[1.6*u+.2*(tag[e] & 7)+.1, 1.6*v+.2*(tag[e] >> 3 & 7)+.1]
                    level = .1*(low[k]+(tag[e] >> 7).astype(int)*256+height[e])
                    for s in np.flatnonzero((tag[e] & 64 == 0) & (np.abs(level-y) < .5) & sh.intersects_xy(q, c[:, 0], c[:, 1])):
                        body = sh.Point(c[s]).buffer(.24)
                        w = body.bounds
                        g = t[(t[:, :, 0].min(1) < w[2]) & (t[:, :, 0].max(1) > w[0]) & (t[:, :, 2].min(1) < w[3]) & (t[:, :, 2].max(1) > w[1]) & (t[:, :, 1].max(1) > level[s]+.36) & (t[:, :, 1].min(1) < level[s]+1.75)]
                        if not any(p is not None and p.intersects(body) for p in cut(g, level[s]+.36, level[s]+1.75)) and not len(now.query(body, 'intersects')):
                            change.append(e[s])
        if change:
            for e in set(change):
                raw[8+8*n+e] |= 64
            self.put('ground/barriers.bin', gzip.compress(bytes(raw), 9, mtime=0) if f.zipped else bytes(raw))
        return len(set(change))


if __name__ == '__main__':
    main()
