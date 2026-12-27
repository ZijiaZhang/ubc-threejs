"""Far versions of buildings by hand, in Blender.

    blender -b --factory-startup -P hand/<CODE>/make.py -- <near.glb> <start.glb> <out.glb>

A script opens the near version and a start (the far version of the tool), throws away what is wrong in it and
puts in what is missing, as few clean faces. All places are in the building's own metres as in "bounds" of
index.json: x, y up, z. What helps:

    b.bars(...)    thin and flat things of the near version that the start has lost: mullions, frames, sills,
                   rails, bands. Each becomes one flat face, and one face for all of them that stand in a line:
                   a mullion runs through behind the floors.
    b.take(...)    faces of the near version as they are
    b.box, b.quad  new ones
    b.drop(...)    faces of the start that go
"""
import json
import pickle
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

CLASSES = 'plaster', 'glass', 'metal', 'roof', 'masonry', 'timber', 'granite', 'brick'
LINEAR = (np.arange(256)/255)**2.2
LIGHT = np.array([.45, .75, .5])/np.linalg.norm([.45, .75, .5])


def tone(x):
    return 255*np.clip(x/(x+.6)*1.35, 0, 1)**(1/2.2)


def shade(ink, kind, n, to):
    """what tools/lod/look.mjs says: ink linear (m, 3), kind (m), normal and the direction to the eye (m, 3)"""
    n = np.where((n*to).sum(1, keepdims=True) < 0, -n, n)
    s, a = np.maximum(0, n@LIGHT)[:, None], (.65+.35*n[:, 1])[:, None]
    solid = tone(ink*(a*[.42, .47, .55]+s*[1.25, 1.15, 1]))
    f = (n*to).sum(1)
    up = np.clip((2*f*n[:, 1]-to[:, 1]+.05)/.45, 0, 1)
    k, m = (up*up*(3-2*up))[:, None], (.25+.6*(1-np.minimum(1, abs(f)))**3)[:, None]
    glass = tone(ink*.6*(1-m)+m*([.13, .14, .13]+k*[.37, .48, .65]))
    return np.where((kind == 1)[:, None], glass, solid)


def tidy():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def open_glb(path):
    """p, n per vertex, triangles, material name per triangle"""
    tidy()
    bpy.ops.import_scene.gltf(filepath=path, merge_vertices=False)
    P, N, T, M, base = [], [], [], [], 0
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        me, m = o.data, np.array(o.matrix_world)
        assert np.allclose(m, np.eye(4)), 'turned'
        p = np.zeros(3*len(me.vertices), 'f4')
        me.vertices.foreach_get('co', p)
        p = p.reshape(-1, 3)
        me.calc_loop_triangles()
        t = np.zeros(3*len(me.polygons), 'i4')
        assert len(me.loops) == len(t)
        me.loops.foreach_get('vertex_index', t)
        c = np.zeros(3*len(me.loops), 'f4')
        me.corner_normals.foreach_get('vector', c)
        n = np.zeros_like(p)
        n[t] = c.reshape(-1, 3)
        i = np.zeros(len(me.polygons), 'i4')
        me.polygons.foreach_get('material_index', i)
        names = [s.material.name for s in o.material_slots]
        P.append(p[:, [0, 2, 1]]*[1, 1, -1])
        N.append(n[:, [0, 2, 1]]*[1, 1, -1])
        T.append(t.reshape(-1, 3)+base)
        M += [names[k] for k in i]
        base += len(p)
    return np.concatenate(P), np.concatenate(N), np.concatenate(T), np.array(M)


class Soup:
    """triangles with their looks, and rays against them"""
    def __init__(self, p, n, t, m):
        self.p, self.n, self.t, self.m = p, n, t, m
        look = {k: self.read(k) for k in set(m)}
        self.kind = np.array([look[k][0] for k in m], 'i4')
        self.hex = np.array([look[k][1] for k in m]).reshape(-1, 3)
        self.clear = np.array([look[k][2] for k in m])
        self.corners = p[t]
        c = np.cross(self.corners[:, 1]-self.corners[:, 0], self.corners[:, 2]-self.corners[:, 0])
        l = np.linalg.norm(c, axis=1)
        self.area = l/2
        self.face = c/np.maximum(l, 1e-12)[:, None]
        # the side that the normals show
        turn = (self.face*n[t].mean(1)).sum(1) < 0
        self.face[turn] *= -1
        solid = np.flatnonzero(~self.clear & (self.area > 1e-9))
        self.solid = solid
        self.tree = BVHTree.FromPolygons([Vector(q) for q in p], t[solid].tolist())

    @staticmethod
    def read(name):
        words = name.lower().split()
        h = words[1][:6]
        return CLASSES.index(words[0]), [int(h[i:i+2], 16) for i in (0, 2, 4)], len(words) > 2

    def hit(self, o, d, far=1e4):
        _, _, i, at = self.tree.ray_cast(Vector(o), Vector(d), far)
        return (-1, far) if i is None else (self.solid[i], at)


