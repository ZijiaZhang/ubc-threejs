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


class Ground:
    """All cells that touch the box: corners v, triangles t (numbers in v), kind and paint of each, first corner of each cell"""

    def __init__(self, site, box):
        self.cells, V, T, K, P, n = [], [], [], [], [], 0
        for c in cells(site):
            if meet(box, c['box']):
                q = codec.Cell(site.raw(c['path']))
                k = q.kind[q.index[:, 0]]
                self.cells.append(dict(c, first=n, n=q.n, cell=q))
                V.append(q.xyz.astype('f8')); T.append(q.index+n); K.append(k)
                P.append(np.arange(len(k)) >= len(k)-q.paint//3)
                n += q.n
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
