"""The site as place.py and check.py see it: folders like public/ laid over one another (the first that
has a file wins), the ground as the page shows it, and everything that can stand in the way."""
import gzip
import json
import math
import os
import re
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
sys.dont_write_bytecode = True
import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent/'ground25'
sys.path[:0] = [str(HERE), str(TOOL)]
import codec

ROAD, HARD = (11, 13, 14, 15), (10, 11, 12, 13, 14, 15, 16, 17)
WATER = (18, 19)
X0, Z0, CELL = -900., -1100., 4.


class Area:
    """squares of 4 m that are of interest"""

    def __init__(self):
        self.on = np.zeros((900, 750), bool)
        self.sum = None

    def add(self, x, z, r):
        i0, i1 = int((z-r-Z0)//CELL), int((z+r-Z0)//CELL)+1
        j0, j1 = int((x-r-X0)//CELL), int((x+r-X0)//CELL)+1
        self.on[max(i0, 0):i1, max(j0, 0):j1] = True

    def hit(self, x0, z0, x1, z1):
        if self.sum is None:
            self.sum = np.pad(np.cumsum(np.cumsum(self.on, 0, 'i4'), 1), ((1, 0), (1, 0)))
        h, w = self.on.shape
        c = lambda v, o, n: np.clip(np.floor((np.asarray(v)-o)/CELL).astype(int), 0, n)
        i0, i1, j0, j1 = c(z0, Z0, h), np.minimum(c(z1, Z0, h)+1, h), c(x0, X0, w), np.minimum(c(x1, X0, w)+1, w)
        s = self.sum
        return s[i1, j1]-s[i0, j1]-s[i1, j0]+s[i0, j0] > 0


class Site:
    def __init__(self, *layers):
        self.layers = [Path(q) for p in layers if p for q in str(p).split(';')]        # one text may name several, best first
        self._tiles = {}

    def base(self, rel):
        for p in self.layers:
            if (p/rel).is_file():
                return p
        raise FileNotFoundError(rel)

    def load(self, rel):
        return codec.load(rel, self.base(rel))

    def json(self, rel):
        return json.loads(self.load(rel).raw)

    def tiles(self):
        """every object file: path, tier, key, number of the cell, row in index.json, number in heights.json, box"""
        cells, k = self.json('props/cells/index.json'), 0
        for row, (tier, i, j, *q) in enumerate(self.json('props/index.json')):
            key = f'{tier}_{i}_{j}'
            for n, b in enumerate(cells[key]) if key in cells else [(None, q)]:
                yield dict(path=f'props/{key}.bin' if n is None else f'props/cells/{key}_{n}.bin', tier=tier, key=key, n=n, row=row, span=k if tier < 2 else None, box=b[:4])
                k += tier < 2


def in_ground(site, area):
    """triangles of the ground of the area as shown, and their kinds"""
    rows = [dict(path=f'ground/cells/{name}.{i}.bin', name=f'{name}.{i}', box=q[:4]) for name, c in site.json('ground/cells/index.json') for i, q in enumerate(c)]
    rows = [r for r in rows if area.hit(*r['box'])]
    T, K = [], []
    with tempfile.TemporaryDirectory() as w:
        for n in range(0, len(rows), 90):
            (Path(w)/'list.json').write_text(json.dumps(rows[n:n+90]))
            subprocess.run(['node', str(TOOL/'shown.mjs'), f'{w}/g', f'{w}/list.json', *map(str, site.layers)], check=True, stdout=subprocess.DEVNULL)
            v, i, k = np.fromfile(f'{w}/g.v', '<f4').reshape(-1, 3), np.fromfile(f'{w}/g.i', '<u4').reshape(-1, 3), np.fromfile(f'{w}/g.k', 'u1')
            a = b = 0
            for r in json.loads(Path(f'{w}/g.json').read_text()):
                t, q = v[a:a+r['nv']][i[b:b+r['m']]], k[b:b+r['m']]
                lo, hi = t.min(1), t.max(1)
                on = area.hit(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2]) & (q != 20)
                T.append(t[on]), K.append(q[on])
                a, b = a+r['nv'], b+r['m']
    return np.concatenate(T), np.concatenate(K)


def laid_again(site):
    """lawn and earth that the page lays over the ground beside new steps and walls (src/open-ground.js), as triangles"""
    try:
        raw = site.load('ground/cells/laid.bin').raw
    except FileNotFoundError:                                   # a site without new steps and walls
        return np.zeros((0, 3, 3))
    T, i = [], 0
    while i < len(raw):
        rows, n = struct.unpack_from('<II', raw, i+4)
        T.append(np.frombuffer(raw, '<f4', 9*n, i+12+20*rows).reshape(-1, 3, 3))
        i += 12+20*rows+36*n
    return np.concatenate(T).astype('f8')


class Rays:
    """what lies below or before a point; triangles (n,3,3)"""

    def __init__(self, tri):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        self.t = np.asarray(tri, 'f8')
        self.o = self.t.mean((0, 1)) if len(tri) else np.zeros(3)
        self.scene = rs.EmbreeScene()
        if len(tri):
            TriangleMesh(self.scene, (self.t-self.o).astype('f4'))

    def down(self, x, z, top):
        """(number of the triangle or -1, height) below the points"""
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        top = np.broadcast_to(np.asarray(top, 'f8'), x.shape)
        if not len(self.t):
            return np.full(x.shape, -1), np.full(x.shape, np.nan)
        i = np.full(x.shape, -1)
        for a, b in ((0, 0), (.003, .001), (-.003, .002), (.001, -.003)):
            m = np.flatnonzero(i < 0)
            if not len(m):
                break
            o = np.stack([x[m]+a-self.o[0], top[m]-self.o[1], z[m]+b-self.o[2]], 1).astype('f4')
            i[m] = self.scene.run(o, np.tile(np.float32([0, -1, 0]), (len(m), 1)), query='INTERSECT')
        a, b, c = (self.t[i, k] for k in range(3))
        det = (b[:, 0]-a[:, 0])*(c[:, 2]-a[:, 2])-(b[:, 2]-a[:, 2])*(c[:, 0]-a[:, 0])
        det = np.where(np.abs(det) < 1e-12, np.nan, det)
        v = np.clip(((x-a[:, 0])*(c[:, 2]-a[:, 2])-(z-a[:, 2])*(c[:, 0]-a[:, 0]))/det, -.01, 1.01)
        w = np.clip(((z-a[:, 2])*(b[:, 0]-a[:, 0])-(x-a[:, 0])*(b[:, 2]-a[:, 2]))/det, -.01, 1.01)
        return i, np.where(i < 0, np.nan, a[:, 1]+v*(b[:, 1]-a[:, 1])+w*(c[:, 1]-a[:, 1]))


class Bins:
    """triangles by squares of 16 m, for boxes"""

    def __init__(self, tri, size=16.):
        self.t, self.s = tri, size
        self.lo, self.hi = tri.min(1), tri.max(1)
        self.big = np.flatnonzero((self.hi-self.lo)[:, [0, 2]].max(1) > size)
        small = np.flatnonzero((self.hi-self.lo)[:, [0, 2]].max(1) <= size)
        k = self.key(np.floor(self.lo[small, 0]/size), np.floor(self.lo[small, 2]/size))
        o = np.argsort(k, kind='stable')
        self.k, self.o = k[o], small[o]

    def key(self, i, j):
        return ((np.asarray(i)+4096)*8192+np.asarray(j)+4096).astype('i8')

    def box(self, x0, z0, x1, z1):
        s, out = self.s, [self.big]
        for i in range(math.floor(x0/s)-1, math.floor(x1/s)+1):
            for j in range(math.floor(z0/s)-1, math.floor(z1/s)+1):
                a, b = np.searchsorted(self.k, self.key(i, j)), np.searchsorted(self.k, self.key(i, j), 'right')
                out.append(self.o[a:b])
        q = np.concatenate(out)
        lo, hi = self.lo[q], self.hi[q]
        return q[(hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 2] > z0) & (lo[:, 2] < z1)]


