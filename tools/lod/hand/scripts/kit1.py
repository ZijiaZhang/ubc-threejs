"""Far versions of blocks of flats, by hand in Blender.

    node hand/make1.mjs CODE        runs hand/CODE/make.py twice, with the tool between

A script takes the near version apart into its pieces. Windows and balcony rails come out of it and are
built again from few faces: one plate in the colour of the frame, the panes on it, cut back to what one sees
of them, and a strip for a bar that crosses a pane. A window of three sashes needs 8 triangles so, the near
one has 200. A pane stands in for each window while tools/lod/buildings.mjs makes the walls, roofs and
balconies; the second run takes these panes out and puts the windows in.

All places are in the building's own metres as in "bounds" of index.json: x, y up, z.
"""
import json
import struct
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

UP = np.array([0., 1, 0])
STAND = 'glass 315f77'
CLASSES = ['plaster', 'glass', 'metal', 'roof', 'masonry', 'timber', 'granite', 'brick']


def load(path):
    """corners (T, 3, 3), normals, look per triangle and the names of the looks, exactly as in the file"""
    data = open(path, 'rb').read()
    size = struct.unpack_from('<I', data, 12)[0]
    j, start = json.loads(data[20:20+size]), 28+size
    kind = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}
    wide = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

    def read(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        assert not v.get('byteStride') or v['byteStride'] == wide[a['type']]*np.dtype(kind[a['componentType']]).itemsize
        x = np.frombuffer(data, kind[a['componentType']], a['count']*wide[a['type']], start+v.get('byteOffset', 0)+a.get('byteOffset', 0))
        return x.reshape(-1, wide[a['type']]) if wide[a['type']] > 1 else x
    P, N, M, names = [], [], [], [m['name'] for m in j['materials']]
    for m in j['meshes']:
        for p in m['primitives']:
            i = read(p['indices']).reshape(-1, 3).astype('i8')
            P.append(read(p['attributes']['POSITION'])[i].astype('f8'))
            N.append(read(p['attributes']['NORMAL'])[i].astype('f8'))
            M.append(np.full(len(i), p['material']))
    return np.concatenate(P), np.concatenate(N), np.concatenate(M), names


def pieces(P, M):
    """what hangs together and has one look: a number per triangle"""
    q = np.round(P.reshape(-1, 3)*1024).astype('i8')+[2**18, 2**15, 2**18]
    key = (((q[:, 0] << 19 | q[:, 2]) << 17 | q[:, 1]) << 8) | np.repeat(M, 3)
    v = np.unique(key, return_inverse=True)[1].reshape(-1, 3)
    at = np.arange(v.max()+1)
    while True:
        low = at[v].min(1)
        new = at.copy()
        np.minimum.at(new, v.ravel(), np.repeat(low, 3))
        new = new[new]
        if (new == at).all():
            break
        at = new
    return np.unique(at[v[:, 0]], return_inverse=True)[1]


def join(n, pairs):
    at = np.arange(n)

    def find(i):
        while at[i] != i:
            at[i] = at[at[i]]
            i = at[i]
        return i
    for a, b in pairs:
        a, b = find(a), find(b)
        if a != b:
            at[max(a, b)] = min(a, b)
    return np.array([find(i) for i in range(n)])


def snap(x, near=.012):
    """edges closer than this are one"""
    s = np.unique(x)
    group = np.r_[0, np.cumsum(np.diff(s) > near)]
    middle = np.bincount(group, s)/np.bincount(group)
    return middle, lambda y: group[np.searchsorted(s, y)]


def far(a, b):
    """how much two looks differ in colour"""
    a, b = a.split()[1], b.split()[1]
    return sum(abs(int(a[c:c+2], 16)-int(b[c:c+2], 16)) for c in (0, 2, 4))


def rectangles(mask):
    """cover the cells of a mask with few rectangles: i0, j0, i1, j1"""
    out, open_ = [], {}
    for i in range(mask.shape[0]+1):
        runs = set()
        if i < mask.shape[0]:
            d = np.diff(np.r_[0, mask[i].astype(int), 0])
            runs = set(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))
        for r in [r for r in open_ if r not in runs]:
            out.append((open_.pop(r), r[0], i, r[1]))
        for r in runs:
            open_.setdefault(r, i)
    return out


def strokes():
    """capitals as strokes within one unit; round ones have cut corners"""
    line = lambda *p: list(zip(p, p[1:]))
    o = line((.3, 0), (0, .3), (0, .7), (.3, 1), (.7, 1), (1, .7), (1, .3), (.7, 0), (.3, 0))
    c = line((1, .8), (.7, 1), (.3, 1), (0, .7), (0, .3), (.3, 0), (.7, 0), (1, .2))
    p = line((0, 0), (0, 1), (.75, 1), (1, .8), (1, .65), (.75, .47), (0, .47))
    return {'A': line((0, 0), (.5, 1), (1, 0))+[((.2, .32), (.8, .32))], 'B': p+line((.75, .47), (1, .3), (1, .15), (.75, 0), (0, 0)), 'C': c,
            'D': line((0, 0), (0, 1), (.6, 1), (1, .7), (1, .3), (.6, 0), (0, 0)), 'E': line((1, 0), (0, 0), (0, 1), (1, 1))+[((0, .52), (.9, .52))],
            'F': line((0, 0), (0, 1), (1, 1))+[((0, .52), (.9, .52))], 'G': c+line((1, .2), (1, .45), (.6, .45)), 'H': [((0, 0), (0, 1)), ((1, 0), (1, 1)), ((0, .52), (1, .52))],
            'I': [((.5, 0), (.5, 1))], 'J': line((1, 1), (1, .3), (.7, 0), (.3, 0), (0, .2)), 'K': [((0, 0), (0, 1)), ((0, .4), (1, 1)), ((.35, .62), (1, 0))], 'L': line((0, 1), (0, 0), (1, 0)),
            'M': line((0, 0), (.1, 1), (.5, .15), (.9, 1), (1, 0)), 'N': line((0, 0), (0, 1), (1, 0), (1, 1)), 'O': o, 'P': p, 'Q': o+[((.6, .3), (1, 0))], 'R': p+[((.5, .47), (1, 0))],
            'S': line((1, .85), (.7, 1), (.3, 1), (0, .8), (.1, .6), (.9, .4), (1, .2), (.7, 0), (.3, 0), (0, .15)), 'T': [((.5, 0), (.5, 1)), ((0, 1), (1, 1))],
            'U': line((0, 1), (0, .3), (.3, 0), (.7, 0), (1, .3), (1, 1)), 'V': line((0, 1), (.5, 0), (1, 1)), 'W': line((0, 1), (.25, 0), (.5, .85), (.75, 0), (1, 1)),
            'X': [((0, 0), (1, 1)), ((0, 1), (1, 0))], 'Y': line((0, 1), (.5, .5), (1, 1))+[((.5, .5), (.5, 0))], 'Z': line((0, 1), (1, 1), (0, 0), (1, 0))}


FONT = strokes()


def closed(m, close):
    """joints between the marked cells are closed"""
    for axis in (0, 1):
        wide = m.copy()
        for k in range(1, close+1):
            wide |= np.roll(m, k, axis) | np.roll(m, -k, axis)
        slim = wide.copy()
        for k in range(1, close+1):
            slim &= np.roll(wide, k, axis) & np.roll(wide, -k, axis)
        m = slim
    return m


def area2(h):
    x, y = np.array(h).T
    return (x*np.roll(y, -1)-y*np.roll(x, -1)).sum()/2


