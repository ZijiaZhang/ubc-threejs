"""Settings and small helpers of the tool.

settings.json   what belongs to the site: start commit, areas, distances, limits
local.json      folders outside the repository, git-ignored (or the file named in
                GROUND25_LOCAL). See README.md for its keys

Everything of the site is read from the commit "start", never from the working copy,
so a second run starts from the same bytes and gives the same bytes."""
import gzip
import json
import os
import struct
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCAL = json.loads(Path(os.environ.get('GROUND25_LOCAL', HERE/'local.json')).read_text(encoding='utf8'))
SET = json.loads((HERE/'settings.json').read_text(encoding='utf8'))
SET.update(LOCAL.get('settings', {}))
AREAS, START, STEP, TILE = SET['areas'], SET['start'], SET['step'], SET['tile']
DATA = Path(LOCAL['data'])
REPO = Path(LOCAL.get('repository', ROOT))      # where git is asked; other than ROOT only while the tool itself is worked on
NEW = {k: Path(LOCAL.get(k, DATA/k)) for k in ('map', 'inventory', 'doors')}       # where the other parts write
DOORS = NEW['doors']
DECISIONS = Path(LOCAL.get('decisions', HERE/'decisions'))
CACHE = Path(LOCAL.get('cache', DATA/'tool'/'cache'))
# A run reads copies of map and inventory in the cache, so that new versions of them do not disturb it.
# cache.ready() names them in the environment, for this process and those it starts
MAP, THINGS = (Path(os.environ.get('GROUND25_'+k, CACHE/k.lower())) for k in ('MAP', 'THINGS'))


# ---- Files of the start commit
_git = {}


def committed(path):
    """Bytes of a file of the commit, path from the top of the repository. One git process per process of ours"""
    pid = os.getpid()
    if pid not in _git:
        _git[pid] = subprocess.Popen(['git', '-C', str(REPO), 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=1 << 20)
    git = _git[pid]
    git.stdin.write(f'{START}:{path}\n'.encode())
    git.stdin.flush()
    head = git.stdout.readline().split()
    if head[-1] == b'missing':
        raise FileNotFoundError(path)
    data = git.stdout.read(int(head[2]))
    git.stdout.read(1)
    return data


def full(path):
    """Site paths are relative to public/, except src/ and tools/"""
    return path if path.startswith(('src/', 'tools/')) else 'public/'+path


def wrap(path, data):
    zipped = data[:2] == b'\x1f\x8b'
    return SimpleNamespace(path=path, bytes=data, zipped=zipped, raw=gzip.decompress(data) if zipped else data)


def start(path):
    return wrap(path, committed(full(path)))


@lru_cache(40)
def table(path):
    if LOCAL.get('only'):                       # one.sh: the lists of the finished site, with the steps and small things in it
        return json.loads((Path(LOCAL['present'])/path).read_text(encoding='utf8'))
    return json.loads(start(path).raw)


class Out:
    """Folder with the changed files of a run. Files that equal the commit are not kept in it"""

    def __init__(self, folder, level=9):
        self.folder, self.level = Path(folder), level

    def save(self, file, raw):
        """Returns the size of the file on disk"""
        target = self.folder/full(file.path)
        if raw == file.raw:
            target.unlink(missing_ok=True)
            return len(file.bytes)
        data = gzip.compress(raw, self.level, mtime=0) if file.zipped else bytes(raw)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name+'.part')
        part.write_bytes(data)
        os.replace(part, target)
        return len(data)

    def read(self, path):
        """The file as it is after the run"""
        target = self.folder/full(path)
        return wrap(path, target.read_bytes()) if target.exists() else start(path)


def hits(box, other):
    return other[0] < box[2] and other[2] > box[0] and other[1] < box[3] and other[3] > box[1]


