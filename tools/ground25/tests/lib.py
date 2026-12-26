"""What the checks share: folders, files of a state of the site, decoders and rays.
Written apart from the tool on purpose: nothing here comes from codec.py or
common.py, so that a mistake there cannot hide itself."""
import gzip
import json
import os
import struct
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
SET = json.loads(Path(os.environ.get('GROUND25_LOCAL', HERE.parent/'local.json')).read_text(encoding='utf8'))
TESTS = Path(os.environ.get('GROUND25_TESTS', SET.get('tests', SET['data']+'/tests')))
PRESENT, CODE = Path(SET['present']), Path(SET['present_code'])
AREAS = {a['name']: a['box'] for a in json.loads((Path(SET['data'])/'blocks.json').read_text())}
EIGHT = list(AREAS)
if (TESTS/'areas.json').is_file():      # further boxes, see bench.py --box
    AREAS.update(json.loads((TESTS/'areas.json').read_text()))
ROADS, WALKS, BEDS, GREEN = (11, 13, 14, 15), (12, 16, 17), (6, 9, 10), (0, 2, 3, 4, 5, 7, 8)
JOBS = int(os.environ.get("GROUND25_JOBS", 3))      # processes of heavy work at a time


def level_offset():
    """Metres to add to the 2025 survey, from the map; 12.5 cm of the trial until it is there."""
    try:
        return float(json.loads((Path(SET['data'])/'map'/'grid.json').read_text(encoding='utf8'))['level_offset_2025'])
    except (OSError, KeyError, ValueError, TypeError):
        return .125


class Site:
    """Files of the present state, or of a run laid over it. A file in neither is an error."""

    def __init__(self, run=None):
        self.over = Path(run)/'public' if run else None
        self.changed = set()
        if run:
            if not self.over.is_dir():
                raise FileNotFoundError(f'{self.over}: the folder of a run needs public/')
            self.changed = {p.relative_to(self.over).as_posix() for p in self.over.rglob('*') if p.is_file()}

    def path(self, name):
        p = self.over/name if name in self.changed else PRESENT/name
        if not p.is_file():
            raise FileNotFoundError(f'{name} is in no layer')
        return p

    def raw(self, name):
        return unpack(self.path(name).read_bytes())

    def json(self, name):
        return json.loads(self.raw(name))


def unpack(b):
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def words(b, at, n, width=4):
    c = np.frombuffer(b, 'u1', n*width, at).reshape(width, n)
    v = c[-1].astype('u4')
    for q in c[-2::-1]:
        v = (v << np.uint32(8)) | q
    return v


def signed(w):
    return (w >> np.uint32(1)).view('i4') ^ -((w & np.uint32(1)).view('i4'))


def column(b, axis):
    n = struct.unpack_from('<I', b)[0]
    q = np.cumsum(signed(words(b, 8+4*n*axis, n)), dtype='i4')
    return np.where(q < 0, q+1, q)/8192


def prop(b):
    """corners (n,3), colour with the tag in [:,3], normals, triangles (m,3) of a props tile or a building"""
    n, m = struct.unpack_from('<II', b)
    p = np.stack([column(b, a) for a in range(3)], 1)
    ink = np.frombuffer(b, 'u1', 4*n, 8+12*n).reshape(-1, 4)
    ns = np.frombuffer(b, 'i1', 3*n, 8+16*n).reshape(-1, 3)
    at = 8+19*n+n % 4
    if n >= 65536:
        i = np.cumsum(signed(words(b, at, m)), dtype='i4')
    else:
        w = words(b, at, m, 2).astype('i8')
        i = np.cumsum((w >> 1) ^ -(w & 1)) & 65535
    return p, ink, ns, i.reshape(-1, 3).astype('i8')