def outline(x, corners):
    """the convex outline of points in a plane with so many corners at most: the outside of its longest sides"""
    x = np.unique(np.round(x, 4), axis=0)
    x = x[np.lexsort((x[:, 1], x[:, 0]))]
    cross = lambda o, a, b: (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    half = []
    for points in (x, x[::-1]):
        h = []
        for p in points:
            while len(h) > 1 and cross(h[-2], h[-1], p) <= 1e-9:
                h.pop()
            h.append(p)
        half += h[:-1]
    h = [np.array(p) for p in half]
    while len(h) > corners:
        # A side goes when its neighbours, made longer, take in the least.
        best = None
        for k in range(len(h)):
            a, b, c, d = h[k-1], h[k], h[(k+1) % len(h)], h[(k+2) % len(h)]
            u, v = b-a, c-d
            w = u[0]*v[1]-u[1]*v[0]
            if abs(w) < 1e-9:
                continue
            s = ((d[0]-a[0])*v[1]-(d[1]-a[1])*v[0])/w
            p = a+u*s
            if s < 1 or (p-c)@v < 0:
                continue
            more = abs(cross(b, p, c))/2
            if best is None or more < best[0]:
                best = more, k, p
        if best is None:
            k = min(range(len(h)), key=lambda k: abs(cross(h[k-1], h[k], h[(k+1) % len(h)])))
            h.pop(k)
        else:
            _, k, p = best
            h[k] = p
            h.pop((k+1) % len(h))
    return np.array(h)


class Building:
    def __init__(self, code, folder):
        self.code, self.folder, self.end = code, folder, '--end' in sys.argv
        self.P, self.N, self.M, self.names = load(folder+'/near.glb')
        self.T = len(self.P)
        self.out = np.zeros(self.T, bool)  # what leaves the near version
        self.faces = []  # corners, normal, look
        self.stand = []
        self.roofs = []  # slopes laid by shingles()
        self.number = pieces(self.P, self.M)
        n = self.count = self.number.max()+1
        order = np.argsort(self.number, kind='stable')
        self.of = np.split(order, np.flatnonzero(np.diff(self.number[order]))+1)
        self.look = np.array([self.M[t[0]] for t in self.of])
        self.lo, self.hi = np.full((n, 3), 1e9), np.full((n, 3), -1e9)
        for k in range(3):
            np.minimum.at(self.lo, self.number, self.P[:, k])
            np.maximum.at(self.hi, self.number, self.P[:, k])
        c = np.cross(self.P[:, 1]-self.P[:, 0], self.P[:, 2]-self.P[:, 0])
        l = np.linalg.norm(c, axis=1)
        self.area, self.flat = l/2, c/np.maximum(l, 1e-12)[:, None]
        self.used = np.zeros(n, bool)
        self.tree = BVHTree.FromPolygons([tuple(p) for p in self.P.reshape(-1, 3)], [(3*t, 3*t+1, 3*t+2) for t in range(self.T)])

    def free(self, p, d, most=2.):
        """how far one sees from a place"""
        hit = self.tree.ray_cast(tuple(p), tuple(d), most)
        return most if hit[3] is None else hit[3]

    def seen(self, corners, n, least=.3, off=.004):
        """is a rectangle free in front, at one of nine places at least"""
        a, b, c, d = [np.array(q) for q in corners]
        return any(self.free((a*(1-u)+b*u)*(1-v)+(d*(1-u)+c*u)*v+n*off, n, least) >= least for u in (.06, .5, .94) for v in (.12, .5, .88))

    def boxes(self, chosen, note='', narrow=.05, small=.06, ledge=0):
        """boxes as they are, without the faces that nobody sees and without narrow and small ones;
        ledge: tops and undersides narrower than this are left away too"""
        some = faces = level = 0
        for i in chosen:
            t = self.of[i]
            if self.used[i] or len(t) != 12:
                continue
            left, quads = list(t), []
            while left:
                k = left.pop(0)
                m = next((j for j in left if self.flat[j]@self.flat[k] > .9999), None)
                if m is None:
                    break
                left.remove(m)
                n = self.flat[k]
                p = np.concatenate([self.P[k], self.P[m]])
                p = p[np.sort(np.unique(np.round(p, 3), axis=0, return_index=True)[1])]
                if len(p) != 4:
                    break
                u = p[1]-p[0]
                u /= np.linalg.norm(u)
                v, c = np.cross(n, u), p.mean(0)
                quads.append((p[np.argsort(np.arctan2((p-c)@v, (p-c)@u))], n))
            if len(quads) != 6:
                continue
            for p, n in quads:
                a, b_ = np.linalg.norm(p[1]-p[0]), np.linalg.norm(p[2]-p[1])
                if min(a, b_) >= (max(narrow, ledge) if abs(n[1]) > .5 else narrow) and a*b_ >= small and self.seen(p, n):
                    self.faces.append((list(p), n, self.names[self.look[i]]))
                    faces += 1
                    level += abs(n[1]) > .5
            self.used[i] = True
            self.out[t] = True
            some += 1
        print(self.code, 'boxes: %d with %d faces, %d of them level' % (some, faces, level), note)

    def twigs(self, look=None, wide=1.35, trunk=.1, zone=None, chosen=None, every=1):
        """a bare tree: every branch is one blade that tapers as it does, a trunk two that cross; good for thin bars too.
        every: of the thin ones only so many stay, wider"""
        some = left = 0
        c = (self.lo+self.hi)/2
        for i in chosen if chosen is not None else np.flatnonzero(np.isin(self.look, self.looks(look)) & ~self.used):
            if self.used[i] or chosen is None and len(self.of[i]) < 14:
                continue
            if zone and not zone(c[i]):
                continue
            p = self.P[self.of[i]].reshape(-1, 3)
            m = p.mean(0)
            e = np.linalg.eigh((p-m).T@(p-m))[1][:, 2]
            t = (p-m)@e
            a, b = t.min(), t.max()
            size = []
            for near in (t < a+.25*(b-a), t > b-.25*(b-a)):
                q = p[near]-m
                q = q-np.outer(q@e, e)
                size.append((q.mean(0), np.linalg.norm(q-q.mean(0), axis=1).max()))
            # A fork or a bend is not thicker than its bark allows.
            thin = min(1, 1.15*self.area[self.of[i]].sum()/(2*np.pi*max(b-a, .01))/max((size[0][1]+size[1][1])/2, 1e-3))
            size = [(q, w*thin) for q, w in size]
            if every > 1 and max(w for _, w in size) < .02:
                left += 1
                size = [(q, w*every**.6) for q, w in size]
                if left % every:
                    self.used[i] = True
                    self.out[self.of[i]] = True
                    continue
            side = np.cross(e, [0, 0, 1.] if some % 2 else [1., 0, 0]) if abs(e[1]) > .8 else np.cross(e, UP)
            side = side/np.linalg.norm(side)
            if some % 3 == 0 and abs(e[1]) <= .8:
                side = np.cross(e, side)
            ends = [(m+e*a+size[0][0], size[0][1]), (m+e*b+size[1][0], size[1][1])]
            for s in ([side, np.cross(e, side)] if max(size[0][1], size[1][1]) > trunk/2 else [side]):
                k = 1 if s is not side else wide
                (p0, w0), (p1, w1) = ends if ends[0][1] > ends[1][1] else ends[::-1]
                corners = [p0-s*w0*k, p0+s*w0*k] + ([p1] if w1 < .55*w0 or w1 < .012 else [p1+s*w1*k, p1-s*w1*k])
                self.face(corners, self.names[self.look[i]])
            self.used[i] = True
            self.out[self.of[i]] = True
            some += 1
        print(self.code, 'twigs:', some)

    def asis(self, chosen, least=.2):
        """the larger triangles of some pieces as they are"""
        some = 0
        for i in chosen:
            for t in self.of[i]:
                if self.area[t] >= least:
                    self.face(list(self.P[t]), self.names[self.look[i]], self.N[t][0])
                    some += 1
            self.used[i] = True
            self.out[self.of[i]] = True
        print(self.code, 'as they are: %d triangles of %d' % (some, sum(len(self.of[i]) for i in chosen)))

    def paving(self, *looks, step=9, thick=.03, near=.6):
        """stones laid side by side: a strip in their mean colour, bent where the ground is"""
        some = np.flatnonzero(np.isin(self.look, self.looks(*looks)) & ~self.used & (self.hi[:, 1]-self.lo[:, 1] < thick))
        c = (self.lo+self.hi)[some]/2
        cell = np.floor(c[:, [0, 2]]/near).astype(int)
        at = {}
        for i, q in enumerate(map(tuple, cell)):
            at.setdefault(q, []).append(i)
        pairs = [(i, at[a+dx, b+dz][0]) for (a, b), q in at.items() for i in q for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (a+dx, b+dz) in at]
        root = join(len(some), pairs)
        for k in np.unique(root):
            g = some[root == k]
            t = np.concatenate([self.of[i] for i in g])
            if self.area[t].sum() < 4:
                continue
            p = self.P[t].reshape(-1, 3)
            m = p.mean(0)
            e = np.linalg.eigh((p-m)[:, [0, 2]].T@(p-m)[:, [0, 2]])[1][:, 1]
            e = np.array([e[0], 0, e[1]])
            f = np.cross(UP, e)
            u, v = p@e, p@f
            n = max(1, round(np.ptp(u)/step))
            edges = np.linspace(u.min(), u.max(), n+1)
            # The strip may bend, its edges are those of the stones there.
            rows = []
            for x in edges:
                near_ = np.abs(u-x) < max(.8, step/12)
                rows.append([e*x+f*v[near_].min(), e*x+f*v[near_].max(), p[near_, 1].mean()])
            ink = np.zeros(3)
            for i in g:
                name = self.names[self.look[i]].split()[1]
                ink += self.area[self.of[i]].sum()*np.array([linear(int(name[j:j+2], 16)) for j in (0, 2, 4)])
            ink = np.round((ink/self.area[t].sum())**(1/2.2)*255).astype(int)
            look = self.names[self.look[g[0]]].split()[0]+' %02x%02x%02x' % tuple(ink)
            for (a, b, y0), (c_, d, y1) in zip(rows, rows[1:]):
                self.face([a+UP*y0, b+UP*y0, d+UP*y1, c_+UP*y1], look, UP)
            self.used[g] = True
            self.out[t] = True
            print(self.code, 'paving: %d stones as %d faces, %s, %.0f of %.0f m2' % (len(g), n, look, self.area[t].sum(), np.ptp(u)*np.ptp(v)))

    def tiles(self, *looks, cell=.05, close=3, least=.5, plain=None, out=0, apart=.02, deep=False):
        """a skin of small tiles or bricks: its outline as few rectangles in the mean colour of tiles and joints"""
        some = np.flatnonzero(np.isin(self.look, self.looks(*looks)) & ~self.used)
        t = np.concatenate([self.of[i] for i in some])
        n = self.flat[t]
        t = t[np.abs(n[:, 1]) < .1]
        n = self.flat[t]
        turn = np.round(np.degrees(np.arctan2(n[:, 2], n[:, 0]))*4).astype(int) % 1440
        for k in np.unique(turn)[:0:-1]:  # neighbours are one direction
            if k-1 in turn:
                turn[turn == k] = k-1
        total = 0
        for a in np.unique(turn):
            g = t[turn == a]
            if self.area[g].sum() < least:
                continue
            n = np.average(self.flat[g], axis=0, weights=self.area[g])
            n = np.array([n[0], 0, n[2]])/np.hypot(n[0], n[2])
            r = np.cross(UP, n)
            d = (self.P[g]@n).mean(1)
            order = np.argsort(d)
            for h in np.split(order, np.flatnonzero(np.diff(d[order]) > apart)+1):
                q = self.P[g[h]]
                x, y = q@r, q[:, :, 1]
                x0, y0 = x.min(), y.min()
                m = np.zeros((int(np.ptp(y)/cell)+2+2*close, int(np.ptp(x)/cell)+2+2*close), bool)
                for u, v in zip(x, y):
                    m[close+round((v.min()-y0)/cell):close+max(1, round((v.max()-y0)/cell)), close+round((u.min()-x0)/cell):close+max(1, round((u.max()-x0)/cell))] = True
                full = m.copy()
                for axis in (0, 1):  # joints are closed
                    wide = full.copy()
                    for k in range(1, close+1):
                        wide |= np.roll(full, k, axis) | np.roll(full, -k, axis)
                    slim = wide.copy()
                    for k in range(1, close+1):
                        slim &= np.roll(wide, k, axis) & np.roll(wide, -k, axis)
                    full = slim
                rest = full.copy()
                ink, sum_ = np.zeros(3), 0
                for k in g[h]:
                    c = self.names[self.M[k]].split()[1]
                    ink += self.area[k]*np.array([linear(int(c[j:j+2], 16)) for j in (0, 2, 4)])
                    sum_ += self.area[k]
                joint = max(0, 1-sum_/(full.sum()*cell**2))
                if plain:
                    ink = ink/sum_*(1-joint)+joint*np.array([linear(int(plain[j:j+2], 16)) for j in (0, 2, 4)])
                else:
                    ink /= sum_
                look = self.names[self.M[g[h[0]]]].split()[0]+' %02x%02x%02x' % tuple(np.round(ink**(1/2.2)*255).astype(int))
                faces = 0
                for i0, j0, i1, j1 in rectangles(rest):
                    if min(i1-i0, j1-j0)*cell < .12 or (i1-i0)*(j1-j0)*cell**2 < .1:
                        continue
                    self.quad((r, n), x0+(j0-close)*cell, y0+(i0-close)*cell, x0+(j1-close)*cell, y0+(i1-close)*cell, (d[h].max() if deep else d[h].mean())+out, look)
                    if not self.seen(self.faces[-1][0], n, .2, .03):
                        self.faces.pop()
                        continue
                    self.stand.append((self.faces[-1][0], n, STAND))
                    faces += 1
                total += faces
                if faces:
                    print(self.code, 'tiles: %5d at %.1f degrees, %.1f x %.1f m, %.0f of %.0f m2, %s, %d faces' % (len(h), a/4, np.ptp(x), np.ptp(y), sum_, full.sum()*cell**2, look, faces))
        self.used[some] = True
        for i in some:
            self.out[self.of[i]] = True
        return total

    def letters(self, chosen, text, thick, n=None, off=.02, look=None):
        """lettering: each stroke is one face"""
        chosen = list(chosen)
        t = np.concatenate([self.of[i] for i in chosen])
        if n is None:
            f = t[np.abs(self.flat[t][:, 1]) < .1]
            f = f[np.argsort(-self.area[f])[:40]]
            q = np.array([np.outer(v, v) for v in self.flat[f][:, [0, 2]]]).mean(0)
            v = np.linalg.eigh(q)[1][:, 1]
            n = np.array([v[0], 0, v[1]])
            places = [(self.lo[i]+self.hi[i])/2 for i in chosen]
            if sum(self.free(m+n*.3, n, 60) for m in places) < sum(self.free(m-n*.3, -n, 60) for m in places):
                n = -n
        n = np.array([n[0], 0, n[2]])/np.hypot(n[0], n[2])
        r = np.cross(UP, n)
        box = sorted((self.extent(i, r, n), i) for i in chosen)
        # A letter may be of several pieces.
        whole = []
        for e, i in box:
            if whole and e[0] < whole[-1][0][3]-.3*min(e[3]-e[0], whole[-1][0][3]-whole[-1][0][0]) or whole and e[3] <= whole[-1][0][3]:
                o = whole[-1][0]
                whole[-1] = ((*np.minimum(o[:3], e[:3]), *np.maximum(o[3:], e[3:])), whole[-1][1])
            else:
                whole.append((e, i))
        text = text.replace(' ', '')
        if len(whole) != len(text):
            print(self.code, 'LETTERS: %d pieces for %d of %s' % (len(whole), len(text), text), [round(float(e[0]), 2) for e, _ in whole])
        faces = 0
        for (e, i), s in zip(whole, text):
            w = min(thick, (e[3]-e[0])*.6)
            x0, y0, x1, y1 = e[0]+w/2, e[1]+w/2, e[3]-w/2, e[4]-w/2
            if x1-x0 < .02:
                x0 = x1 = (x0+x1)/2
            for p, q in FONT[s]:
                p, q = [np.array([x0+(x1-x0)*u, y0+(y1-y0)*v]) for u, v in (p, q)]
                d = q-p
                if np.linalg.norm(d) < 1e-3:
                    continue
                d /= np.linalg.norm(d)
                p, q, o = p-d*w*.45, q+d*w*.45, np.array([-d[1], d[0]])*w/2
                self.face([r*a[0]+UP*a[1]+n*(e[5]+off) for a in (p-o, q-o, q+o, p+o)], look or self.names[self.look[i]], n)
                faces += 1
        self.used[chosen] = True
        self.out[t] = True
        print(self.code, 'letters: %s in %d strokes' % (text, faces))

    def blocks(self, chosen, least=.03, sides=.3, top=1., arch=4, corners=4, note=''):
        """stones, mullions, copings and the like with bevelled edges: the outline of their front with few corners,
        and of the other sides only what is large; an arched piece is a strip of so many faces"""
        some = [0, 0, 0]
        for i in chosen:
            t = self.of[i]
            p = self.P[t].reshape(-1, 3)
            q = self.flat[t]
            level = np.abs(q[:, 1]) < .1
            if self.used[i] or not level.any():
                continue
            a = np.arctan2(q[level, 2], q[level, 0])*4
            a = np.angle((np.exp(1j*a)*self.area[t][level]).sum())/4
            faces, hollow = [], False
            for k in range(4):
                n = np.array([np.cos(a+k*np.pi/2), 0, np.sin(a+k*np.pi/2)])
                r = np.cross(UP, n)
                x = np.c_[p@r, p[:, 1]]
                d = (p@n).max()
                hull = outline(x, corners)
                size = abs(area2(hull))
                real = self.area[t][q@n > .95].sum()
                if size < least:
                    continue
                parts = [hull]
                if real < .6*size and len(t) <= 150:
                    # A leaf of a door has holes, a sloping coping only a small end.
                    hollow |= real > .3*size
                    continue
                if real < .72*size:
                    edges = np.linspace(x[:, 0].min(), x[:, 0].max(), arch+1)
                    u = x[t_ := np.repeat(q@n > .8, 3)] if (q@n > .8).any() else x
                    rows = []
                    for e in edges:
                        near = np.abs(u[:, 0]-e) < max(.03, np.ptp(x[:, 0])/arch/6)
                        rows.append((e, u[near, 1].min(), u[near, 1].max()) if near.any() else None)
                    rows = [e for e in rows if e]
                    parts = [np.array([(e[0], e[1]), (f[0], f[1]), (f[0], f[2]), (e[0], e[2])]) for e, f in zip(rows, rows[1:])]
                    size = sum(abs(area2(h)) for h in parts)
                seen = 0
                for h in parts:
                    m = h.mean(0)
                    for u in [m]+[m*.3+v*.7 for v in h]:
                        seen = max(seen, self.free(r*u[0]+UP*u[1]+n*(d+.004), n, 1.5))
                if seen >= .25:
                    faces.append((size, seen, parts, r, n, d))
            if hollow:
                continue
            # First what one sees from afar, then the cheeks of an opening.
            faces.sort(key=lambda f: (f[1] < 1.4, -f[0]))
            for k, (size, seen, parts, r, n, d) in enumerate(faces):
                if k and size < sides and (seen < 1.4 or size < 2*least):
                    continue
                for h in parts:
                    self.face([r*u+UP*v+n*d for u, v in h], self.names[self.look[i]], n)
                    some[1] += 1
            x = p[:, [0, 2]]
            hull = outline(x, corners)
            for k in t[(np.abs(q[:, 1]) > .1) & (q[:, 1] < .95) & (self.area[t] > .4)]:  # slopes
                self.face(list(self.P[k]), self.names[self.look[i]], self.flat[k])
                some[2] += .5
            if abs(area2(hull)) > top and self.area[t][q[:, 1] > .95].sum() > .6*abs(area2(hull)) and self.free(np.array([*hull.mean(0), p[:, 1].max()+.004])[[0, 2, 1]], UP, 1.5) > .3:
                self.face([np.array([u, p[:, 1].max(), v]) for u, v in hull], self.names[self.look[i]], UP)
                some[2] += 1
            self.used[i] = True
            self.out[t] = True
            some[0] += 1
        print(self.code, 'blocks: %d with %d faces and %d tops' % tuple(some), note)

    def treads(self, *looks, cell=.06, close=3, most=3, zone=None):
        """steps laid with many stones: every tread and every riser as few rectangles in the mean colour of all"""
        some = np.array([i for i in np.flatnonzero(np.isin(self.look, self.looks(*looks)) & ~self.used) if len(self.of[i]) <= most*2 and (not zone or zone(self.lo[i], self.hi[i]))])
        t = np.concatenate([self.of[i] for i in some])
        ink = np.zeros(3)
        for k in t:
            c = self.names[self.M[k]].split()[1]
            ink += self.area[k]*np.array([linear(int(c[j:j+2], 16)) for j in (0, 2, 4)])
        ink = (ink/self.area[t].sum())**(1/2.2)*255
        look = self.names[self.M[t[0]]].split()[0]+' %02x%02x%02x' % tuple(np.round(ink).astype(int))
        q = self.flat[t]
        side = np.abs(q[:, 1]) < .1
        a = np.arctan2(q[side, 2], q[side, 0])*4
        a = np.angle((np.exp(1j*a)*self.area[t][side]).sum())/4
        faces = 0
        for n in [UP]+[np.array([np.cos(a+k*np.pi/2), 0, np.sin(a+k*np.pi/2)]) for k in range(4)]:
            g = t[q@n > .9]
            if not len(g):
                continue
            if n is UP:
                r, v = np.array([np.cos(a), 0, np.sin(a)]), np.array([np.sin(a), 0, -np.cos(a)])
            else:
                r, v = np.cross(UP, n), UP
            d = (self.P[g]@n).mean(1)
            order = np.argsort(d)
            for h in np.split(order, np.flatnonzero(np.diff(d[order]) > .03)+1):
                x, y = self.P[g[h]]@r, self.P[g[h]]@v
                x0, y0 = x.min(), y.min()
                fine = cell if n is UP else min(cell, np.ptp(y)/3)
                m = np.zeros((int(np.ptp(y)/fine)+2+2*close, int(np.ptp(x)/fine)+2+2*close), bool)
                for u, w in zip(x, y):
                    m[close+round((w.min()-y0)/fine):close+max(1, round((w.max()-y0)/fine)), close+round((u.min()-x0)/fine):close+max(1, round((u.max()-x0)/fine))] = True
                for i0, j0, i1, j1 in rectangles(closed(m, close)):
                    if min(i1-i0, j1-j0)*fine < .08 or (i1-i0)*(j1-j0)*fine**2 < .06:
                        continue
                    c = [(x0+(j-close)*fine, y0+(i-close)*fine) for i, j in ((i0, j0), (i0, j1), (i1, j1), (i1, j0))]
                    self.face([r*u+v*w+n*d[h].mean() for u, w in c], look, n)
                    self.stand.append((self.faces[-1][0], self.faces[-1][1], STAND))
                    faces += 1
        for i in some:
            self.used[i] = True
            self.out[self.of[i]] = True
        print(self.code, 'treads: %d stones as %d faces, %s' % (len(some), faces, look))
        return look

    def shingles(self, under, *looks, out=.03, most=8):
        """a roof laid with shingles as the slopes below them, in the mean colour of the shingles"""
        laid = [i for i in np.flatnonzero(np.isin(self.look, self.looks(*looks)) & ~self.used) if len(self.of[i]) <= most]
        t = np.concatenate([self.of[i] for i in laid])
        t = t[self.flat[t][:, 1] > .2]
        inks = np.array([[int(self.names[m].split()[1][q:q+2], 16) for q in (0, 2, 4)] for m in self.M[t]])
        ink = (((inks/255)**2.2*self.area[t][:, None]).sum(0)/self.area[t].sum())**(1/2.2)*255
        look, faces = 'roof %02x%02x%02x' % tuple(np.round(ink).astype(int)), 0
        for i in np.flatnonzero(np.isin(self.look, self.looks(under))):
            left = [k for k in self.of[i] if self.flat[k][1] > .2]
            while left:
                k = left.pop()
                n = self.flat[k]
                same = [k]+[j for j in left if self.flat[j]@n > .9999 and abs((self.P[j][0]-self.P[k][0])@n) < .01]
                left = [j for j in left if j not in same]
                p = self.P[same].reshape(-1, 3)
                p = p[np.sort(np.unique(np.round(p, 3), axis=0, return_index=True)[1])]
                u = p[1]-p[0]
                u /= np.linalg.norm(u)
                v, c = np.cross(n, u), p.mean(0)
                p = p[np.argsort(np.arctan2((p-c)@v, (p-c)@u))]
                self.face(list(p+n*out), look, n)
                self.roofs.append((p+n*out, n))
                self.out[same] = True
                faces += 1
        self.used[laid] = True
        for i in laid:
            self.out[self.of[i]] = True
        print(self.code, 'shingles: %d on %d slopes, %s' % (len(laid), faces, look))

    def lamps(self, look, most=.7):
        """round heads of lamps as eight faces"""
        some = [i for i in np.flatnonzero(np.isin(self.look, self.looks(look)) & ~self.used) if len(self.of[i]) > 40 and (self.hi[i]-self.lo[i]).max() < most]
        caps = [j for i in some for j in np.flatnonzero(~self.used & (np.abs((self.lo+self.hi-self.lo[i]-self.hi[i])/2) < [.15, .5, .15]).all(1) & ((self.hi-self.lo).max(1) < most)) if j not in some]
        some += list(dict.fromkeys(caps))
        for i in some:
            m, h = (self.lo[i]+self.hi[i])/2, (self.hi[i]-self.lo[i])/2*1.12
            ring = [m+np.array([h[0], 0, 0]), m+np.array([0, 0, h[2]]), m-np.array([h[0], 0, 0]), m-np.array([0, 0, h[2]])]
            for a, b in zip(ring, ring[1:]+ring[:1]):
                for y in (-h[1], h[1]):
                    self.face([a, b, m+UP*y], self.names[self.look[i]], (a+b)/2-m+UP*y)
            self.used[i] = True
            self.out[self.of[i]] = True
        print(self.code, 'lamps:', len(some))

    def pick(self, look, least, most):
        """pieces of a look by length, height and width: least and most of each"""
        out = []
        for i in np.flatnonzero(np.isin(self.look, self.looks(look)) & ~self.used):
            p = self.P[self.of[i]].reshape(-1, 3)
            q = p[:, [0, 2]]-p[:, [0, 2]].mean(0)
            v = np.linalg.eigh(q.T@q)[1]
            w = np.ptp(q@v[:, 1]), np.ptp(p[:, 1]), np.ptp(q@v[:, 0])
            if all(a <= x <= b for a, x, b in zip(least, w, most)):
                out.append(i)
        return out

    def looks(self, *words):
        """numbers of the looks whose name holds one of these words"""
        return [i for i, n in enumerate(self.names) if any(w in n for w in words)]

    def quad(self, frame, r0, v0, r1, v1, d, look):
        r, n = frame
        p = [r*a+UP*b+n*d for a, b in ((r0, v0), (r1, v0), (r1, v1), (r0, v1))]
        self.faces.append((p, n, look))

    def face(self, points, look, towards=None):
        p = [np.array(q, float) for q in points]
        n = np.cross(p[1]-p[0], p[2]-p[0])
        n /= np.linalg.norm(n)
        if towards is not None and n@np.array(towards, float) < 0:
            p, n = p[::-1], -n
        self.faces.append((p, n, look))

    def box(self, lo, hi, look, sides='xXYzZ'):
        """a box along the axes; small letters are the lower sides"""
        a, b, c, d, e, f = *lo, *hi
        for s, p, n in (('x', [(a, b, c), (a, b, f), (a, e, f), (a, e, c)], (-1, 0, 0)), ('X', [(d, b, c), (d, b, f), (d, e, f), (d, e, c)], (1, 0, 0)),
                        ('y', [(a, b, c), (d, b, c), (d, b, f), (a, b, f)], (0, -1, 0)), ('Y', [(a, e, c), (d, e, c), (d, e, f), (a, e, f)], (0, 1, 0)),
                        ('z', [(a, b, c), (d, b, c), (d, e, c), (a, e, c)], (0, 0, -1)), ('Z', [(a, b, f), (d, b, f), (d, e, f), (a, e, f)], (0, 0, 1))):
            if s in sides:
                self.face(p, look, n)

    def sheets(self, chosen, gap=.3, deep=.12):
        """panes that lie side by side in one plane, with its frame: right and outward"""
        some, turn, rect = [], [], []
        for i in chosen:
            t = self.of[i]
            f = t[np.argmax(self.area[t])]
            n = self.flat[f]
            if abs(n[1]) > .05:
                continue
            a = np.arctan2(n[2], n[0]) % np.pi
            some.append(i)
            turn.append(a if a < np.pi-.005 else a-np.pi)
        some, turn = np.array(some, int), np.array(turn)
        order = np.argsort(turn)
        out = []
        for g in np.split(order, np.flatnonzero(np.diff(turn[order]) > .01)+1):
            if not len(g):
                continue
            a = np.median(turn[g])
            n = np.array([np.cos(a), 0, np.sin(a)])
            r = np.cross(UP, n)
            box = np.array([self.extent(i, r, n) for i in some[g]])
            slim = box[:, 5]-box[:, 2] < .16
            g, box = g[slim], box[slim]
            m = len(g)
            pairs = []
            for i in range(m):
                near = (np.abs(box[i+1:, 2]-box[i, 2]) < deep) | (np.abs(box[i+1:, 5]-box[i, 5]) < deep)
                near &= (box[i+1:, 0] < box[i, 3]+gap) & (box[i+1:, 3] > box[i, 0]-gap) & (box[i+1:, 1] < box[i, 4]+gap) & (box[i+1:, 4] > box[i, 1]-gap)
                pairs += [(i, i+1+j) for j in np.flatnonzero(near)]
            root = join(m, pairs)
            for k in np.unique(root):
                q = root == k
                # Each sheet has its own direction: half a degree is a hand's breadth over a long front.
                a = np.average(turn[g[q]], weights=box[q][:, 3]-box[q][:, 0]+.01)
                n = np.array([np.cos(a), 0, np.sin(a)])
                r = np.cross(UP, n)
                out.append((r, n, some[g[q]], np.array([self.extent(i, r, n) for i in some[g[q]]])))
        return out

    def extent(self, i, r, n):
        """right, up and outward from and to, of one piece"""
        p = self.P[self.of[i]].reshape(-1, 3)
        a, b = p@r, p@n
        return a.min(), p[:, 1].min(), b.min(), a.max(), p[:, 1].max(), b.max()

    def windows(self, balcony=('clear',), leave=(), blinds=(), bar=.17, thin=.02, most=1e9, gap=.12, fins=.07, reach=.3, zone=None, plate=None, note=True, only=None, wall=None, sides='lr', edge=None, under=None, filled=.9, step=.06, jambs=False):
        """take the windows out and build them again
        balcony: looks of glass that is no window; leave: looks of bars that stay with the walls; bar: how thick
        a bar may be; thin: bars thinner than this are left away; zone: function of the middle of a sheet;
        fins: a mullion is the plate between two panes for who stands before it and a fin of this depth for who
        comes from the side; wall: how far behind the glass the wall lies that the window stands before, its sides are then closed;
        under: windows higher than this are seen from below, their heads and transoms get an underside;
        filled: a plate this full becomes one rectangle; step: how far the panes may come forward;
        jambs: a fin also at the two ends of a window"""
        other = set(self.looks(*balcony)) if balcony else set()
        glass = [i for i in range(self.count) if self.names[self.look[i]].startswith('glass') and self.look[i] not in other and not self.used[i]]
        stay, veil = set(self.looks(*leave)) if leave else set(), set(self.looks(*blinds)) if blinds else set()
        middle = (self.lo+self.hi)/2
        totals = dict(sheets=0, panes=0, plates=0, strips=0, blinds=0)
        for r, n, ids, box in self.sheets(glass, gap):
            lo, hi = box[:, :3].min(0), box[:, 3:].max(0)
            if zone and not zone(((lo[0]+hi[0])/2*r+(lo[2]+hi[2])/2*n)+UP*(lo[1]+hi[1])/2):
                continue
            # One sees far on the side of the street, and only the backing of the pane on the other.
            front = back = 0
            for e in box:
                for u in (.15, .5, .85):
                    for v in (.1, .5, .9):
                        p = r*(e[0]+(e[3]-e[0])*u)+UP*(e[1]+(e[4]-e[1])*v)
                        front += self.free(p+n*(e[5]+.002), n)
                        back += self.free(p+n*(e[2]-.002), -n)
            if .7 < front/max(back, 1e-3) < 1.4:
                # Open on both sides: the frame stands before the glass.
                m = middle-(r*(lo[0]+hi[0])/2+UP*(lo[1]+hi[1])/2)
                q = np.flatnonzero((np.abs(m@r) < (hi[0]-lo[0])/2+.1) & (np.abs(m[:, 1]) < (hi[1]-lo[1])/2+.1) & (np.abs(m@n-(lo[2]+hi[2])/2) < .2) & ~np.isin(self.look, self.looks('glass')))
                front, back = 0, -sum((self.hi[i]-self.lo[i]).max()*((m[i]@n)-(lo[2]+hi[2])/2)*(1 if (self.hi[i]-self.lo[i])[1] < .17 or np.ptp(self.P[self.of[i]].reshape(-1, 3)@r) < .17 else -1) for i in q)
            if back > front:
                r, n = -r, -n
                box = np.array([self.extent(i, r, n) for i in ids])
                lo, hi = box[:, :3].min(0), box[:, 3:].max(0)
            face = np.median(box[:, 5])
            # All pieces that lie within the opening.
            c = [r*(lo[0]-.15)+n*(face-.3), r*(hi[0]+.15)+n*(face-.3), r*(lo[0]-.15)+n*(face+reach+.1), r*(hi[0]+.15)+n*(face+reach+.1)]
            c = np.array(c)
            at = np.flatnonzero((middle[:, 0] > c[:, 0].min()) & (middle[:, 0] < c[:, 0].max()) & (middle[:, 2] > c[:, 2].min()) & (middle[:, 2] < c[:, 2].max())
                                & (middle[:, 1] > lo[1]-.15) & (middle[:, 1] < hi[1]+.15) & ~self.used)
            mine, kinds, rect = [], [], []
            for i, e in zip(ids, box):
                mine.append(i), kinds.append('pane'), rect.append(e)
            known = set(ids)
            for i in at:
                if i in known or self.look[i] in stay:
                    continue
                e = self.extent(i, r, n)
                if e[0] < lo[0]-.14 or e[3] > hi[0]+.14 or e[1] < lo[1]-.14 or e[4] > hi[1]+.14 or e[2] < face-.35 or e[5] > face+reach:
                    continue
                w = e[3]-e[0], e[4]-e[1], e[5]-e[2]
                name = self.names[self.look[i]]
                if self.look[i] in veil:
                    kind = 'blind'
                elif name.startswith('glass'):
                    kind = 'pane' if e[5] > face-.1 and self.look[i] not in other else None
                elif e[5] < face+.004 and w[0] > .3 and w[1] > .3:
                    kind = 'back'
                elif min(w[0], w[1]) < bar and w[2] < bar+.06:
                    kind = 'bar'
                else:
                    kind = None
                if kind:
                    mine.append(i), kinds.append(kind), rect.append(e)
            mine, kinds, rect = np.array(mine), np.array(kinds), np.array(rect)
            if only and not only(kinds):
                continue
            # A picture of the opening on a grid of all edges, the foremost last.
            xs, ix = snap(np.r_[rect[:, 0], rect[:, 3]])
            ys, iy = snap(np.r_[rect[:, 1], rect[:, 4]])
            grid = np.full((len(ys), len(xs)), -1)
            cells = np.c_[ix(rect[:, 0]), iy(rect[:, 1]), ix(rect[:, 3]), iy(rect[:, 4])]
            for k in np.argsort(rect[:, 5]+(kinds == 'bar')*.001-(kinds == 'back')*9, kind='stable'):
                x0, y0, x1, y1 = cells[k]
                grid[y0:y1, x0:x1] = k
            size = np.outer(np.diff(np.r_[ys, ys[-1]]), np.diff(np.r_[xs, xs[-1]]))
            shown = [None]*len(mine)
            inside = np.zeros(grid.shape, bool)
            for k in np.flatnonzero((kinds == 'pane') | (kinds == 'blind')):
                x0, y0, x1, y1 = cells[k]
                g = grid[y0:y1, x0:x1] == k
                if not (g*size[y0:y1, x0:x1]).sum() > .004:
                    continue
                q, u = np.flatnonzero(g.any(1)), np.flatnonzero(g.any(0))
                shown[k] = [x0+u[0], y0+q[0], x0+u[-1]+1, y0+q[-1]+1]
                a, b, c_, d = shown[k]
                inside[b:d, a:c_] = True
            # Bars before a pane need a face of their own, the others are the plate.
            ink = {}
            strips = []
            on = np.zeros(grid.shape, bool)
            for k in np.flatnonzero(kinds == 'bar'):
                x0, y0, x1, y1 = cells[k]
                g = grid[y0:y1, x0:x1] == k
                s = size[y0:y1, x0:x1]
                all_, before = (g*s).sum(), (g*s*inside[y0:y1, x0:x1]).sum()
                if not all_:
                    continue
                if before > .45*all_ or before > .06:
                    strips.append(k)
                else:
                    ink[self.look[mine[k]]] = ink.get(self.look[mine[k]], 0)+all_
                    on |= grid == k
            main = max(ink, key=ink.get) if ink else None
            if main is not None:
                for k in np.flatnonzero(kinds == 'bar'):
                    if self.look[mine[k]] != main and k not in strips and (grid == k).any():
                        if far(self.names[main], self.names[self.look[mine[k]]]) > 40:
                            strips.append(k)
                            on[grid == k] = False
            look = plate or (self.names[main] if main is not None else None)
            for k in np.flatnonzero(kinds == 'back'):
                if look and far(look, self.names[self.look[mine[k]]]) < 75:
                    on |= grid == k
            whole = on | inside
            y0, x0 = np.flatnonzero(whole.any(1)), np.flatnonzero(whole.any(0))
            if not len(y0):
                continue
            if (whole*size).sum() > filled*size[y0[0]:y0[-1]+1, x0[0]:x0[-1]+1].sum():
                whole[y0[0]:y0[-1]+1, x0[0]:x0[-1]+1] = True
            plates = [q for q in rectangles(whole) if xs[q[3]]-xs[q[1]] > .03 and ys[q[2]]-ys[q[0]] > .03]
            # The panes stay near their place, so that a mullion covers the same of them from the side.
            some = [k for k in np.flatnonzero(kinds == 'bar') if self.look[mine[k]] == main]
            dg = min(max(face, np.median(rect[some, 5])-.03), face+step) if some else face
            back = dg-.035
            if look:
                for y0, x0, y1, x1 in plates:
                    if xs[x1]-xs[x0] < .03 or ys[y1]-ys[y0] < .03 or not on[y0:y1, x0:x1].any():
                        continue
                    self.quad((r, n), xs[x0], ys[y0], xs[x1], ys[y1], back, look)
                    totals['plates'] += 1
                    if wall is not None:
                        at, a, b, c_, d = face+wall, xs[x0], ys[y0], xs[x1], ys[y1]
                        for side, p, q, m in (('l', (a, b), (a, d), -r), ('r', (c_, b), (c_, d), r), ('b', (a, b), (c_, b), -UP), ('t', (a, d), (c_, d), UP)):
                            if side in sides:
                                p, q = r*p[0]+UP*p[1], r*q[0]+UP*q[1]
                                self.face([p+n*at, q+n*at, q+n*back, p+n*back], edge or look, m)
                                totals['sides'] = totals.get('sides', 0)+1
            if fins:
                up = []
                for k in np.flatnonzero(kinds == 'bar'):
                    x0, y0, x1, y1 = cells[k]
                    e = rect[k]
                    if e[4]-e[1] > max(.4, 3*(e[3]-e[0])) and e[3]-e[0] >= thin and (grid == k).any() and (jambs or any(xs[q[1]]+.12 < (e[0]+e[3])/2 < xs[q[3]]-.12 for q in plates)):
                        up.append(((e[0]+e[3])/2, e[1], e[4], e[5], self.names[self.look[mine[k]]]))
                up.sort(key=lambda q: q[:2])
                last = None
                for a, b, d, o, name in up:
                    if last and a-last[0] < .13 and b < last[2] and d > last[1]:
                        continue
                    last = a, b, d
                    p = r*a+n*back
                    q = n*min(fins, max(.05, o-back+.02))
                    self.face([p+UP*b, p+q+UP*b, p+q+UP*d, p+UP*d], name)
                    totals['fins'] = totals.get('fins', 0)+1
            if under is not None and lo[1] > under:
                level = []
                for k in np.flatnonzero(kinds == 'bar'):
                    e = rect[k]
                    if e[3]-e[0] > 3*(e[4]-e[1]) and e[1] > lo[1]+.12 and e[4]-e[1] >= thin and (grid == k).any():
                        level.append((round(e[1], 1), e[0], e[3], e[1], e[5], self.names[self.look[mine[k]]]))
                for _, a, c_, b, o, name in sorted(level):
                    self.face([r*a+UP*b+n*dg, r*c_+UP*b+n*dg, r*c_+UP*b+n*(dg+max(.05, min(.1, o-face))), r*a+UP*b+n*(dg+max(.05, min(.1, o-face)))], name, -UP)
                    totals['under'] = totals.get('under', 0)+1
            for k in np.flatnonzero(kinds == 'pane'):
                if shown[k] is None:
                    continue
                x0, y0, x1, y1 = shown[k]
                a, b, c_, d = xs[x0], ys[y0], xs[x1], ys[y1]
                e = rect[k]
                # Panes with a lamp behind them keep a size that has one.
                if 1.14 <= e[4]-e[1] <= 4.62 and .42 <= e[3]-e[0] <= 4.8:
                    if d-b < 1.16:
                        b, d = e[1], e[4]
                    if c_-a < .44:
                        a, c_ = e[0], e[3]
                self.quad((r, n), a, b, c_, d, dg, self.names[self.look[mine[k]]])
                totals['panes'] += 1
            for k in np.flatnonzero(kinds == 'blind'):
                if shown[k] is None:
                    continue
                x0, y0, x1, y1 = shown[k]
                self.quad((r, n), xs[x0], ys[y0], xs[x1], ys[y1], dg+.035, self.names[self.look[mine[k]]])
                totals['blinds'] += 1
            for k in strips:
                e = rect[k]
                if min(e[3]-e[0], e[4]-e[1]) < thin:
                    continue
                self.quad((r, n), e[0], e[1], e[3], e[4], max(dg+.065, min(e[5], dg+.08)), self.names[self.look[mine[k]]])
                totals['strips'] += 1
            self.used[mine] = True
            for i in mine:
                self.out[self.of[i]] = True
            for y0, x0, y1, x1 in plates:
                self.stand.append(([r*a+UP*b+n*dg for a, b in ((xs[x0], ys[y0]), (xs[x1], ys[y0]), (xs[x1], ys[y1]), (xs[x0], ys[y1]))], n, STAND))
            totals['sheets'] += 1
        if note:
            print(self.code, 'windows', totals)

    def rails(self, *looks, bar=.17, thin=.012, panes='clear', merge=.12, every=1, least=0, sides=False):
        """bars that stand free: one face each, turned as the pane beside them or along the row; panes side by side as one"""
        chosen = [i for i in range(self.count) if self.look[i] in self.looks(*looks) and not self.used[i]]
        normals, places, sum_ = [], [], [0, 0]
        if panes:
            glass = [i for i in range(self.count) if self.look[i] in self.looks(panes) and not self.used[i]]
            for r, n, ids, box in self.sheets(glass, merge, .06):
                centre = (self.lo[ids]+self.hi[ids]).mean(0)/2
                out = n if n@(centre-np.array([(self.lo[:, k].min()+self.hi[:, k].max())/2 for k in range(3)])) > 0 else -n
                if out@n < 0:
                    r, n = -r, -n
                    box = np.array([self.extent(i, r, n) for i in ids])
                look = self.names[self.look[ids[0]]]
                xs, ix = snap(np.r_[box[:, 0], box[:, 3]], .06)
                ys, iy = snap(np.r_[box[:, 1], box[:, 4]], .06)
                g = np.zeros((len(ys), len(xs)), bool)
                for a, b, _, c, d, _ in box:
                    g[iy(b):iy(d), ix(a):ix(c)] = True
                for y in range(len(ys)):  # close the joints between them
                    q = np.flatnonzero(g[y])
                    for a, b in zip(q, q[1:]):
                        if b-a > 1 and xs[b]-xs[a+1] < merge:
                            g[y, a:b] = True
                d = np.median(box[:, 2]+box[:, 5])/2
                for y0, x0, y1, x1 in rectangles(g):
                    self.quad((r, n), xs[x0], ys[y0], xs[x1], ys[y1], d, look)
                    sum_[0] += 1
                normals += [n]*len(ids)
                places += list((self.lo[ids]+self.hi[ids])/2)
                self.used[ids] = True
                for i in ids:
                    self.out[self.of[i]] = True
        normals, places = np.array(normals), np.array(places)
        flat, posts = [], []
        for i in chosen:
            p = self.P[self.of[i]].reshape(-1, 3)
            w = p.max(0)-p.min(0)
            q = p[:, [0, 2]]-p[:, [0, 2]].mean(0)
            s, v = np.linalg.eigh(q.T@q)
            along = np.array([v[0, 1], 0, v[1, 1]])
            long_ = np.ptp(p@along)
            side = np.cross(UP, along)
            wide = np.ptp(p@side)
            if long_ < bar and w[1] > bar:
                posts.append((i, p))
            elif wide < bar and w[1] < bar and long_ > bar:
                flat.append((i, p, along, side))
        middle = np.array([p.mean(0) for _, p, _, _ in flat]) if flat else np.zeros((0, 3))
        lines = {}
        for i, p, along, side in flat:
            c = p.mean(0)
            if len(places):
                k = np.argmin(((places-c)**2).sum(1))
                if abs(normals[k]@side) > .9 and normals[k]@side < 0:
                    side = -side
            r = np.cross(UP, side)
            d, y0, y1 = (p@side).max(), p[:, 1].min(), p[:, 1].max()
            key = tuple(np.round([*(side/.02), d/.03, y0/.03, y1/.03]).astype(int))+(self.look[i],)
            lines.setdefault(key, []).append(((p@r).min(), (p@r).max(), i, side, d, y0, y1))
        for key, some in lines.items():
            some.sort(key=lambda x: x[0])
            run = None
            for a, b, i, side, d, y0, y1 in some+[(1e9, 1e9, None, None, 0, 0, 0)]:
                if run and a < run[1]+.15:
                    run[1] = max(run[1], b)
                    run[2].append(i)
                    continue
                if run and run[5]-run[4] >= thin and run[1]-run[0] > least:
                    self.quad((np.cross(UP, run[3]), run[3]), run[0], run[4], run[1], run[5], run[6], self.names[key[-1]])
                    sum_[1] += 1
                run = [a, b, [i], side, y0, y1, d]
        posts.sort(key=lambda x: tuple(np.round(x[1].mean(0), 1)))
        for k, (i, p) in enumerate(posts):
            c = p.mean(0)
            n = None
            if len(places):
                q = ((places-c)**2).sum(1)
                j = np.argmin(q)
                n = normals[j] if q[j] < 4 else None
            if n is None and len(middle):
                q = ((middle-c)**2).sum(1)
                n = flat[np.argmin(q)][3]
            if n is None:
                n = np.array([1., 0, 0])
            r = np.cross(UP, n)
            if k % every == 0:
                self.quad((r, n), (p@r).min(), p[:, 1].min(), (p@r).max(), p[:, 1].max(), (p@n).max()+.01, self.names[self.look[i]])
                sum_[1] += 1
            if sides:
                self.quad((-n, r), (p@-n).min(), p[:, 1].min(), (p@-n).max(), p[:, 1].max(), (p@r).max(), self.names[self.look[i]])
                self.quad((n, -r), (p@n).min(), p[:, 1].min(), (p@n).max(), p[:, 1].max(), -(p@r).min(), self.names[self.look[i]])
        for i in [i for i, _ in posts]+[f[0] for f in flat]:
            self.used[i] = True
            self.out[self.of[i]] = True
        print(self.code, 'rails: %d panes, %d strips from %d bars' % (*sum_, len(posts)+len(flat)))

    def done(self, change=None):
        """first run: the near version without the parts built here; second: the far version with them"""
        if not self.end:
            keep = ~self.out
            save(self.folder+'/base.glb', self.P[keep], self.N[keep], self.M[keep], self.names, self.stand, self.code)
            return
        P, N, M, names = load(self.folder+'/far.glb')
        keep = np.array([not names[m].startswith(STAND) for m in M])
        # What the tool stretched over the hole of a slope goes.
        c = np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0])
        c /= np.maximum(np.linalg.norm(c, axis=1), 1e-12)[:, None]
        for p, n in self.roofs:
            d = (P-p[0])@n
            m, r = P.mean(1), np.roll(p, -1, 0)-p
            inside = np.all([np.cross(e, m-q)@n > -.05 for e, q in zip(r, p)], 0) if np.cross(r[0], r[1])@n > 0 else np.all([np.cross(e, m-q)@n < .05 for e, q in zip(r, p)], 0)
            keep &= ~((c@n > .97) & (np.abs(d).max(1) < .2) & (d.max(1) < .005) & inside)
            # A soffit that was moved up through the slope goes back below it.
            low = (c@n < -.97) & (d.max(1) > -.02) & (np.abs(d).max(1) < .3) & inside
            P[low] -= n*np.maximum(d[low]+.03, 0)[..., None]
        if change:
            keep &= change(P, N, M, names)
        save(self.folder+'/'+self.code+'.glb', P[keep], N[keep], M[keep], names, self.faces, self.code)


