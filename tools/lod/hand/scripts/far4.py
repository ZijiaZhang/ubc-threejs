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
        return CLASSES.index(words[0]), [int(h[i:i+2], 16) for i in (0, 2, 4)], 'clear' in words[2:]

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


def pieces(corners, m):
    """what hangs together and has one look: a number per triangle"""
    q = np.round(corners.reshape(-1, 3)*1024).astype('i8')+[2**18, 2**15, 2**18]
    look = np.unique(m, return_inverse=True)[1]
    key = (((q[:, 0] << 19 | q[:, 2]) << 17 | q[:, 1]) << 8) | np.repeat(look, 3)
    v = np.unique(key, return_inverse=True)[1].reshape(-1, 3)
    at = np.arange(v.max()+1)
    while True:
        low = at[v].min(1)
        new = at.copy()
        np.minimum.at(new, v.ravel(), np.repeat(low, 3))
        new = new[new]
        if (new == at).all():
            return np.unique(at[v[:, 0]], return_inverse=True)[1]
        at = new


def cover(mask):
    """the cells of a mask as few rectangles: i0, j0, i1, j1"""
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


class Building:
    def __init__(self, near=None, start=None):
        a = sys.argv[sys.argv.index('--')+1:]
        self.out = a[2]
        self.near, self.far = Soup(*open_glb(a[0])), Soup(*open_glb(a[1]))
        self.gone = np.zeros(len(self.far.t), bool)
        self.order = np.array(json.loads(Path(a[1]).with_suffix('.json').read_text()))
        self.new = []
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

    def ink(self, look):
        """start faces of one look, or whose look begins so"""
        return np.array([m.startswith(look) for m in self.far.m])

    def paint(self, mask, look):
        """another look for start faces; one word gives the class alone"""
        mask = mask & ~self.gone
        m = self.far.m.astype(object)
        for t in np.flatnonzero(mask):
            m[t] = look if ' ' in look else look+' '+' '.join(m[t].split()[1:])
        s = self.far
        self.far = Soup(s.p, s.n, s.t, np.array(m.tolist()))
        print('  painted', int(mask.sum()), look)

    def thin(self, mask=None, within=.08):
        """Drops one of two faces that stand back to back, the front and the back of a pane or a plate: the page
        draws both sides of a face. The one that looks into the open stays."""
        s = self.far
        at = np.flatnonzero((np.ones(len(s.t), bool) if mask is None else mask) & ~self.gone)
        k = pieces(s.corners[at], s.m[at])
        order = np.argsort(k, kind='stable')
        parts = [at[g] for g in np.split(order, np.flatnonzero(np.diff(k[order]))+1)]
        parts = [t for t in parts if len(t) < 5 and (s.face[t]@s.face[t[0]] > .99).all()]
        lo = np.array([s.corners[t].min((0, 1)) for t in parts])
        hi = np.array([s.corners[t].max((0, 1)) for t in parts])
        n = np.array([s.face[t[0]] for t in parts])
        look = np.array([s.m[t[0]] for t in parts])
        stage, out, left = self.stage(), np.zeros(len(s.t), bool), np.ones(len(parts), bool)
        order = np.argsort(lo[:, 0])
        for i in range(len(order)):
            a = order[i]
            for b in order[i+1:]:
                if lo[b, 0]-lo[a, 0] > within+.03:
                    break
                if not left[a] or not left[b] or look[a] != look[b] or n[a]@n[b] > -.99:
                    continue
                d = (lo[b]+hi[b]-lo[a]-hi[a])/2
                if abs(d@n[a]) > within or np.linalg.norm(d-(d@n[a])*n[a]) > .04 or abs(hi[b]-lo[b]-hi[a]+lo[a]).max() > .08:
                    continue
                way = [stage.hit((lo[j]+hi[j])/2+(within+.02)*n[j], n[j], 60)[1] for j in (a, b)]
                j = a if way[0] < way[1] else b
                left[j] = False
                out[parts[j]] = True
        self.drop(out, 'backs of thin plates')

    def unseen(self, reach=4., why='nobody sees'):
        """drops start faces from which no way leads further than reach metres, on either side"""
        s = self.stage()
        old = np.flatnonzero(~self.gone)
        g = (1+5**.5)/2
        k = np.arange(26)
        y = 1-1.45*(k+.5)/len(k)
        r, a = np.sqrt(1-y*y), 2*np.pi*k/g
        D = np.c_[r*np.cos(a), y, r*np.sin(a)]
        W = np.array([[1/3, 1/3, 1/3], [.8, .1, .1], [.1, .8, .1], [.1, .1, .8]])
        hid = np.zeros(len(self.far.t), bool)
        for i, t in enumerate(old):
            n, seen = s.face[i], False
            f = D@n
            for w in W:
                p = w@s.corners[i]
                for d, c in zip(D, f):
                    if abs(c) < .06:
                        continue
                    _, l = s.hit(p+n*(.004 if c > 0 else -.004), d, reach)
                    if l >= reach:
                        seen = True
                        break
                if seen:
                    break
            hid[t] = not seen
        self.drop(hid, why)

    def tint(self, mask, times):
        """start faces a little darker or lighter: factors for red, green and blue as they stand on the screen"""
        s, m = self.far, self.far.m.astype(object)
        for t in np.flatnonzero(mask & ~self.gone):
            w = m[t].split()
            w[1] = ''.join('%02x' % min(255, int(round(c*f))) for c, f in zip(s.hex[t], times))
            m[t] = ' '.join(w)
        self.far = Soup(s.p, s.n, s.t, np.array(m.tolist()))

    def boxes(self, mask):
        """lower and upper corner and look of every piece of the near version"""
        s, at = self.near, np.flatnonzero(mask)
        k = pieces(s.corners[at], s.m[at])
        lo, hi = np.full((k.max()+1, 3), 1e9), np.full((k.max()+1, 3), -1e9)
        c = s.corners[at]
        for a in range(3):
            np.minimum.at(lo[:, a], k, c[:, :, a].min(1))
            np.maximum.at(hi[:, a], k, c[:, :, a].max(1))
        first = np.unique(k, return_index=True)[1]
        return lo, hi, s.m[at[first]]

    def band(self, mask, look, step=.05, back=.02, least=.3, narrow=.5, close=3, apart=.08):
        """stones and slats that stand side by side in one wall, as few large faces in their place"""
        s, at = self.near, np.flatnonzero(mask)
        k = pieces(s.corners[at], s.m[at])
        order = np.argsort(k, kind='stable')
        some = []
        for g in np.split(at[order], np.flatnonzero(np.diff(k[order]))+1):
            c = s.corners[g].reshape(-1, 3)
            q = c[:, [0, 2]]-c[:, [0, 2]].mean(0)
            v = np.linalg.eigh(q.T@q)[1]
            some.append((np.arctan2(v[1, 0], v[0, 0]) % np.pi, c))
        turn = np.array([t if t < np.pi-.02 else t-np.pi for t, _ in some])
        n, order = 0, np.argsort(turn)
        for g in np.split(order, np.flatnonzero(np.diff(turn[order]) > .03)+1):
            t = np.median(turn[g])
            out, u = np.array([np.cos(t), 0, np.sin(t)]), np.array([-np.sin(t), 0, np.cos(t)])
            B = np.array([[(c@out).min(), (c@u).min(), c[:, 1].min(), (c@out).max(), (c@u).max(), c[:, 1].max()] for c in (some[i][1] for i in g)])
            centre = (B[:, 0]+B[:, 3])/2
            o2 = np.argsort(centre)
            for h in np.split(o2, np.flatnonzero(np.diff(centre[o2]) > apart)+1):
                q = B[h]
                a0, y0 = q[:, 1].min(), q[:, 2].min()
                cell = lambda x, z: int(round((x-z)/step))
                m = np.zeros((cell(q[:, 5].max(), y0)+1, cell(q[:, 4].max(), a0)+1), bool)
                for x in q:
                    m[cell(x[2], y0):cell(x[5], y0), cell(x[1], a0):cell(x[4], a0)] = True
                for _ in range(close):
                    m[1:-1] |= m[2:] & m[:-2]
                    m[:, 1:-1] |= m[:, 2:] & m[:, :-2]
                free = [0, 0]
                for x in q[::max(1, len(q)//12)]:
                    o = (x[0]+x[3])/2*out+(x[1]+x[4])/2*u+[0, (x[2]+x[5])/2, 0]
                    for i, sign in enumerate((1, -1)):
                        free[i] += self.near.hit(o+out*sign*.25, out*sign, 6)[0] < 0
                sign = 1 if free[0] >= free[1] else -1
                d = np.quantile(q[:, 3], .7)-back if sign > 0 else np.quantile(q[:, 0], .3)+back
                # Column by column from the lowest stone to the highest, a new face where that changes.
                low = np.where(m.any(0), m.argmax(0), -1)
                top = np.where(m.any(0), m.shape[0]-m[::-1].argmax(0), -1)
                j = 0
                while j < m.shape[1]:
                    if low[j] < 0:
                        j += 1
                        continue
                    e = j+1
                    while e < m.shape[1] and low[e] >= 0 and (abs(low[e:e+6]-np.median(low[j:e])) < 3).any() and (abs(top[e:e+6]-np.median(top[j:e])) < 3).any():
                        e += 1
                    i0, i1, j0, j1 = int(np.median(low[j:e])), int(np.median(top[j:e])), j, e
                    j = e
                    if (i1-i0)*(j1-j0)*step*step < least or (j1-j0)*step < narrow:
                        continue
                    self.quad([d*out+(a0+a*step)*u+[0, y0+y*step, 0] for a, y in ((j0, i0), (j1, i0), (j1, i1), (j0, i1))], look, sign*out)
                    n += 1
        print('  band', n, 'faces', look)

    def rails(self, mask, every=3, high=(.5, 1.6), wide=.12, share=1., apart=.35, top=.05):
        """posts that stand in a row: one flat post for every few, as wide as these together"""
        lo, hi, look = self.boxes(mask)
        size = hi-lo
        k = np.flatnonzero((np.hypot(size[:, 0], size[:, 2]) < wide) & (size[:, 1] > high[0]) & (size[:, 1] < high[1]))
        c = (lo[k]+hi[k])/2
        left, n = set(range(len(k))), 0
        while left:
            # a row: from one post to the next in the same direction
            row = [left.pop()]
            for turn in range(2):
                while True:
                    a = c[row[-1]]
                    q = [(np.linalg.norm(c[i]-a), i) for i in left if abs(c[i]-a).max() < apart]
                    if len(row) > 1:
                        d = a-c[row[-2]]
                        d /= np.linalg.norm(d)
                        q = [(l, i) for l, i in q if (c[i]-a)@d > .97*l]
                    if not q:
                        break
                    i = min(q)[1]
                    left.remove(i)
                    row.append(i)
                row.reverse()
            if len(row) < 2:
                continue
            p = c[row]
            u = p[-1]-p[0]
            u = np.array([u[0], 0, u[2]])/np.hypot(u[0], u[2])
            out = np.cross([0, 1., 0], u)
            w = np.median(np.minimum(size[k[row], 0]/max(abs(u[0]), .3), size[k[row], 2]/max(abs(u[2]), .3))) if False else np.median(np.hypot(size[k[row], 0], size[k[row], 2]))/1.41
            if top:
                e0, e1, y = p[0]-u*w/2, p[-1]+u*w/2, hi[k[row], 1].max()
                self.quad([[e0[0], y-top, e0[2]], [e1[0], y-top, e1[2]], [e1[0], y, e1[2]], [e0[0], y, e0[2]]], look[k[row[0]]].split(' clear')[0], out)
                n += 1
            for a in range(0, len(row), every):
                g = row[a:a+every]
                m, h = c[g].mean(0), w*len(g)*share/2
                y0, y1 = lo[k[g], 1].mean(), hi[k[g], 1].mean()
                self.quad([[m[0]-h*u[0], y0, m[2]-h*u[2]], [m[0]+h*u[0], y0, m[2]+h*u[2]], [m[0]+h*u[0], y1, m[2]+h*u[2]], [m[0]-h*u[0], y1, m[2]-h*u[2]]], look[k[g[0]]].split(' clear')[0], out)
                n += 1
        print('  ', len(k), 'posts', n, 'faces')

    def mean(self, box, n, near=True, looks=None):
        """mean ink of what one sees in a box from a direction, level with it: 0 to 255"""
        s, n = self.near if near else self.stage(), np.array(n, float)/np.linalg.norm(n)
        lo, hi = np.array(box[:3]), np.array(box[3:])
        rng, got = np.random.default_rng(1), []
        for _ in range(4000):
            q = lo+(hi-lo)*rng.random(3)
            q = q+n*(np.where(n > 0, hi-q, q-lo)[np.argmax(abs(n))]/abs(n).max()+.02)
            t, _ = s.hit(q, -n, 50)
            if t >= 0 and s.kind[t] != 1 and (looks is None or s.m[t].split()[0] in looks):
                got.append(LINEAR[s.hex[t]])
        g = np.mean(got, 0)
        return ''.join('%02x' % int(round(255*x**(1/2.2))) for x in g), len(got)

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
        s = self.near
        q = sides(s)
        order = np.argsort(q, kind='stable')
        cuts = np.flatnonzero(np.diff(q[order]))+1
        out = []
        for list_ in np.split(order, cuts):
            size = s.area[list_].sum()
            if size < .004 or s.clear[list_[0]] or s.kind[list_[0]] == 1 or len(list_) > 60:
                continue
            c = s.corners[list_].reshape(-1, 3)
            reach = np.ptp(c, 0).max()
            if reach < .1:
                continue
            n = s.face[list_[np.argmax(s.area[list_])]]
            box, u, v, a, b, h, w = rectangle(np.unique(np.rint(c*1e4)/1e4, axis=0), n)
            if size < fill*box:
                continue
            out.append(dict(n=n, u=u, v=v, a=a, b=b, h=h, w=w, at=float((c@n).mean()), ink=s.hex[list_[0]].astype(float), kind=int(s.kind[list_[0]]), area=size))
        self.found = out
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
            push = max(r['push'] for r in R)
            at = np.mean([r['pos'][0] for r in R])+(push+.012 if push > 0 else 0)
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
                off += min(1, max(0, (e-25)/50))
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
            p = (x['b']+l*(i+.5)/k)*u+x['v']*v+(x['at']+.015+max(r['push'] for r in x['runs']))*n
            for d in D:
                f, at = far.hit(p, d, 3.)
                if f < 0 or far.kind[f] == 1:
                    return False
        return True

    # -- out ---------------------------------------------------------------------------------------------------
    def save(self):
        """One material for each class, the colours on the corners: so the triangles keep the order in which
        neighbours follow each other, and the packed file stays small."""
        # New faces follow their neighbours too: by look and direction, then along the wall.
        def place(x):
            c, n = x[0].mean(0), x[1]
            side = np.cross([0, 1., 0], n) if abs(n[1]) < .8 else np.array([1., 0, 0])
            return x[2], tuple(np.rint(n*8)), round(float(c@n)/.3), round(float(c@side)/3), round(float(c[1])/3), tuple(np.rint(np.ptp(x[0], 0)*5)), float(c[1]), float(c@side)
        self.new.sort(key=place)
        s = self.stage()
        old = int((~self.gone).sum())
        order = np.concatenate([np.argsort(self.order[~self.gone], kind='stable'), np.arange(old, len(s.t))])
        s.t, s.m, s.hex = s.t[order], s.m[order], s.hex[order]
        print('  far', self.count, '->', len(s.t), 'triangles')
        tidy()
        # A corner belongs to one look.
        look = np.unique(s.m, return_inverse=True)[1]
        keys, back = np.unique(s.t.ravel()*4096+np.repeat(look, 3), return_inverse=True)
        s.p, s.n, s.t = s.p[keys//4096], s.n[keys//4096], back.reshape(-1, 3)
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