@lru_cache(1)
def props_files():
    """(path, x0, z0, x1, z1, tier) of every file with objects"""
    site, out = Site(), []
    cells = site.json('props/cells/index.json')
    for r in site.json('props/index.json'):
        k = '%d_%d_%d' % tuple(r[:3])
        if k in cells:
            out += [(f'props/cells/{k}_{i}.bin', *q[:4], r[0]) for i, q in enumerate(cells[k])]
        else:
            out.append((f'props/{k}.bin', *r[3:7], r[0]))
    return out


@lru_cache(2)
def built_files(run):
    """The files with objects that a run adds: steps and walls that were built"""
    S_ = Site(run)
    n = len(Site().json('props/index.json'))
    return [('props/%d_%d_%d.bin' % tuple(r[:3]), *r[3:7], r[0]) for r in S_.json('props/index.json')[n:]]


@lru_cache(1)
def shell_files():
    out = []
    for b in Site().json('buildings/index.json'):
        o, q = b['origin'], b['bounds']
        out.append((f"buildings/{b['uid']}.bin", o[0]+q[0], o[2]+q[2], o[0]+q[3], o[2]+q[5], o, b['code']))
    return out


def meets(q, box, m=0):
    return q[1] < box[2]+m and q[3] > box[0]-m and q[2] < box[3]+m and q[4] > box[1]-m


def cut(tri, box, m=0):
    x, z = tri[:, :, 0], tri[:, :, 2]
    return (x.min(1) < box[2]+m) & (x.max(1) > box[0]-m) & (z.min(1) < box[3]+m) & (z.max(1) > box[1]-m)


class Ground:
    """Triangles of the shown ground in a box: a before, b after (same corners in plan), kind,
    cell, face (its number in the file of the cell). No road paint."""

    def __init__(self, box, run=None, work=None, normals=False):
        work = Path(work or TESTS/'w')
        work.mkdir(parents=True, exist_ok=True)
        jobs, names = [], []
        for state in ['before']+([str(run)] if run else []):
            out = str(work/f"g{'b' if state != 'before' else 'a'}{os.getpid()}")
            names.append(out)
            jobs.append(subprocess.Popen(['node', str(HERE/'ground.mjs'), state, out, json.dumps(list(box))], stdin=subprocess.DEVNULL))
        for j in jobs:
            if j.wait():
                raise RuntimeError('ground.mjs failed')
        read = lambda out, end, t: np.fromfile(out+end, t)
        paint = read(names[0], '.p', 'u1')
        keep = paint == 0
        self.a = read(names[0], '.v', '<f4').reshape(-1, 3, 3)
        self.kind, self.cell, self.face = read(names[0], '.k', 'u1'), read(names[0], '.c', '<u2'), read(names[0], '.s', '<u4')
        self.names = json.loads(Path(names[0]+'.json').read_text())['names']
        self.b = self.a
        if normals:
            self.na = read(names[0], '.n', 'i1').reshape(-1, 3, 3)
            self.nb = self.na
        self.same_plan = True
        if run:
            self.b = read(names[1], '.v', '<f4').reshape(-1, 3, 3)
            self.same_plan = self.a.shape == self.b.shape and np.array_equal(self.a[:, :, ::2], self.b[:, :, ::2]) and np.array_equal(self.kind, read(names[1], '.k', 'u1'))
            if not self.same_plan:
                raise RuntimeError('The ground after has other corners in plan than before: the files do not only change heights')
            if normals:
                self.nb = read(names[1], '.n', 'i1').reshape(-1, 3, 3)
        for k in ('a', 'b', 'kind', 'cell', 'face')+(('na', 'nb') if normals else ()):
            setattr(self, k, getattr(self, k)[keep])
        for out in names:
            for end in ('.v', '.n', '.k', '.p', '.c', '.s', '.json'):
                Path(out+end).unlink()