def decode_covered(site):
    """covered.js: ground behind an outline that a visitor can reach"""
    raw = site.load('ground/covered.bin').raw
    n = struct.unpack_from('<I', raw)[0]
    head, cells = np.frombuffer(raw, '<f4', 3*n, 4).reshape(-1, 3), np.frombuffer(raw, 'u1', 1024*n, 4+12*n).reshape(-1, 32, 32)
    at = {}
    for (i, j, b), c in zip(head, cells):
        at.setdefault((int(i), int(j)), []).append((b, c))

    def f(x, z, y):
        i, j = math.floor(x/.2), math.floor(z/.2)
        return any(c[j & 31, i & 31] and abs(b+.1*(int(c[j & 31, i & 31])-1)-y) < .6 for b, c in at.get((i >> 5, j >> 5), []))
    return f


def convex(p):
    return sh.convex_hull(sh.multipoints(p))


def cut(tri, y0, y1):
    """shadow on the map of the part of every triangle between two heights (None: nothing)"""
    out = []
    for t in tri:
        p = [q for q in t]
        for s, y in ((1, y0), (-1, y1)):
            r = []
            for a, b in zip(p, p[1:]+p[:1]):
                da, db = s*(a[1]-y), s*(b[1]-y)
                if da >= 0:
                    r.append(a)
                if (da > 0) != (db > 0) and da != db:
                    r.append(a+(b-a)*da/(da-db))
            p = r
            if not p:
                break
        out.append(convex(np.array(p)[:, [0, 2]]) if p else None)
    return out


