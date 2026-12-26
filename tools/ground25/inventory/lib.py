"""Shared by the steps of the inventory: folders, lists of files, the shown ground, rays.

Everything of the site is read from the files of one commit (START), like the tool does,
so the inventory does not change when the working copy has new heights already."""
import gzip
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent
ROOT = TOOL.parents[1]
sys.path.insert(0, str(TOOL))
LOCAL = json.loads(Path(os.environ.get('GROUND25_LOCAL', TOOL/'local.json')).read_text(encoding='utf8'))
START = LOCAL.get('start', '2c622945')
OUT = Path(LOCAL['data'])/'inventory'
TMP = OUT/'w'                          # large intermediates, may be deleted
SITE = TMP/'start'                     # files of the commit, public/ and src/
JOBS = int(os.environ.get('GROUND25_JOBS', LOCAL.get('jobs', 3)))
ALL = [-5000, -5000, 5000, 5000]


def site(path):
    """Bytes of a file of the commit, unzipped. path is relative to public/, or starts with src/"""
    p = SITE/path if path.startswith('src/') else SITE/'public'/path
    b = p.read_bytes()
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def jsite(path):
    return json.loads(site(path))


def lists():
    return json.loads((OUT/'files.json').read_text(encoding='utf8'))


def save(name, a):
    np.save(TMP/(name+'.npy'), a)


def load(name, mmap='r'):
    if name == 'corner_piece' and not (TMP/'corner_piece.npy').exists():
        return np.frombuffer(gzip.open(OUT/'corner-piece.bin.gz').read(), '<u4').astype('i4')
    return np.load(TMP/(name+'.npy'), mmap_mode=mmap)


def put(new, name):
    """Takes the place of a file; another program may be reading it just now"""
    for _ in range(100):
        try:
            return os.replace(new, name)
        except PermissionError:
            time.sleep(.2)
    os.replace(new, name)


def planes(raw, at, n, width=4):
    a = np.frombuffer(raw, 'u1', width*n, at).reshape(width, n)
    out = np.zeros(n, 'u4')
    for k in range(width):
        out |= a[k].astype('u4') << (8*k)
    return out


def unzig(z):
    return (z >> 1).astype('i4') ^ -(z & 1).astype('i4')


def tile(raw):
    """Steps of 1/8192 m (signed zeros taken together), rgba, normals, triangles"""
    n, m = struct.unpack_from('<II', raw)
    q = np.empty((n, 3), 'i4')
    for a in range(3):
        s = np.cumsum(unzig(planes(raw, 8+4*n*a, n)), dtype='i4')
        q[:, a] = np.where(s < 0, s+1, s)
    rgba = np.frombuffer(raw, 'u1', 4*n, 8+12*n).reshape(-1, 4)
    ns = np.frombuffer(raw, 'i1', 3*n, 8+16*n).reshape(-1, 3)
    width = 2 if n < 65536 else 4
    index = np.cumsum(unzig(planes(raw, 8+19*n+n % 4, m, width)), dtype='i4')
    return q, rgba, ns, (index & 65535 if width == 2 else index).reshape(-1, 3)


def hashes(q):
    """Key of triangles that does not depend on the order of their corners; q (t,3,3) in 1/8192 m"""
    u = q.astype('i8').view('u8')
    h = u[..., 0]*np.uint64(0x9E3779B97F4A7C15) ^ (u[..., 1]*np.uint64(0xC2B2AE3D27D4EB4F))
    h ^= h >> np.uint64(29)
    h = (h+u[..., 2])*np.uint64(0x165667B19E3779F9)
    h ^= h >> np.uint64(32)
    return h.sum(-1, dtype='u8')


def parts(edges, n):
    """Number of the connected part of every node"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    return connected_components(coo_matrix((np.ones(len(edges), 'i1'), (edges[:, 0], edges[:, 1])), (n, n)), False)


class Ground:
    """The ground as the page shows it (shape.mjs), by cell. Rays answer with height and kind."""

    def __init__(self):
        self.cells = json.loads((TMP/'ground.json').read_text())
        self.box = np.array([c['box'] for c in self.cells])
        self.tri = np.memmap(TMP/'ground.f32', '<f4', 'r').reshape(-1, 3, 3)
        self.kind = np.memmap(TMP/'ground.k', 'u1', 'r')
        c = np.memmap(TMP/'ground.c', '<u2', 'r')
        self.first = np.searchsorted(c, np.arange(len(self.cells)+1))
        self.scenes = {}

    def scene(self, x0, z0, x1, z1):
        """Ground of all cells that reach into a rectangle"""
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        b = self.box
        k = np.flatnonzero((b[:, 0] <= x1+1) & (b[:, 2] >= x0-1) & (b[:, 1] <= z1+1) & (b[:, 3] >= z0-1))
        key = tuple(k.tolist())
        if key not in self.scenes:
            if len(self.scenes) > 24:
                self.scenes.clear()
            if not len(k):
                self.scenes[key] = None
                return None
            t = np.concatenate([self.tri[self.first[i]:self.first[i+1]] for i in k]).astype('f8')
            kind = np.concatenate([self.kind[self.first[i]:self.first[i+1]] for i in k])
            flat = (t[:, 1, 0]-t[:, 0, 0])*(t[:, 2, 2]-t[:, 0, 2])-(t[:, 1, 2]-t[:, 0, 2])*(t[:, 2, 0]-t[:, 0, 0])
            keep = np.abs(flat) > 1e-7
            t, kind = t[keep], kind[keep]
            o = np.array([t[:, :, 0].mean(), 0, t[:, :, 2].mean()])
            s = rs.EmbreeScene()
            TriangleMesh(s, (t-o).astype('f4'))
            self.scenes[key] = s, t, kind, o
        return self.scenes[key]

    def at(self, x, z, kinds=False):
        """Height of the ground (NaN where there is none) and its kind (255)"""
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        y, k = np.full(len(x), np.nan), np.full(len(x), 255, 'u1')
        if not len(x):
            return (y, k) if kinds else y
        s = self.scene(x.min(), z.min(), x.max(), z.max())
        if s is None:
            return (y, k) if kinds else y
        scene, tri, kind, o = s
        lost = np.arange(len(x))
        # A ray can slip through the seam of two triangles: look a hair beside it
        for a, b in ((0, 0), (.003, .001), (-.002, .003), (.001, -.004), (-.004, -.002)):
            p = np.stack([x[lost]+a-o[0], np.full(len(lost), 300.), z[lost]+b-o[2]], 1).astype('f4')
            d = np.zeros_like(p)
            d[:, 1] = -1
            h = scene.run(p, d, query='INTERSECT')
            ok = h >= 0
            t, i = tri[h[ok]], lost[ok]
            e, f = t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
            rx, rz = x[i]-t[:, 0, 0], z[i]-t[:, 0, 2]
            det = e[:, 0]*f[:, 2]-e[:, 2]*f[:, 0]
            v, w = (rx*f[:, 2]-rz*f[:, 0])/det, (rz*e[:, 0]-rx*e[:, 2])/det
            v, w = np.clip(v, 0, 1), np.clip(w, 0, 1)
            y[i] = t[:, 0, 1]+v*e[:, 1]+w*f[:, 1]
            k[i] = kind[h[ok]]
            lost = lost[~ok]
            if not len(lost) or len(lost) == len(x):
                break
        return (y, k) if kinds else y