class Down:
    """Rays down (or up) on triangles (n,3,3)"""

    def __init__(self, tri, eps=1e-7):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        e, f = tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]
        self.keep = np.flatnonzero(np.abs(e[:, 2]*f[:, 0]-e[:, 0]*f[:, 2]) > eps)
        self.t = tri
        self.o = np.array([tri[:, :, 0].mean(), 0, tri[:, :, 2].mean()]) if len(tri) else np.zeros(3)
        self.sc = rs.EmbreeScene()
        if len(self.keep):
            TriangleMesh(self.sc, (tri[self.keep]-self.o).astype('f4'))

    def hit(self, x, z, y=None):
        if not len(self.keep):
            return np.full(len(x), -1)
        o = np.empty((len(x), 3), 'f4')
        o[:, 0], o[:, 1], o[:, 2] = x-self.o[0], 400 if y is None else y, z-self.o[2]
        d = np.zeros_like(o)
        d[:, 1] = -1
        h = self.sc.run(o, d, query='INTERSECT')
        return np.where(h >= 0, self.keep[np.where(h >= 0, h, 0)], -1)

    def weights(self, h, x, z):
        a, b, c = (self.t[h, k].astype('f8') for k in range(3))
        u, v, qx, qz = b-a, c-a, x-a[:, 0], z-a[:, 2]
        det = u[:, 0]*v[:, 2]-u[:, 2]*v[:, 0]
        s, t = (qx*v[:, 2]-qz*v[:, 0])/det, (qz*u[:, 0]-qx*u[:, 2])/det
        w = np.clip(np.stack([1-s-t, s, t], 1), 0, 1)
        return w/w.sum(1, keepdims=True)

    def at(self, x, z, values, y=None):
        """values (one per corner) at the first face below, nan without one; and the face"""
        h = self.hit(x, z, y)
        ok = h >= 0
        r = np.full(len(x), np.nan)
        r[ok] = (values[h[ok]]*self.weights(h[ok], x[ok], z[ok])).sum(1)
        return r, h


def bilinear(a, x0, z0, x, z, step=1.):
    u, v = (np.asarray(x)-x0)/step-.5, (np.asarray(z)-z0)/step-.5
    out = (u < 0) | (v < 0) | (u >= a.shape[1]-1) | (v >= a.shape[0]-1)
    i, j = np.clip(np.floor(u).astype('i8'), 0, a.shape[1]-2), np.clip(np.floor(v).astype('i8'), 0, a.shape[0]-2)
    f, t = u-i, v-j
    r = (a[j, i]*(1-f)+a[j, i+1]*f)*(1-t)+(a[j+1, i]*(1-f)+a[j+1, i+1]*f)*t
    return np.where(out, np.nan, r)


def survey(x, z, name='ground25'):
    """The raw 2025 heights as delivered, no offset"""
    g = json.loads((Path(SET['survey'])/'grid.json').read_text())
    return bilinear(np.load(Path(SET['survey'])/f'{name}.npy', mmap_mode='r'), g['corner']['x'], g['corner']['z'], x, z).astype('f8')


@lru_cache(1)
def outlines():
    from shapely import Polygon
    from shapely.ops import unary_union
    out = []
    for b in Site().json('places.json')['buildings']:
        rings = [Polygon(p).buffer(0) for p in b['polygons'] if len(p) > 2]
        out.append((b['id'], b.get('code'), unary_union(rings)))
    return out


def patches(mask, step, x0, z0, value=None, join=2):
    """Connected places of a mask with rows along z: (area, x, z, median, largest)"""
    from scipy import ndimage as nd
    if not mask.any():
        return []
    lab, n = nd.label(nd.binary_dilation(mask, iterations=join) if join else mask, np.ones((3, 3)))
    out = []
    for i, w in enumerate(nd.find_objects(lab)):
        e = (lab[w] == i+1) & mask[w]
        j, k = np.nonzero(e)
        v = value[w][e] if value is not None else np.zeros(1)
        out.append((len(j)*step*step, x0+(w[1].start+k.mean()+.5)*step, z0+(w[0].start+j.mean()+.5)*step, float(np.median(v)), float(v[np.argmax(np.abs(v))])))
    return sorted(out, key=lambda q: -q[0])