def sides(s):
    """coplanar connected triangles of one look: number per triangle"""
    n, key = len(s.t), {}
    plane = np.concatenate([np.rint(s.face*40), np.rint((s.face*s.corners[:, 0]).sum(1)*200)[:, None]], 1).astype('i8')
    look = {k: i for i, k in enumerate(sorted(set(s.m)))}
    up = np.arange(n)

    def find(x):
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x
    q = np.rint(s.corners*2000).astype('i8')
    for t in range(n):
        if s.area[t] < 1e-7:
            continue
        a = (look[s.m[t]], *plane[t])
        for k in range(3):
            b = a+tuple(q[t, k])
            if b in key:
                up[find(t)] = find(key[b])
            else:
                key[b] = t
    return np.array([find(t) for t in range(n)])


def rectangle(points, n):
    """centre, long direction, half length, half width, share that is filled is left to the caller"""
    e = points[:, None]-points[None]
    e = e.reshape(-1, 3)
    l = np.linalg.norm(e, axis=1)
    e = e[l > .3*l.max()]/l[l > .3*l.max()][:, None]
    best = None
    for u in np.unique(np.rint(e*500)/500, axis=0)[:60]:
        u = u-n*(u@n)
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        a, b = points@u, points@v
        size = np.ptp(a)*np.ptp(b)
        if best is None or size < best[0]:
            best = size, u, v, (a.min()+a.max())/2, (b.min()+b.max())/2, np.ptp(a)/2, np.ptp(b)/2
    size, u, v, a, b, h, w = best
    if w > h:
        u, v, a, b, h, w = v, -u, b, -a, w, h
    if u[np.argmax(abs(u))] < 0:
        u, a, v, b = -u, -a, -v, -b
    return size, u, v, a, b, h, w