class World:
    """ground, things and buildings of the area. skip: {path: mask of corners that are not there};
    work: folder that keeps the triangles for the next time"""

    def __init__(self, site, area, skip={}, work=None, log=print):
        self.site = site
        keep = Path(work)/'world.npz' if work else None
        if keep is not None and keep.is_file():
            z = np.load(keep)
            self.ground, self.kind, T, tag, self.house = (z[k] for k in ('ground', 'kind', 'T', 'tag', 'house'))
        else:
            self.ground, self.kind = in_ground(site, area)
            log('ground', len(self.ground), 'triangles')
            T, tag, self.house = self.read(site, area, skip, log)
            if keep is not None:
                keep.parent.mkdir(parents=True, exist_ok=True)
                np.savez(keep, ground=self.ground, kind=self.kind, T=T, tag=tag, house=self.house)
        self.sort(site, T, tag)

    def read(self, site, area, skip, log):
        T, tag = [], []
        for f in site.tiles():
            if f['tier'] > 1 or not area.hit(*f['box']):
                continue
            t = codec.Tile(site.load(f['path']).raw)
            q = t.xyz[t.index].astype('f4')
            lo, hi = q.min(1), q.max(1)
            k = area.hit(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2])
            if f['path'] in skip:
                k &= ~skip[f['path']][t.index].any(1)
            T.append(q[k]), tag.append(t.rgba[t.index[k, 0], 3])
        T, tag = np.concatenate(T), np.concatenate(tag)
        log('things', len(T), 'triangles')
        B = []
        for b in site.json('buildings/index.json'):
            o, q = np.array(b['origin']), b['bounds']
            if not area.hit(o[0]+q[0], o[2]+q[2], o[0]+q[3], o[2]+q[5]):
                continue
            t = codec.Tile(site.load(f"buildings/{b['uid']}.bin").raw)
            p = (t.xyz+o)[t.index].astype('f4')
            lo, hi = p.min(1), p.max(1)
            B.append(p[area.hit(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2])])
        house = np.concatenate(B) if B else np.zeros((0, 3, 3), 'f4')
        log('buildings', len(house), 'triangles')
        return T, tag, house

    def sort(self, site, T, tag):
        plant, low = tag >> 4 & 3, tag & 15
        n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0])
        level = (np.abs(n[:, 1]) > .7*np.linalg.norm(n, axis=1)+1e-9) & (plant == 0) & ((low < 7) | (low == 11))
        self.faces = T[level]
        self.solid = T[((plant < 2) & (low != 7) & (low != 8) & ((tag & 128) == 0)) | ((plant == 0) & (low == 1))]
        self.outline = []
        P = site.json('places.json')
        for b in P['buildings']:
            g = sh.Polygon()
            for ring in b['polygons']:
                if len(ring) >= 3:
                    g = g.symmetric_difference(sh.make_valid(sh.Polygon(ring)))
            self.outline.append(g)
        self.outline = sh.STRtree(self.outline)
        self.road = sh.make_valid(sh.polygons([sh.linearrings(r) for r in P['roads'] if len(r) > 3]))
        self.road = sh.STRtree(self.road)
        self.covered = decode_covered(site)
        q = codec.Plants(site.load('trees/cells/trunks.bin').raw)
        self.trunk = q.xyz.astype('f8')
        self.g, self.f, self.laid, self.upper = Rays(self.ground), Rays(self.faces), Rays(laid_again(site)), False
        self.near = Bins(np.concatenate([self.solid, self.house]))
        self.roofs = Rays(self.house)

    def surface(self, x, z):
        """what one stands on: the ground, or paving up to 15 cm above it; kind of the ground. upper: with the lawn that
        is laid over it beside new steps, up to 0.6 m higher. The first things of 2025 were placed without it"""
        x, z = np.atleast_1d(np.asarray(x, 'f8')), np.atleast_1d(np.asarray(z, 'f8'))
        i, y = self.g.down(x, z, 400.)
        if self.upper:
            y = np.fmax(y, self.laid.down(x, z, 400.)[1])
        h = self.f.down(x, z, np.nan_to_num(y, nan=-50.)+.15)[1]
        return np.where(np.isfinite(h) & (h > y), h, y), np.where(i >= 0, self.kind[i], 255)

    def deck(self, x, z, r):
        """a wide level floor 0.15 to 1.6 m above the ground (terrace, landing), or None"""
        a = np.arange(8)*np.pi/4
        X, Z = np.r_[x, x+.5*r*np.cos(a), x+(r+.9)*np.cos(a)], np.r_[z, z+.5*r*np.sin(a), z+(r+.9)*np.sin(a)]
        y = self.g.down(X, Z, 400.)[1]
        h = self.f.down(X, Z, np.nanmedian(y)+1.6 if np.isfinite(y).any() else -99.)[1]
        ok = np.isfinite(h) & (h > np.nan_to_num(y, nan=-50.)+.15) & (np.abs(h-h[0]) < .12)
        return float(h[0]) if ok[0] and ok[1:9].all() and ok[9:].sum() >= 6 else None


