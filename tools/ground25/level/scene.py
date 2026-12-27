"""What stands in one part of the campus: ground cells, object files, buildings, with the corners they are made of.
The site is one folder like public/ or several, best first ("a;b"); it is only read."""
import collections
import gzip
import json
import os
import struct
import sys
from pathlib import Path

for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path[1:1] = [str(TOOLS/'campus/fewer'), str(TOOLS/'ground25')]
import numpy as np
import codec
from street import Site, full_speed

ROAD, HARD, GRAVEL, LAWN, BED, KERB, PAINT = (11, 13, 14, 15), (12, 16, 17), (9, 10), (0, 2, 3, 4, 5, 7, 8), (1, 6), 20, 21


def meet(box, other):
    return other[0] < box[2] and other[2] > box[0] and other[1] < box[3] and other[3] > box[1]


def cells(site):
    if not hasattr(site, '_cells'):
        site._cells = [dict(path=f'ground/cells/{name}.{i}.bin', name=f'{name}.{i}', box=q[:4], at=(s, 1, i, 4))
                       for s, (name, c) in enumerate(site.json('ground/cells/index.json')) for i, q in enumerate(c)]
    return site._cells


LAID_GROUND = 'ground/cells/laid.bin'


def laid_rows(site):
    """rows of laid.bin [cell, triangle of its file, its three corners, surface], first piece of each and their end, pieces (m, 3, 3)"""
    if not hasattr(site, '_laid'):
        try:
            raw = site.raw(LAID_GROUND)
        except FileNotFoundError:
            raw = b''
        rows, first, xyz, i, n = [], [0], [np.zeros((0, 3, 3))], 0, 0
        while i < len(raw):
            name = 'SEC_%03d_%03d.%d' % (raw[i], raw[i+1], struct.unpack_from('<H', raw, i+2)[0])
            m, k = struct.unpack_from('<II', raw, i+4)
            for s, a, b, c, q in np.frombuffer(raw, '<u4', 5*m, i+12).reshape(-1, 5).tolist():
                rows.append((name, s, a, b, c, q >> 24)); n += q & 0xffffff; first.append(n)
            xyz.append(np.frombuffer(raw, '<f4', 9*k, i+12+20*m).reshape(-1, 3, 3).astype('f8'))
            i += 12+20*m+36*k
        site._laid = rows, np.array(first), np.concatenate(xyz)
    return site._laid


def laid_hard(site):
    """which pieces of laid.bin are hard ground: only breaks.py makes them, all others are lawn and earth"""
    rows, first, xyz = laid_rows(site)
    return np.repeat(np.array([r[5] in ROAD+HARD+GRAVEL for r in rows], bool), np.diff(first))


def laid_below(site):
    """and which lie below its steps and walls: nobody sees them, they stay"""
    rows, first, xyz = laid_rows(site)
    return np.repeat(np.array([r[5] == KERB for r in rows], bool), np.diff(first))