class Building:
    def __init__(self, near=None, start=None):
        a = sys.argv[sys.argv.index('--')+1:]
        self.out = a[2]
        self.near, self.far = Soup(*open_glb(a[0])), Soup(*open_glb(a[1]))
        self.gone = np.zeros(len(self.far.t), bool)
        self.order = np.array(json.loads(Path(a[1]).with_suffix('.json').read_text()))
        self.new = []
        self.middle = (self.near.p.max(0)+self.near.p.min(0))*[1, 0, 1]
        self.count = len(self.far.t)
        print('near', len(self.near.t), 'start', self.count)

    # -- what goes and what comes ------------------------------------------------------------------------------
    def inside(self, s, box, part=1.):
        lo, hi = np.array(box[:3]), np.array(box[3:])
        q = ((s.corners > lo) & (s.corners < hi)).all(2)
        return q.all(1) if part == 1 else q.any(1)

    def drop(self, mask, why=''):
        mask = mask & ~self.gone
        self.gone |= mask
        print('  dropped', int(mask.sum()), why)

    def quad(self, points, look, normal=None):
        """points round the edge, look "metal 9aa0a4" """
        points = np.array(points, float)
        n = np.cross(points[1]-points[0], points[2]-points[0])
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(points[2]-points[0], points[3]-points[0])
        n /= np.linalg.norm(n)
        if normal is not None and n@np.array(normal) < 0:
            points, n = points[::-1], -n
        self.new.append((points, n, look))

    def box(self, lo, hi, look, u=(1, 0, 0), faces='xXYzZ', origin=(0, 0, 0)):
        """a box along u (level) and up; lo and hi along u, up and across. faces: xX ends, yY below and top, zZ front"""
        u = np.array(u, float)
        u /= np.linalg.norm(u)
        y, w, o = np.array([0, 1., 0]), np.cross(u, [0, 1., 0]), np.array(origin, float)
        at = lambda a, b, c: o+a*u+b*y+c*w
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        F = {'x': ([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], -u),
             'X': ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], u),
             'y': ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], -y),
             'Y': ([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], y),
             'z': ([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], -w),
             'Z': ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], w)}
        for f in faces:
            self.quad([at(*q) for q in F[f][0]], look, F[f][1])

    def take(self, mask, look=None, up=0.):
        """near faces as they are, moved out by up"""
        s = self.near
        for t in np.flatnonzero(mask):
            self.new.append((s.corners[t]+up*s.face[t], s.face[t].copy(), look or s.m[t].split(' clear')[0]))
        print('  taken', int(mask.sum()), 'near faces')

    def paint(self, mask, look):
        """triangles of the start in another colour"""
        mask = mask & ~self.gone
        for t in np.flatnonzero(mask):
            self.new.append((self.far.corners[t], self.far.face[t].copy(), look))
        self.gone |= mask
        print('  painted', int(mask.sum()), look)

    def ink(self, points, n, up=.6, deep=.25, grid=24):
        """mean colour of what the near version shows on the way to a quad"""
        p, n = np.array(points, float), np.array(n, float)/np.linalg.norm(n)
        w = (np.arange(grid)+.5)/grid
        sums, count = np.zeros(3), 0
        for a in w:
            for b in w:
                q = (1-a)*(1-b)*p[0]+a*(1-b)*p[1]+a*b*p[2]+(1-a)*b*p[3]
                t, _ = self.near.hit(q+up*n, -n, up+deep)
                if t >= 0:
                    sums += LINEAR[self.near.hex[t]]
                    count += 1
        return ''.join('%02x' % int(round(x)) for x in (sums/max(1, count))**(1/2.2)*255)

    def slim(self, wide=.2, colour=None, kind=None):
        """triangles of the start no wider than that"""
        s = self.far
        e = np.linalg.norm(s.corners-np.roll(s.corners, 1, 1), axis=2).max(1)
        m = (2*s.area/np.maximum(e, 1e-9) < wide) & ~s.clear
        if colour is not None:
            m &= self.like(s, colour)
        if kind is not None:
            m &= s.kind == CLASSES.index(kind)
        return m

    @staticmethod
    def like(s, colour, near=24):
        want = [[int(c[i:i+2], 16) for i in (0, 2, 4)] for c in ([colour] if isinstance(colour, str) else colour)]
        return np.min([abs(s.hex-w).sum(1) for w in want], 0) <= near

    def pieces(self, colour=None, box=None, s=None):
        """lists of the connected triangles of one look"""
        s = s or self.near
        m = np.ones(len(s.t), bool)
        if colour is not None:
            m &= self.like(s, colour, 3)
        if box is not None:
            m &= self.inside(s, box, 0)
        ids, up, key = np.flatnonzero(m), {}, {}

        def find(x):
            while up[x] != x:
                up[x] = up[up[x]]
                x = up[x]
            return x
        q = np.rint(s.corners*2000).astype('i8')
        for t in ids:
            up[t] = t
            for k in range(3):
                b = (s.m[t], *q[t, k])
                if b in key:
                    up[find(t)] = find(key[b])
                else:
                    key[b] = t
        out = {}
        for t in ids:
            out.setdefault(find(t), []).append(t)
        return list(out.values())

    def tubes(self, colour, box=None, normal=None, wide=1., long=.3, slim=.2):
        """rods and tubes of the near version as one flat strip each, square to normal or to the outside"""
        n0 = len(self.new)
        for list_ in self.pieces(colour, box):
            c = self.near.corners[list_].reshape(-1, 3)
            o = c.mean(0)
            _, d, v = np.linalg.svd(c-o, full_matrices=False)
            a, w = (c-o)@v[0], np.ptp((c-o)@v[1])
            if np.ptp(a) < long or w > slim:
                continue
            n = np.array(normal, float) if normal is not None else o*[1, 0, 1]
            n = n-v[0]*(n@v[0])
            n /= np.linalg.norm(n)
            x, e = np.cross(v[0], n), o+v[0]*(a.max()+a.min())/2
            h, w = np.ptp(a)/2*v[0], w/2*wide*x
            self.quad([e-h-w, e+h-w, e+h+w, e-h+w], self.near.m[list_[0]], n)
        print('  ', len(self.new)-n0, 'tubes')

    def letters(self, colour, box=None, normal=None, least=.05, up=.0):
        """each letter of a sign as one block of its height and its ink"""
        s, n0 = self.near, len(self.new)
        for list_ in self.pieces(colour, box):
            c = s.corners[list_].reshape(-1, 3)
            if normal is None:
                # the way most of the letter faces
                f = s.face[list_]
                n = f[np.argmax(((f@f.T > .98)*s.area[list_]).sum(1))]*[1, 0, 1]
                n = n if n@(c.mean(0)-self.middle) > 0 else -n
            else:
                n = np.array(normal, float)
            n = n/np.linalg.norm(n)
            x = np.cross([0, 1., 0], n)
            x /= np.linalg.norm(x)
            y = np.cross(n, x)
            front = s.area[list_][s.face[list_]@n > .8].sum()
            a, b, at = c@x, c@y, (c@n).max()+up
            h, w = np.ptp(b), np.ptp(a)
            if max(h, w) < least or not front:
                continue
            o, w = (a.max()+a.min())/2, min(w, front/h)
            self.quad([i*x+j*y+at*n for i, j in ((o-w/2, b.min()), (o+w/2, b.min()), (o+w/2, b.max()), (o-w/2, b.max()))], s.m[list_[0]], n)
        print('  ', len(self.new)-n0, 'letters')

    def band(self, p, q, y0, y1, out, look='masonry', deep=.12, tops=False):
        """a strip of a wall from p to q (x, z), y0 and y1 at p and q, out metres before that line on the outside; the
        colour is the mean of what the near version shows there"""
        p, q = np.array([p[0], 0, p[1]], float), np.array([q[0], 0, q[1]], float)
        n = np.cross([0, 1., 0], q-p)
        n /= np.linalg.norm(n)
        if n@(p+q-self.middle) < 0:
            n = -n
        up = np.array([0, 1., 0])
        c = [p+y0[0]*up, q+y0[1]*up, q+y1[1]*up, p+y1[0]*up]
        ink = self.ink(c, n, deep=deep) if len(look.split()) < 2 else look.split()[1]
        c = [x+out*n for x in c]
        self.quad(c, look.split()[0]+' '+ink, n)
        if tops:
            self.quad([c[3], c[2], c[2]-out*n, c[3]-out*n], look.split()[0]+' '+ink, up)
        print('   band', ink)

    def sheet(self, colour, o, u, stations, across=2, look=None, up=.01):
        """a bed or a mat along a line from o (x, z) in direction u: its height from above at the stations (metres)"""
        s = self.near
        m = self.like(s, colour, 6)
        c = s.corners[m].reshape(-1, 3)
        u = np.array([u[0], 0, u[1]], float)/np.hypot(*u)
        w, o = np.cross(u, [0, 1., 0]), np.array([o[0], 0, o[1]], float)
        a, b = (c-o)@u, (c-o)@w
        own = set(np.flatnonzero(m))
        rows = []
        for i, x in enumerate(stations):
            g = .5*max(.4, min(abs(x-stations[k]) for k in (max(0, i-1), min(len(stations)-1, i+1)) if k != i))
            near = abs(a-x) < g
            lo, hi, row = b[near].min(), b[near].max(), []
            for k in range(across+1):
                d = lo+(hi-lo)*k/across
                at = near & (abs(b-d) < max(.12, (hi-lo)/across/3))
                y = np.quantile(c[at, 1], .8) if at.any() else c[near, 1].mean()
                row.append(o+x*u+d*w+(y+up)*np.array([0, 1., 0]))
            rows.append(row)
        for r, q in zip(rows, rows[1:]):
            for k in range(across):
                self.quad([r[k], q[k], q[k+1]], look or 'metal '+colour, [0, 1, 0])
                self.quad([r[k], q[k+1], r[k+1]], look or 'metal '+colour, [0, 1, 0])
        print('   sheet of', len(rows), 'rows', len(own), 'near')

    def courses(self, p, q, y0, y1, out, looks, course=.185, share=.3, long=(.6, 2.2), seed=1):
        """a wall of rubble from p to q (x, z): stones of other shades here and there, joined along the courses"""
        d = np.random.default_rng(seed)
        p, q = np.array([p[0], 0, p[1]], float), np.array([q[0], 0, q[1]], float)
        l = np.linalg.norm(q-p)
        u, up = (q-p)/l, np.array([0, 1., 0])
        n = np.cross(up, u)
        n = n if n@(p+q-self.middle) > 0 else -n
        n0 = len(self.new)
        for i in range(int((y1-y0)/course)):
            x = d.uniform(0, long[1]/share)-long[1]
            while x < l:
                w = d.uniform(*long)
                a, b = max(0, x), min(l, x+w)
                if b-a > .3:
                    o = p+(y0+i*course)*up+out*n
                    self.quad([o+a*u, o+b*u, o+b*u+course*up, o+a*u+course*up], looks[d.integers(len(looks))], n)
                x += w+d.uniform(.4, 1.6)*(1/share-1)*sum(long)/2
        print('  ', len(self.new)-n0, 'stones')

    def trim(self, most=.13, tint=70, least=.015):
        """Frames for nothing: a pane ends where near by its frame begins, if what stands behind it in the far version
        has the colour of the frame. The four corners stay in their order, so the room behind the pane stays."""
        s, near = self.far, self.near
        glass = s.kind == 1
        uses = np.bincount(s.t[~self.gone].ravel(), minlength=len(s.p))
        solid = np.flatnonzero(~glass & ~self.gone & (s.area > 1e-9))
        behind = BVHTree.FromPolygons([Vector(q) for q in s.p], s.t[solid].tolist())
        panes = moved = 0
        k = 0
        while k+1 < len(s.t):
            a, b, c = s.t[k]
            if self.gone[k] or self.gone[k+1] or not glass[k] or not glass[k+1] or s.t[k+1][0] != a or s.t[k+1][1] != c or uses[a] != 2 or uses[c] != 2:
                k += 1
                continue
            d, n = s.t[k+1][2], s.face[k]
            ids = [a, b, c, d]
            q = s.p[ids]
            k += 2
            if abs(n[1]) > .05 or min(np.linalg.norm(q[1]-q[0]), np.linalg.norm(q[2]-q[1])) < 3*least or abs((q[1]-q[0])@(q[2]-q[1])) > 1e-3:
                continue
            panes += 1
            mid, shift = q.mean(0), np.zeros((4, 3))
            for e in range(4):
                i, j = e, (e+1) % 4
                m = (q[i]+q[j])/2-mid
                half = np.linalg.norm(m)
                m /= half
                deep = []
                for w in (.2, .35, .5, .65, .8):
                    at = q[i]*(1-w)+q[j]*w
                    for x in np.arange(.005, min(most, .4*half), .01):
                        t, _ = near.hit(at-x*m+.5*n, -n, .6)
                        if t < 0 or near.kind[t] == 1:
                            break
                        if x < .01:
                            ink = near.hex[t]
                    else:
                        x = 0
                    # one that lies free gives x = .005
                    if x > .01:
                        hit = behind.ray_cast(Vector(at-x/2*m-.002*n), Vector(-n), .5)
                        if hit[2] is not None and abs(s.hex[solid[hit[2]]]-ink).sum() <= tint:
                            deep.append(x)
                            continue
                    deep.append(0)
                x = np.median(deep)
                if x >= least:
                    shift[i] -= x*m
                    shift[j] -= x*m
                    moved += 1
            if shift.any():
                r = q+shift
                # what was equal stays equal to the last bit
                for v in range(3):
                    for i in range(4):
                        for j in range(i):
                            if q[i, v] == q[j, v]:
                                r[i, v] = r[j, v]
                s.p[ids] = r
        s.corners = s.p[s.t]
        print('  ', panes, 'panes,', moved, 'sides drawn in')

    def panes(self, mask, up=.0):
        """panes of the near version that the start has lost, the corners in their order"""
        s, far, n0 = self.near, self.stage(), len(self.new)
        for k in np.flatnonzero(mask[:-1] & mask[1:]):
            a, b, c = s.t[k]
            if s.t[k+1][0] != a or s.t[k+1][1] != c:
                continue
            q, n = s.p[[a, b, c, s.t[k+1][2]]], s.face[k]
            t, _ = far.hit(q.mean(0)+.1*n, -n, .3)
            if t >= 0 and far.kind[t] == 1:
                continue
            self.new.append((q+up*n, n.copy(), s.m[k]))
        print('  ', len(self.new)-n0, 'panes')

    def fins(self, colour, every=2, tall=.6, deeper=0., box=None, apart=.8):
        """upright ribs of a siding: one face square to the wall for so many of them, seen from the side"""
        up, ribs, n0 = np.array([0, 1., 0]), [], len(self.new)
        for list_ in self.pieces(colour, box):
            c = self.near.corners[list_].reshape(-1, 3)
            e = np.ptp(c, 0)
            if e[1] > tall and max(e[0], e[2]) < .3:
                ribs.append((c, (c.min(0)+c.max(0))/2*[1, 0, 1]))
        at = np.array([r[1] for r in ribs])
        for i, (c, m) in enumerate(ribs):
            d = np.linalg.norm(at-m, axis=1)
            d[d < .05] = 9
            j = np.argmin(d)
            if d[j] > apart:
                continue
            u = (at[j]-m)/d[j]
            u = u if u[0]+.01*u[2] > 0 else -u
            if round(float(m@u)/d[j]) % every:
                continue
            n = np.cross(u, up)
            y0, y1 = c[:, 1].min(), c[:, 1].max()
            o = m+(y0+y1)/2*up
            if self.near.hit(o+.2*n, n, 3.)[1] < self.near.hit(o-.2*n, -n, 3.)[1]:
                n = -n
            a = (c-m)@n
            f, g = m+a.min()*n, m+(a.max()+deeper)*n
            self.quad([f+y0*up, g+y0*up, g+y1*up, f+y1*up], 'metal '+colour, u)
        print('  ', len(ribs), 'ribs,', len(self.new)-n0, 'fins')

    def merge_clear(self, gap=.06, cell=.03):
        """small see-through panes in one plane as few large ones"""
        s = self.far
        ids = np.flatnonzero(s.clear & ~self.gone)
        left, made, count = list(ids), 0, 0
        while left:
            t = max(left, key=lambda t: s.area[t])
            n, at = s.face[t], s.face[t]@s.corners[t, 0]
            L = np.array(left)
            same = (s.m[L] == s.m[t]) & (abs((s.corners[L]@n)-at) < .004).all(1) & (s.face[L]@n > .99)
            part, left = L[same], list(L[~same])
            u = np.cross([0, 1., 0], n) if abs(n[1]) < .95 else np.array([1., 0, 0])
            u /= np.linalg.norm(u)
            v = np.cross(n, u)
            P = np.stack([s.corners[part]@u, s.corners[part]@v], 2)
            lo = P.reshape(-1, 2).min(0)-4*cell
            W, H = (np.ceil((P.reshape(-1, 2).max(0)-lo)/cell)+4).astype(int)
            on = np.zeros((H, W), bool)
            for p in P:
                q = (p-lo)/cell
                x0, y0 = np.floor(q.min(0)).astype(int)
                x1, y1 = np.ceil(q.max(0)).astype(int)+1
                X, Y = np.meshgrid(np.arange(x0, x1)+.5, np.arange(y0, y1)+.5)
                e = [(q[(k+1) % 3]-q[k]) for k in range(3)]
                z = np.array([e[k][0]*(Y-q[k][1])-e[k][1]*(X-q[k][0]) for k in range(3)])
                on[y0:y1, x0:x1] |= (z >= -1e-6).all(0) | (z <= 1e-6).all(0)
            r = int(np.ceil(gap/cell/2))
            for grow in (True, False):
                for ax in (0, 1):
                    m = on.copy()
                    for k in range(1, r+1):
                        for sign in (1, -1):
                            m = m | np.roll(on, sign*k, ax) if grow else m & np.roll(on, sign*k, ax)
                    on = m
            new, fan = [], 0
            if on.sum() > .5*len(part):
                # rows with the same ends stay together, sloping ends make trapezoids
                spans = []
                for y in range(H):
                    d = np.flatnonzero(np.diff(np.concatenate([[0], on[y].astype(int), [0]])))
                    spans.append([tuple(d[i:i+2]) for i in range(0, len(d), 2)])
                open_ = []
                for y in range(H+1):
                    here, nxt = list(spans[y]) if y < H else [], []
                    for b in open_:
                        ok = None
                        for a in here:
                            k = y-b['y0']
                            line = lambda e: b['a'][0][e]+(b['a'][-1][e]-b['a'][0][e])*k/max(1, k-1)
                            if k < 3 and max(abs(a[0]-b['a'][-1][0]), abs(a[1]-b['a'][-1][1])) < 6 or k >= 3 and max(abs(a[0]-line(0)), abs(a[1]-line(1))) <= 1.6:
                                ok = a
                                break
                        if ok:
                            here.remove(ok)
                            b['a'].append(ok)
                            nxt.append(b)
                        else:
                            new.append((b['y0'], y, b['a'][0], b['a'][-1]))
                    nxt += [dict(y0=y, a=[a]) for a in here]
                    open_ = nxt
            if new and 2*len(new) < len(part):
                self.gone[part] = True
                X, Y = (np.unique(np.rint(P[:, :, k].ravel()*1e3)/1e3) for k in (0, 1))
                snap = lambda q, L: L[np.argmin(abs(L-q))] if abs(L-q).min() < 1.3*cell else q
                for y0, y1, a, b in new:
                    c = [(a[0], y0), (a[1], y0), (b[1], y1), (b[0], y1)]
                    c = [(snap(q*cell+lo[0], X), snap(w*cell+lo[1], Y)) for q, w in c]
                    self.quad([x*u+y*v+at*n for x, y in c], s.m[t], n)
                made += 2*len(new)
                count += len(part)
        print('  clear panes', count, '->', made, 'triangles')

    def blind(self, mask, far=60.):
        """triangles of the start among mask that nobody sees from outside"""
        s, out = self.stage(), np.zeros(len(self.far.t), bool)
        turn = [np.array([np.cos(a)*np.cos(h), np.sin(h), np.sin(a)*np.cos(h)]) for h in (-.25, .1, .6) for a in np.arange(12)*np.pi/6]
        for t in np.flatnonzero(mask & ~self.gone):
            c, seen = self.far.corners[t], False
            for w in ((1/3, 1/3, 1/3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8)):
                o = np.array(w)@c
                for d in turn:
                    side = d@self.far.face[t]
                    if abs(side) < .08:
                        continue
                    if s.hit(o+np.sign(side)*.003*self.far.face[t], d, far)[0] < 0:
                        seen = True
                        break
                if seen:
                    break
            out[t] = not seen
        return out

    # -- what one sees -----------------------------------------------------------------------------------------
    def stage(self):
        """the far version as it stands now"""
        s, keep = self.far, ~self.gone
        p, n, t, m = [s.p], [s.n], [s.t[keep]], [s.m[keep]]
        base = len(s.p)
        for q, normal, look in self.new:
            k = len(q)
            p.append(q)
            n.append(np.tile(normal, (k, 1)))
            t.append(np.array([[0, i-1, i] for i in range(2, k)])+base)
            m.append(np.array([look]*(k-2)))
            base += k
        width = max(x.dtype.itemsize for x in m)//4
        return Soup(np.concatenate(p), np.concatenate(n), np.concatenate(t), np.concatenate([x.astype(f'U{width}') for x in m]))

    def rects(self, long=.35, wide=.35, fill=.9):
        """flat rectangles of the near version"""
        if getattr(self, 'found', None):
            return self.found
        kept = Path(sys.argv[sys.argv.index('--')+1]).with_suffix('.rects')
        if kept.exists():
            self.found = pickle.loads(kept.read_bytes())
            return self.found
        s = self.near
        q = sides(s)
        order = np.argsort(q, kind='stable')
        cuts = np.flatnonzero(np.diff(q[order]))+1
        out = []
        for list_ in np.split(order, cuts):
            size = s.area[list_].sum()
            if size < .004 or s.clear[list_[0]] or len(list_) > 60:
                continue
            c = s.corners[list_].reshape(-1, 3)
            reach = np.ptp(c, 0).max()
            if reach < .1:
                continue
            n = s.face[list_[np.argmax(s.area[list_])]]
            box, u, v, a, b, h, w = rectangle(np.unique(np.rint(c*1e4)/1e4, axis=0), n)
            if size < fill*box or s.kind[list_[0]] == 1 and 2*w > .2:
                continue
            out.append(dict(n=n, u=u, v=v, a=a, b=b, h=h, w=w, at=float((c@n).mean()), ink=s.hex[list_[0]].astype(float), kind=int(s.kind[list_[0]]), area=size))
        self.found = out
        kept.write_bytes(pickle.dumps(out))
        print('  ', len(out), 'rectangles')
        return out

    def bars(self, count, box=None, colour=None, kind=None, long=.35, wide=.3, narrow=.0, gap=.12, tint=40, worth=.004, level=None,
             low=0., proud=.02, ends=True, hidden=True, look=None, pick=None, most=60., facing=None):
        """The rectangles of the near version, up to wide across, that one sees near by and not in the far one, in
        lines, the best first. count: how many at most, each two triangles. box: only there. colour: only those
        within 60 of it, like "9aa0a4". gap: join over so much; hidden: and over any length that stays out of sight.
        tint: how much colours in one line may differ. worth: square metres of a wrong picture for one face."""
        far, near, group = self.stage(), self.near, {}
        want = None if colour is None else [np.array([int(c[i:i+2], 16) for i in (0, 2, 4)]) for c in ([colour] if isinstance(colour, str) else colour)]
        for r in self.rects():
            if 2*r['w'] > wide or 2*r['w'] < narrow or 2*r['h'] < .04 or kind and CLASSES[r['kind']] not in kind:
                continue
            c = r['a']*r['u']+r['b']*r['v']+r['at']*r['n']
            if box is not None and not any((c > b[:3]).all() and (c < b[3:]).all() for b in ([box] if np.ndim(box) == 1 else box)):
                continue
            if want is not None and min(abs(r['ink']-w).sum() for w in want) > 60:
                continue
            if facing is not None and max(r['n']@np.array(f)/np.linalg.norm(f) for f in ([facing] if np.ndim(facing) == 1 else facing)) < .9:
                continue
            if level is not None and (abs(r['u'][1]) < .3) != level:
                continue
            if r['n'][1] < -.8 and low == 0:
                pass
            if pick and not pick(r, c):
                continue
            group.setdefault((r['kind'], *np.rint(r['n']*20).astype(int), *np.rint(r['u']*20).astype(int)), []).append(r)
        lines = []
        for list_ in group.values():
            n, u, v = (list_[0][k] for k in 'nuv')
            for r in list_:
                c = r['a']*r['u']+r['b']*r['v']+r['at']*r['n']
                r['pos'] = c@n, c@v, c@u
            list_.sort(key=lambda r: (round(r['pos'][0]/.03), round(r['pos'][1]/.03), r['pos'][2]))
            left = list_
            while left:
                one, rest = left[0], []
                run = [one]
                for r in left[1:]:
                    if abs(r['pos'][0]-one['pos'][0]) < .02 and abs(r['pos'][1]-one['pos'][1]) < max(.02, .4*one['w']) and .6 < r['w']/one['w'] < 1.7 and abs(r['ink']-one['ink']).sum() <= tint:
                        run.append(r)
                    else:
                        rest.append(r)
                left = rest
                run.sort(key=lambda r: r['pos'][2])
                lines.append((n, u, v, run))
        turn = lambda n, a: np.array([n[0]*np.cos(a)+n[2]*np.sin(a), n[1], n[2]*np.cos(a)-n[0]*np.sin(a)])

        def looks(n):
            if abs(n[1]) > .8:
                return [np.array([x, np.sign(n[1])*.5, z])/np.linalg.norm([1, .5]) for x, z in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            d = [turn(n*[1, 0, 1], a)+[0, y, 0] for a, y in ((-.9, -.2), (-.3, -.25), (.3, .1), (.9, -.2))]
            return [x/np.linalg.norm(x) for x in d]
        made = []
        for n, u, v, run in lines:
            D = looks(n)
            parts = []
            for r in run:
                r['wrong'], r['push'] = self.wrong(near, far, r, n, u, v, D, most)
            # join
            now = None
            for r in run:
                a, b = r['pos'][2]-r['h'], r['pos'][2]+r['h']
                if now and (a-now['b'] <= gap or hidden and self.covered(far, now, a, n, u, v, D)):
                    now['b'] = max(now['b'], b)
                    now['runs'].append(r)
                else:
                    now = dict(a=a, b=b, runs=[r], at=r['pos'][0], v=r['pos'][1])
                    parts.append(now)
            for x in parts:
                # leave the ends away that the far version has
                while len(x['runs']) > 1 and x['runs'][0]['wrong'] < .15*x['runs'][0]['area']:
                    x['runs'].pop(0)
                while len(x['runs']) > 1 and x['runs'][-1]['wrong'] < .15*x['runs'][-1]['area']:
                    x['runs'].pop()
                R = x['runs']
                if x['b']-x['a'] < long and sum(r['area'] for r in R) < 4*worth:
                    continue
                area = np.array([r['area'] for r in R])
                gain = sum(r['wrong'] for r in R)
                if gain < worth:
                    continue
                w = (np.array([r['w'] for r in R])*area).sum()/area.sum()
                ink = ((np.array([LINEAR[r['ink'].astype(int)] for r in R])*area[:, None]).sum(0)/area.sum())**(1/2.2)*255
                made.append((gain, x, R, w, ink, n, u, v))
        made.sort(key=lambda x: -x[0])
        total = 0
        for gain, x, R, w, ink, n, u, v in made[:count]:
            a, b = R[0]['pos'][2]-R[0]['h'], max(r['pos'][2]+r['h'] for r in R)
            at = np.mean([r['pos'][0] for r in R])+max(0, max(r['push'] for r in R)+0)
            c = lambda s, t: s*u+(np.mean([r['pos'][1] for r in R])+t*w)*v+at*n
            self.quad([c(a, -1), c(b, -1), c(b, 1), c(a, 1)], look or CLASSES[R[0]['kind']]+' '+''.join('%02x' % int(round(q)) for q in ink), n)
            total += gain
        print(f'  {min(count, len(made))} of {len(made)} lines, {total:.1f} m2 mended, the last {made[min(count, len(made))-1][0] if made else 0:.4f} m2')
        return made

    def wrong(self, near, far, r, n, u, v, D, most):
        """square metres of a wrong picture in place of r, and how far it has to stand out to lie on top"""
        c, k = r['a']*r['u']+r['b']*r['v']+r['at']*r['n'], max(1, min(7, int(np.ceil(2*r['h']/.5))))
        off, sums, push = 0., 0., 0.
        for i in range(k):
            p = c+r['h']*((2*i+1)/k-1)*r['u']
            for d in D:
                sums += 1
                o = p+.004*n
                t, _ = near.hit(o, d, most)
                if t >= 0:
                    continue
                # the far version from the same eye
                eye = o+min(most, 8.)*d
                f, l = far.hit(eye, -d, 1e3)
                behind = l-min(most, 8.)
                a = shade(LINEAR[r['ink'].astype(int)][None], np.array([r['kind']]), n[None], d[None])[0]
                if f < 0 or behind > 3:
                    off += 1
                    continue
                b = shade(LINEAR[far.hex[f]][None], far.kind[f:f+1], far.face[f][None], d[None])[0]
                e = abs(a-b).sum()
                off += min(2, max(0, (e-25)/50))
                x = -behind*(d@n)+.0
                if -.06 < behind*(d@n) < .018 and far.face[f]@n > .9:
                    push = max(push, .02-behind*(d@n))
        return r['area']*off/sums, min(push, .08)

    def covered(self, far, x, a, n, u, v, D):
        """whether nothing of the way from x to a would be seen"""
        l = a-x['b']
        if l > 6:
            return False
        k = max(2, int(np.ceil(l/.25)))
        for i in range(k):
            p = (x['b']+l*(i+.5)/k)*u+x['v']*v+(x['at']+.003)*n
            for d in D:
                f, at = far.hit(p, d, 3.)
                if f < 0 or far.kind[f] == 1:
                    return False
        return True

    # -- out ---------------------------------------------------------------------------------------------------
    def save(self):
        """One material for each class, the colours on the corners: so the triangles keep the order in which
        neighbours follow each other, and the packed file stays small."""
        # what is new in the order of its walls, along them: that packs better
        def place(q):
            points, n, look = q
            u = np.array([-n[2], 0, n[0]]) if abs(n[1]) < .8 else np.array([1., 0, 0])
            c, e = points.mean(0), np.ptp(points, 0)
            up = e[1] > .7*np.linalg.norm(e)
            return look.split()[0], *np.rint(n*8).astype(int), round(float(c@n)*4), up, *((round(float(c[1])*2), float(c@u)) if up else (round(float(c[1])*20), float(c@u)))
        self.new.sort(key=place)
        s = self.stage()
        old = int((~self.gone).sum())
        order = np.concatenate([np.argsort(self.order[~self.gone], kind='stable'), np.arange(old, len(s.t))])
        s.t, s.m, s.hex = s.t[order], s.m[order], s.hex[order]
        print('  far', self.count, '->', len(s.t), 'triangles')
        tidy()
        used = np.unique(s.t)
        to = np.full(len(s.p), -1)
        to[used] = np.arange(len(used))
        t, p, n, c = to[s.t], s.p[used]*[1, 1, -1], s.n[used]*[1, 1, -1], np.ones((len(used), 4))
        for k in range(3):
            c[t[:, k], :3] = LINEAR[s.hex]
        me = bpy.data.meshes.new('far')
        me.from_pydata(p[:, [0, 2, 1]].tolist(), [], t.tolist())
        names = [' '.join([w[0]]+w[2:]) for w in (m.split() for m in s.m)]
        number = {k: i for i, k in enumerate(sorted(set(names)))}
        for name in number:
            m = bpy.data.materials.new(name)
            m.use_nodes = True
            f = m.node_tree.nodes['Principled BSDF']
            f.inputs['Base Color'].default_value = 1, 1, 1, 1
            m.use_backface_culling = False
            me.materials.append(m)
        me.polygons.foreach_set('material_index', [number[k] for k in names])
        me.polygons.foreach_set('use_smooth', [True]*len(t))
        l = np.linalg.norm(n, axis=1)
        me.normals_split_custom_set_from_vertices((n[:, [0, 2, 1]]/np.maximum(l, 1e-9)[:, None]).tolist())
        layer = me.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')
        layer.data.foreach_set('color', c.ravel())
        me.color_attributes.active_color = layer
        o = bpy.data.objects.new('far', me)
        bpy.context.scene.collection.objects.link(o)
        bpy.ops.export_scene.gltf(filepath=self.out, export_format='GLB', export_yup=True, export_normals=True, export_texcoords=False,
                                  export_animations=False, export_materials='EXPORT', export_vertex_color='ACTIVE', export_all_vertex_colors=False)