@lru_cache(8)
def lists(box=(-1e5, -1e5, 1e5, 1e5)):
    """The files with something in the box, like files() of area.mjs. index, at: where the byte column of the file is"""
    out = dict(ground=[], props=[], buildings=[], plants=[], beds=[])
    for s, (name, tiles) in enumerate(table('ground/cells/index.json')):
        for i, q in enumerate(tiles):
            if hits(box, q):
                out['ground'].append(dict(path=f'ground/cells/{name}.{i}.bin', name=f'{name}.{i}', box=q[:4], index='ground/cells/index.json', at=(s, 1, i, 4)))
    cells = table('props/cells/index.json')
    for k, (tier, i, j, *q) in enumerate(table('props/index.json')):
        key = f'{tier}_{i}_{j}'
        if key in cells:
            for n, q in enumerate(cells[key]):
                if hits(box, q):
                    out['props'].append(dict(path=f'props/cells/{key}_{n}.bin', tier=tier, box=q[:4], index='props/cells/index.json', at=(key, n, 4)))
        elif hits(box, q):
            out['props'].append(dict(path=f'props/{key}.bin', tier=tier, box=q[:4], index='props/index.json', at=(k, 8)))
    for b in table('buildings/index.json'):
        (x, y, z), q = b['origin'], b['bounds']
        q = [x+q[0], z+q[2], x+q[3], z+q[5]]
        if hits(box, q):
            out['buildings'].append(dict(path=f"buildings/{b['uid']}.bin", uid=b['uid'], code=b.get('code'), origin=(x, y, z), box=q))
    for c in table('trees/cells/index.json')['cells']:
        q = [c['x0'], c['z0'], c['x1'], c['z1']]
        if hits(box, q):
            out['plants'].append(dict(path=f"trees/cells/{c['name']}.bin", name=c['name'], box=q))
    out['plants'].append(dict(path='trees/cells/trunks.bin', name='trunks', box=[-1e5, -1e5, 1e5, 1e5]))
    for name, x, z in table('beds/index.json')['cells']:
        if hits(box, [x, z, x+64, z+64]):
            out['beds'].append(dict(path=f'beds/{name}.bin', x0=x, z0=z, box=[x, z, x+64, z+64]))
    return out


# ---- Rasters
class Grid:
    """Square cells: value at the centre x0 + (i + .5) step, bilinear between"""

    def __init__(self, a, x0, z0, step=STEP):
        self.a, self.x0, self.z0, self.step = a, x0, z0, step

    def at(self, x, z, a=None):
        a = self.a if a is None else a
        u = np.clip((np.asarray(x, 'f8')-self.x0)/self.step-.5, 0, a.shape[1]-1.000001)
        v = np.clip((np.asarray(z, 'f8')-self.z0)/self.step-.5, 0, a.shape[0]-1.000001)
        i, j = u.astype('i8'), v.astype('i8')
        s, t = u-i, v-j
        return (a[j, i]*(1-s)+a[j, i+1]*s)*(1-t)+(a[j+1, i]*(1-s)+a[j+1, i+1]*s)*t

    def cell(self, x, z):
        return (np.floor((np.asarray(z)-self.z0)/self.step).astype('i8'), np.floor((np.asarray(x)-self.x0)/self.step).astype('i8'))

    def centres(self):
        h, w = self.a.shape
        return np.meshgrid(self.x0+(np.arange(w)+.5)*self.step, self.z0+(np.arange(h)+.5)*self.step)


class Raster:
    """A large grid on disk, read in windows. Beyond its border: outside"""

    def __init__(self, path, corner, step, outside=0., unit=None):
        """unit: heights stored as whole numbers of this size; the lowest number stands for none"""
        self.a, self.corner, self.step, self.outside, self.unit = np.load(path, mmap_mode='r'), corner, step, outside, unit

    def window(self, x0, z0, nx, nz, step=STEP):
        """Values at the centres of nz by nx cells of size step, bilinear"""
        u = (x0+(np.arange(nx)+.5)*step-self.corner[0])/self.step-.5
        v = (z0+(np.arange(nz)+.5)*step-self.corner[1])/self.step-.5
        out = np.full((nz, nx), self.outside, 'f8')
        h, w = self.a.shape
        c, r = np.flatnonzero((u >= -.5) & (u <= w-.5)), np.flatnonzero((v >= -.5) & (v <= h-.5))
        if len(c) and len(r):
            u, v = np.clip(u[c], 0, w-1.000001), np.clip(v[r], 0, h-1.000001)
            i, j = u.astype('i8'), v.astype('i8')
            s, t = u-i, (v-j)[:, None]
            a = np.asarray(self.a[j[0]:j[-1]+2, i[0]:i[-1]+2], 'f8')
            if self.unit:
                a = np.where(a == -32768, np.nan, a*self.unit[0]+self.unit[1])
            i, j = i-i[0], j-j[0]
            up, low = a[j], a[j+1]
            out[r[0]:r[-1]+1, c[0]:c[-1]+1] = (up[:, i]*(1-s)+up[:, i+1]*s)*(1-t)+(low[:, i]*(1-s)+low[:, i+1]*s)*t
        return out

    def cells(self, x0, z0, nx, nz, step=STEP, outside=0):
        """The cell that holds each centre, for codes"""
        i = np.floor((x0+(np.arange(nx)+.5)*step-self.corner[0])/self.step).astype('i8')
        j = np.floor((z0+(np.arange(nz)+.5)*step-self.corner[1])/self.step).astype('i8')
        out = np.full((nz, nx), outside, self.a.dtype)
        h, w = self.a.shape
        c, r = np.flatnonzero((i >= 0) & (i < w)), np.flatnonzero((j >= 0) & (j < h))
        if len(c) and len(r):
            a = np.asarray(self.a[j[r[0]]:j[r[-1]]+1, i[c[0]]:i[c[-1]]+1])
            out[r[0]:r[-1]+1, c[0]:c[-1]+1] = a[j[r]-j[r[0]]][:, i[c]-i[c[0]]]
        return out