class Ground:
    """All cells that touch the box: corners v, triangles t (numbers in v), kind and paint of each, first corner of each cell.
    The hard pieces of laid.bin are one more "cell"; the triangles below them are `buried`. everything: also its lawn and
    earth, but only what lies in the box; rows, of (row of each triangle, -1: a file of its own) and parent for breaks.py"""

    def __init__(self, site, box, everything=False):
        self.cells, V, T, K, P, n = [], [], [], [], [], 0
        for c in cells(site):
            if meet(box, c['box']):
                q = codec.Cell(site.raw(c['path']))
                k = q.kind[q.index[:, 0]]
                self.cells.append(dict(c, first=n, n=q.n, cell=q))
                V.append(q.xyz.astype('f8')); T.append(q.index+n); K.append(k)
                P.append(np.arange(len(k)) >= len(k)-q.paint//3)
                n += q.n
        self.own_corners = n
        faces_ = np.cumsum([0]+[len(k) for k in K])
        self.buried = np.zeros(faces_[-1], bool)
        rows, first, xyz = laid_rows(site)
        hard = laid_hard(site)
        if everything:
            use = (xyz[..., 0].max(1) > box[0]) & (xyz[..., 0].min(1) < box[2]) & (xyz[..., 2].max(1) > box[1]) & (xyz[..., 2].min(1) < box[3]) if len(xyz) else hard
        else:
            use = hard
        self.of, self.rows, self.parent = np.full(faces_[-1]+int(use.sum()), -1, 'i8'), rows, np.full(len(rows), -1, 'i8')
        if use.any() or everything or laid_below(site).any():
            where = {}
            for c, f in zip(self.cells, faces_):
                c.update(face=int(f), source=c['cell'].order())
                where[c['name']] = c['face'], dict(zip(c['source'].tolist(), range(len(c['source']))))
            for k, r in enumerate(rows):
                if r[0] in where and r[1] in where[r[0]][1]:
                    self.parent[k] = where[r[0]][0]+where[r[0]][1][r[1]]
            kinds = np.concatenate(K+[np.zeros(1, 'u1')])
            own = np.repeat(np.arange(len(rows)), np.diff(first))
            s = np.array([r[5] for r in rows]+[0])
            s = np.where(s == 255, kinds[np.append(self.parent, -1)], s)
            q = self.parent[np.unique(own[hard | laid_below(site)])]
            self.buried[q[q >= 0]] = True
            if use.any():
                m = int(use.sum())
                self.cells.append(dict(path=LAID_GROUND, name='laid', first=n, n=3*m))
                V.append(xyz[use].reshape(-1, 3)); T.append(np.arange(3*m).reshape(-1, 3)+n)
                K.append(s[own[use]].astype('u1')); P.append(np.zeros(m, bool))
                self.of[faces_[-1]:] = own[use]
                self.buried = np.r_[self.buried, np.zeros(m, bool)]
        self.v = np.concatenate(V) if V else np.zeros((0, 3))
        self.t = np.concatenate(T) if T else np.zeros((0, 3), 'i8')
        self.kind = np.concatenate(K) if K else np.zeros(0, 'u1')
        self.paint = np.concatenate(P) if P else np.zeros(0, bool)


class Things:
    """All object files that touch the box (tiers 0 to 2 and the far stand-ins)"""

    def __init__(self, site, box):
        self.files, V, T, C, F, n = [], [], [], [], [], 0
        for f in site.tiles():
            if meet(box, f['box']):
                raw = site.raw(f['path'])
                q = codec.Tile(raw)
                self.files.append(dict(f, first=n, n=q.n, tile=q))
                V.append(q.xyz); T.append(q.index.astype('i8')+n); C.append(q.rgba)
                F.append(np.full(len(q.index), len(self.files)-1, 'i4'))
                n += q.n
        self.v = np.concatenate(V) if V else np.zeros((0, 3))
        self.t = np.concatenate(T) if T else np.zeros((0, 3), 'i8')
        self.rgba = np.concatenate(C) if C else np.zeros((0, 4), 'u1')
        self.file = np.concatenate(F) if F else np.zeros(0, 'i4')
        self.tag = self.rgba[self.t[:, 0], 3] if len(self.t) else np.zeros(0, 'u1')
        self.cell = np.array([f['cell'][0] for f in self.files], 'i4')


def houses(site, box):
    out = [np.zeros((0, 3, 3))]
    for b in site.json('buildings/index.json'):
        o, q = np.array(b['origin']), b['bounds']
        if meet(box, (o[0]+q[0], o[2]+q[2], o[0]+q[3], o[2]+q[5])):
            t = codec.Tile(site.raw(f"buildings/{b['uid']}.bin"))
            p = (t.xyz+o)[t.index]
            lo, hi = p.min(1), p.max(1)
            out.append(p[(hi[:, 0] > box[0]) & (lo[:, 0] < box[2]) & (hi[:, 2] > box[1]) & (lo[:, 2] < box[3])])
    return np.concatenate(out)


class Rays:
    """straight down on triangles (n,3,3)"""

    def __init__(self, tri):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        self.t = np.asarray(tri, 'f8')
        a = self.t
        area = (a[:, 1, 0]-a[:, 0, 0])*(a[:, 2, 2]-a[:, 0, 2])-(a[:, 1, 2]-a[:, 0, 2])*(a[:, 2, 0]-a[:, 0, 0])
        self.keep = np.flatnonzero(np.abs(area) > 1e-7)
        self.o = self.t[self.keep].mean((0, 1)) if len(self.keep) else np.zeros(3)
        self.scene = rs.EmbreeScene()
        if len(self.keep):
            TriangleMesh(self.scene, (self.t[self.keep]-self.o).astype('f4'))

    def down(self, x, z, top=400.):
        """number of the triangle (-1: none), height"""
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        top = np.broadcast_to(np.asarray(top, 'f8'), x.shape)
        i = np.full(x.shape, -1, 'i8')
        if not len(self.keep) or not len(x):
            return i, np.full(x.shape, np.nan)
        for a, b in ((0, 0), (.0007, .0003), (-.0005, .0008), (.003, -.002), (-.004, -.003)):
            m = np.flatnonzero(i < 0)
            if not len(m):
                break
            o = np.stack([x[m]+a-self.o[0], top[m]-self.o[1], z[m]+b-self.o[2]], 1).astype('f4')
            r = self.scene.run(o, np.tile(np.float32([1e-6, -1, 1e-6]), (len(m), 1)), query='INTERSECT')
            i[m] = np.where(r >= 0, self.keep[np.maximum(r, 0)], -1)
        a, b, c = (self.t[i, k] for k in range(3))
        det = (b[:, 0]-a[:, 0])*(c[:, 2]-a[:, 2])-(b[:, 2]-a[:, 2])*(c[:, 0]-a[:, 0])
        det = np.where(np.abs(det) < 1e-12, np.nan, det)
        v = np.clip(((x-a[:, 0])*(c[:, 2]-a[:, 2])-(z-a[:, 2])*(c[:, 0]-a[:, 0]))/det, -.02, 1.02)
        w = np.clip(((z-a[:, 2])*(b[:, 0]-a[:, 0])-(x-a[:, 0])*(b[:, 2]-a[:, 2]))/det, -.02, 1.02)
        return i, np.where(i < 0, np.nan, a[:, 1]+v*(b[:, 1]-a[:, 1])+w*(c[:, 1]-a[:, 1]))
