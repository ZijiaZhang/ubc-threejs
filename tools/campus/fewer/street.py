"""The street tiles as this tool reads and writes them. Folders like public/ lie over one another, the first
that has a file wins, so any state of the tiles can go in: the published one, or that of another tool."""
import collections
import gzip
import json
import os
from pathlib import Path
import sys

for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path[1:1] = [str(TOOLS/'things25'), str(TOOLS/'ground25')]
import codec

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


class Site:
    def __init__(self, layers):
        self.layers = [Path(q) for q in str(layers).split(';') if q]
        self.kept, self.size = collections.OrderedDict(), 0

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
        t = codec.Tile(self.raw(path))
        r = np.rint(t.xyz*8192).astype('i4'), np.array(t.rgba), np.array(t.ns), t.index.astype('i4')
        self.kept[path] = r
        self.size += sum(a.nbytes for a in r)
        while self.size > getattr(self, "cap", 900e6) and len(self.kept) > 1:
            self.size -= sum(a.nbytes for a in self.kept.popitem(last=False)[1])
        return r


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