class Below:
    """Rays down on triangles (n,3,3) float64"""

    def __init__(self, tri, upright=False):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        # Upright faces cannot be stood on, and slivers answer a ray at random
        area = (tri[:, 1, 0]-tri[:, 0, 0])*(tri[:, 2, 2]-tri[:, 0, 2])-(tri[:, 1, 2]-tri[:, 0, 2])*(tri[:, 2, 0]-tri[:, 0, 0])
        self.keep = np.arange(len(tri)) if upright else np.flatnonzero(np.abs(area) > 1e-7)
        self.tri = tri
        self.o = np.zeros(3)
        if len(tri):
            self.o[[0, 2]] = np.round((tri[:, :, [0, 2]].min((0, 1))+tri[:, :, [0, 2]].max((0, 1)))/2)
        self.scene = rs.EmbreeScene()
        if len(self.keep):
            TriangleMesh(self.scene, (tri[self.keep]-self.o).astype('f4'))

    def hit(self, x, z, top=300.):
        """id of the triangle below (-1: none) and the weights of its corners"""
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        id, W = self._hit(x, z, top)
        # A ray can slip through the seam of two triangles: look a hair beside it
        for step in (.002, .01):
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                lost = np.flatnonzero(id < 0)
                if not len(lost):
                    return id, W
                id[lost], W[lost] = self._hit(x[lost]+a*step, z[lost]+b*step, top)
        return id, W

    def _hit(self, x, z, top):
        if not len(x) or not len(self.keep):
            return np.full(len(x), -1), np.zeros((len(x), 3))
        o = np.empty((len(x), 3), 'f4')
        o[:, 0], o[:, 1], o[:, 2] = x-self.o[0], top, z-self.o[2]
        d = np.zeros_like(o)
        d[:, 1] = -1
        id = self.scene.run(o, d, query='INTERSECT')
        ok = id >= 0
        id = np.where(ok, self.keep[np.where(ok, id, 0)], 0)
        a, b, c = (self.tri[id, k] for k in range(3))
        bx, bz, cx, cz, qx, qz = b[:, 0]-a[:, 0], b[:, 2]-a[:, 2], c[:, 0]-a[:, 0], c[:, 2]-a[:, 2], x-a[:, 0], z-a[:, 2]
        det = bx*cz-bz*cx
        with np.errstate(divide='ignore', invalid='ignore'):
            v, w = (qx*cz-qz*cx)/det, (qz*bx-qx*bz)/det
        # The ray is float32, so a hit may lie a hair beside the triangle
        W = np.clip(np.stack([1-v-w, v, w], 1), 0, 1)
        W /= np.maximum(W.sum(1, keepdims=True), 1e-12)
        return np.where(ok, id, -1), W

    def height(self, x, z):
        id, w = self.hit(np.ravel(x), np.ravel(z))
        if not len(self.tri):
            return np.full(np.shape(x), np.nan)
        return np.where(id >= 0, (self.tri[id, :, 1]*w).sum(1), np.nan).reshape(np.shape(x))

    def ray(self, x, y, z, up=False):
        """Distance to the next face straight up or down"""
        o = np.stack([np.ravel(x)-self.o[0], np.ravel(y), np.ravel(z)-self.o[2]], 1).astype('f4')
        if not len(self.keep):
            return np.full(np.shape(x), 1e9)
        d = np.zeros_like(o)
        d[:, 1] = 1 if up else -1
        return self.scene.run(o, d, query='DISTANCE').reshape(np.shape(x)).astype('f8')


def smooth(t):
    t = np.clip(t, 0, 1)
    return t*t*t*(t*(6*t-15)+10)


def spread(tri, step=.12):
    """Points on triangles, at most step apart: (points, number of the triangle)"""
    e = np.linalg.norm(tri-np.roll(tri, 1, 1), axis=2).max(1)
    n = np.clip(np.ceil(e/step), 1, 400).astype(int)
    P, I = [np.empty((0, 3))], [np.empty(0, int)]
    for k in np.unique(n):
        i = np.flatnonzero(n == k)
        a, b = np.meshgrid(np.arange(k+1), np.arange(k+1))
        a, b = a[a+b <= k]/k, b[a+b <= k]/k
        for part in np.array_split(i, max(1, len(i)*len(a)//4000000)):
            t = tri[part]
            P.append((t[:, None, 0]*(1-a-b)[None, :, None]+t[:, None, 1]*a[None, :, None]+t[:, None, 2]*b[None, :, None]).reshape(-1, 3))
            I.append(np.repeat(part, len(a)))
    return np.concatenate(P), np.concatenate(I)
