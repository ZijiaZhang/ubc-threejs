"""The street tiles as this tool reads and writes them. Folders like public/ lie over one another, the first
that has a file wins, so any state of the tiles can go in: the published one, or that of another tool."""
import collections
import gzip
import json
import os
from pathlib import Path
import struct
import sys

for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path[1:1] = [str(TOOLS/'things25'), str(TOOLS/'ground25')]
import codec

JOINTS = 0x544e494a
INK = np.array([1 << 24, 1 << 16, 1 << 8, 1], 'u4')


def full_speed():
    """Windows runs programs without a window on its small cores; ask for the usual ones for this process"""
    if os.name != 'nt':
        return
    import ctypes

    class Power(ctypes.Structure):
        _fields_ = [('version', ctypes.c_ulong), ('control', ctypes.c_ulong), ('state', ctypes.c_ulong)]
    k = ctypes.WinDLL('kernel32')
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetProcessInformation(ctypes.c_void_p(k.GetCurrentProcess()), 4, ctypes.byref(Power(1, 1, 0)), 12)


def ink(c):
    """colour and kind of a corner as one number"""
    return c.astype('u4')@INK


def joints(raw):
    """what tools/campus/fewer/paving hangs behind the triangles of a file: the first corner with distances to the joints
    around its stone, the distances (m,4), the name of the light coordinates that belong to the file (0: those of the
    bake) and in how many files they lie. None when there is nothing"""
    n, m = struct.unpack_from('<II', raw)
    at = 8+19*n+n % 4+m*(2 if n < 65536 else 4)
    at += -at % 4
    if at+20 > len(raw) or struct.unpack_from('<I', raw, at)[0] != JOINTS:
        return None
    _, first, m, light, files = struct.unpack_from('<5I', raw, at)
    b = np.frombuffer(raw, 'u1', 8*m, at+20).reshape(4, 2, m).astype('u2')
    return first, np.cumsum(b[:, 0] | b[:, 1] << 8, axis=1, dtype='u2').T, light, files


def with_joints(raw, first, edges, light, files):
    d = np.diff(edges.astype('i8').T, axis=1, prepend=0).astype('<u2')
    planes = np.stack([d & 255, d >> 8], 1).astype('u1')
    return raw+bytes(-len(raw) % 4)+struct.pack('<5I', JOINTS, first, len(edges), light, files)+planes.tobytes()


class Site:
    def __init__(self, layers):
        self.layers = [Path(q) for q in str(layers).split(';') if q]
        self.kept, self.size, self.more = collections.OrderedDict(), 0, {}

    def file(self, path):
        for p in self.layers:
            if (p/path).is_file():
                return p/path
        raise FileNotFoundError(path)

    def raw(self, path):
        b = self.file(path).read_bytes()
        return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b

    def json(self, path, other=None):
        try:
            return json.loads(self.raw(path))
        except FileNotFoundError:
            if other is None:
                raise
            return other

    def tiles(self):
        """every file: path, id, tier, parent row, place in heights.json (or -1), box, corners not needed"""
        if hasattr(self, '_tiles'):
            return self._tiles
        cells, k, out = self.json('props/cells/index.json'), 0, []
        for row, (tier, i, j, *q) in enumerate(self.json('props/index.json')):
            key = f'{tier}_{i}_{j}'
            for n, b in enumerate(cells[key]) if key in cells else [(None, q)]:
                id = key if n is None else f'{key}_{n}'
                out.append(dict(path='props/'+('' if n is None else 'cells/')+id+'.bin', id=id, tier=tier, key=key, cell=(i, j), part=n, row=row,
                                span=k if tier < 2 else -1, box=b[:4]))
                k += tier < 2
        self._tiles = out
        return out

    def tile(self, path):
        """corners in steps of 1/8192 m, colour, normals, triangles. Keeps the last ones read"""
        if path in self.kept:
            self.kept.move_to_end(path)
            return self.kept[path]
        raw = self.raw(path)
        t = codec.Tile(raw)
        self.more[path] = joints(raw)
        r = np.rint(t.xyz*8192).astype('i4'), np.array(t.rgba), np.array(t.ns), t.index.astype('i4')
        self.kept[path] = r
        self.size += sum(a.nbytes for a in r)
        while self.size > getattr(self, "cap", 900e6) and len(self.kept) > 1:
            old, a = self.kept.popitem(last=False)
            self.size -= sum(x.nbytes for x in a)
            self.more.pop(old)
        return r

    def joints(self, path):
        self.tile(path)
        return self.more[path]


def keys(p, c):
    """a number for every triangle from the places and colours of its corners, whatever their order.
    p: (n,3,3) steps, c: (n,3) colours as numbers"""
    q = p.astype('i8').view('u8')
    with np.errstate(over='ignore'):
        h = q[:, :, 0]*np.uint64(0x9E3779B97F4A7C15) ^ (q[:, :, 1]*np.uint64(0xC2B2AE3D27D4EB4F) + q[:, :, 2]*np.uint64(0x165667B19E3779F9))
        h ^= c.astype('u8')*np.uint64(0xD6E8FEB86659FD93)
        h ^= h >> np.uint64(29)
        h *= np.uint64(0xBF58476D1CE4E5B9)
        h ^= h >> np.uint64(32)
        s = h.sum(1)*np.uint64(0x94D049BB133111EB) + (h[:, 0] ^ h[:, 1] ^ h[:, 2])
        s ^= s >> np.uint64(31)
        return s*np.uint64(0x9FB21C651E98DF25)