def linear(c):
    return (c/255)**2.2


def save(path, P, N, M, names, faces, name):
    """through Blender: one mesh, a material for each look"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    names = list(names)
    # Places on 1/64 m, the tool has 1/128, and floor upon floor: that packs well.
    def place(p):
        p = np.array(p)
        k = 128 if np.ptp(p, axis=0).max() < .7 else 64
        return np.round(p*k)/k
    faces = sorted([(place(p), n, look) for p, n, look in faces],
                   key=lambda f: (f[2], *np.round(f[1], 1).tolist(), len(f[0]), round(float(f[0][0]@np.cross(UP, f[1])), 1), float(f[0][0][1])))
    for _, _, look in faces:
        if look not in names:
            names.append(look)
    T = len(P)
    places, inverse = np.unique(np.round(np.c_[P.reshape(-1, 3), N.reshape(-1, 3), np.repeat(M, 3)], 6), axis=0, return_inverse=True)
    points = [tuple(q) for q in places[:, :3]]
    polygons = [tuple(t) for t in inverse.reshape(-1, 3)]
    # Blender stops at an edge that more than two faces of one turn share: these faces get corners of their own.
    edges = {}
    for k, (a, b, c) in enumerate(polygons):
        if any(e in edges for e in ((a, b), (b, c), (c, a))) or len({a, b, c}) < 3 or any(q in edges for q in [tuple(sorted((a, b, c)))]):
            polygons[k] = tuple(range(len(points), len(points)+3))
            points += [points[a], points[b], points[c]]
        else:
            edges.update({(a, b): k, (b, c): k, (c, a): k, tuple(sorted((a, b, c))): k})
    normals = N.reshape(-1, 3).tolist()
    of = M.tolist()
    for p, n, look in faces:
        k = len(points)
        points += [tuple(q) for q in p]
        for i in range(2, len(p)):
            if np.linalg.norm(np.cross(p[i-1]-p[0], p[i]-p[0])) < 1e-6:
                continue
            polygons.append((k, k+i-1, k+i))
            normals += [list(n)]*3
            of.append(names.index(look))
    swap = lambda q: (q[0], -q[2], q[1])
    m = bpy.data.meshes.new(name)
    m.from_pydata([swap(q) for q in points], [], polygons)
    for look in names:
        a = bpy.data.materials.new(look)
        a.use_nodes = True
        n = a.node_tree.nodes['Principled BSDF']
        ink = look.split()[1]
        n.inputs['Base Color'].default_value = (*[linear(int(ink[i:i+2], 16)) for i in (0, 2, 4)], 1)
        n.inputs['Roughness'].default_value = .1 if look.startswith('glass') else .8
        m.materials.append(a)
    m.polygons.foreach_set('material_index', of)
    m.normals_split_custom_set([swap(n) for n in normals])
    m.update()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_normals=True, export_materials='EXPORT',
                              export_texcoords=False, export_animations=False, export_skins=False, export_morph=False)
    print(name, T, '+', len(polygons)-T, 'triangles in', path)