def moved(t, xyz, ns=None):
    """the file of a Tile with corners at other places: same scheme, same numbers"""
    raw, n = bytearray(t.raw), t.n
    v = np.rint(xyz*8192).astype('i4')
    old = np.where(t.steps < 0, t.steps+1, t.steps)
    v = np.where(v == old, t.steps, np.where(v < 0, v-1, v)).astype('i4')
    for a in range(3):
        codec.put(raw, 8+4*n*a, codec.zig(np.diff(v[:, a], prepend=np.int32(0))))
    if ns is not None:
        raw[8+16*n:8+19*n] = np.asarray(ns, 'i1').tobytes()
    return bytes(raw)


def packed(p, c, ns, i):
    """a new object file: as encode() of tools/prop-codec.mjs"""
    n, m, wide = len(p), 3*len(i), len(p) >= 65536
    v = np.rint(p*8192).astype('i4')
    v = np.where(v < 0, v-1, v).astype('i4')
    raw = bytearray(struct.pack('<II', n, m)+bytes(19*n+n % 4+m*(4 if wide else 2)))
    for a in range(3):
        codec.put(raw, 8+4*n*a, codec.zig(np.diff(v[:, a], prepend=np.int32(0))))
    raw[8+12*n:8+16*n] = np.asarray(c, 'u1').tobytes()
    raw[8+16*n:8+19*n] = np.asarray(ns, 'i1').tobytes()
    d = np.diff(np.asarray(i).ravel().astype('i4'), prepend=np.int32(0))
    z = codec.zig(d) if wide else codec.zig(d.astype('i2'))
    codec.put(raw, 8+19*n+n % 4, z if wide else z & 65535, 4 if wide else 2)
    return gzip.compress(bytes(raw), 9, mtime=0)


def turned(v, a):
    """x, z (or x, y, z) turned by a degrees counter-clockwise seen from above"""
    a = math.radians(a)
    v = np.asarray(v, 'f8')
    x, z = v[..., 0], v[..., -1]
    out = v.copy()
    out[..., 0], out[..., -1] = x*math.cos(a)+z*math.sin(a), -x*math.sin(a)+z*math.cos(a)
    return out


def doors():
    """rectangles of 2 m before the doors, from the list of tools/ground25 (folder in its local.json)"""
    f = TOOL/'local.json'
    p = Path(json.loads(f.read_text(encoding='utf8'))['data'])/'doors/doors.json' if f.is_file() else None
    if p is None or not p.is_file():
        return []
    out = []
    for r in json.loads(p.read_text(encoding='utf8')):
        if r.get('out_x') is None or r.get('x') is None:
            continue
        o, w = np.array([r['out_x'], r['out_z']]), max(min(r.get('width') or 1., 4.), .9)/2+.05
        s, q = np.array([-o[1], o[0]]), np.array([r['x'], r['z']])
        out.append(sh.Polygon([q-s*w, q+s*w, q+s*w+2*o, q-s*w+2*o]))
    return out
