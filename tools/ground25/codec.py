"""The same files as codec.mjs, for numpy. Heights are changed inside the packed
bytes: only the planes with y (and the normals, if given) are written again, so
the number and order of corners and triangles cannot change, and a change of
zero gives the same bytes back.

    from codec import load, store, area, Cell, Tile, Plants, Beds, StandIn
    f = load('props/2_0_0.bin'); t = Tile(f.raw)
    store(f, t.raised(dy))              # dy in metres, one per corner

Tile heights move in steps of 1/8192 m, bed plants 1/512 m, the stand-in ground
5 mm. The others are Float32.   python codec.py    tests every file of the area.
"""
import gzip
import json
from pathlib import Path
import struct
import subprocess
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def load(path, base=ROOT/'public'):
    data = (base/path).read_bytes()
    zipped = data[:2] == b'\x1f\x8b'
    return SimpleNamespace(path=path, file=base/path, bytes=data, zipped=zipped, raw=gzip.decompress(data) if zipped else data)


def store(file, raw, target=None):
    """Writes only a changed payload. Returns the size for the index file."""
    data = file.bytes if raw == file.raw else gzip.compress(raw, 9, mtime=0) if file.zipped else raw
    target = Path(target or file.file)
    if data is not file.bytes or target != file.file:
        target.write_bytes(data)
    return len(data)


def area(box=(-175, -175, 125, 125)):
    """The lists of area.mjs."""
    code = f"import {{files}} from '{(ROOT/'tools/ground25/area.mjs').as_uri()}'; console.log(JSON.stringify(files({list(box)})))"
    return json.loads(subprocess.run(['node', '--input-type=module', '-e', code], check=True, capture_output=True).stdout)


def planes(raw, at, n, width=4):
    a = np.frombuffer(raw, 'u1', width*n, at).reshape(width, n)
    out = np.zeros(n, 'u4')
    for k in range(width):
        out |= a[k].astype('u4') << (8*k)
    return out


def put(raw, at, words, width=4):
    raw[at:at+width*len(words)] = b''.join((words >> 8*k & 255).astype('u1').tobytes() for k in range(width))


def unzig(z):
    return (z >> 1).astype('i4') ^ -(z & 1).astype('i4')


def zig(d):
    d = d.astype('i4')
    return ((d << 1) ^ (d >> 31)).view('u4')


class Cell:
    """A ground cell: xyz (n,3) float32, ns, kind, verge, index (m,3); the last paint//3 triangles are road paint."""

    def __init__(self, raw):
        self.raw = raw
        n, m, self.paint, used = struct.unpack_from('<4I', raw)
        self.n = n
        self.bits = np.stack([np.bitwise_xor.accumulate(planes(raw, 16+4*n*a, n)) for a in range(3)], 1)
        self.xyz = self.bits.view('<f4')
        self.ns = np.frombuffer(raw, 'i1', 3*n, 16+12*n).reshape(-1, 3)
        self.kind, self.verge = np.frombuffer(raw, 'u1', 2*n, 16+15*n).reshape(2, n)
        back = np.frombuffer(raw, 'u1', m, 16+17*n)
        index, source = np.empty(m, 'i8'), np.arange(m) - back
        index[back == 0] = np.cumsum(unzig(planes(raw, 16+17*n+m, used)), dtype='i4')
        while not np.array_equal(source[source], source):
            source = source[source]
        self.index = index[source].reshape(-1, 3)
        self.end = 16+17*n+m+4*used

    def order(self):
        """Numbers of the triangles in the cell this one was cut from (src/terrain-codec.js "sources"); without: 0, 1, 2 ..."""
        b = np.frombuffer(self.raw, 'u1', offset=self.end)
        if not len(b):
            return np.arange(len(self.index))
        last = np.flatnonzero(b < 128)
        first = np.r_[0, last[:-1]+1]
        shift = 7*(np.arange(len(b))-np.repeat(first, last-first+1))
        return np.cumsum(np.add.reduceat((b & 127).astype('i8') << shift, first))

    def raised(self, dy, ns=None):
        raw, n = bytearray(self.raw), self.n
        y = (self.xyz[:, 1].astype('f8') + dy).astype('<f4')
        y = np.where(np.asarray(dy) == 0, self.xyz[:, 1], y).astype('<f4').view('u4')
        put(raw, 16+4*n, y ^ np.r_[np.uint32(0), y[:-1]])
        if ns is not None:
            raw[16+12*n:16+15*n] = np.asarray(ns, 'i1').tobytes()
        return bytes(raw)


class Tile:
    """Props, building shells: xyz (n,3) float64, rgba, ns, index (m,3). rgba[:,3] is the material tag."""

    def __init__(self, raw):
        self.raw = raw
        self.n, m = struct.unpack_from('<II', raw)
        n = self.n
        self.steps = np.stack([np.cumsum(unzig(planes(raw, 8+4*n*a, n)), dtype='i4') for a in range(3)], 1)
        self.xyz = np.where(self.steps < 0, self.steps+1, self.steps)/8192
        self.rgba = np.frombuffer(raw, 'u1', 4*n, 8+12*n).reshape(-1, 4)
        self.ns = np.frombuffer(raw, 'i1', 3*n, 8+16*n).reshape(-1, 3)
        width = 2 if n < 65536 else 4
        index = np.cumsum(unzig(planes(raw, 8+19*n+n % 4, m, width)), dtype='i4')
        self.index = (index & 65535 if width == 2 else index).reshape(-1, 3)

    def raised(self, dy, ns=None):
        raw, n, q = bytearray(self.raw), self.n, self.steps[:, 1]
        move = np.rint(np.broadcast_to(dy, n)*8192).astype('i4')
        new = np.where(q < 0, q+1, q) + move
        # Negative numbers are stored one lower, so that -0 stays apart from 0
        new = np.where(move == 0, q, np.where(new < 0, new-1, new)).astype('i4')
        put(raw, 8+4*n, zig(np.diff(new, prepend=np.int32(0))))
        if ns is not None:
            raw[8+16*n:8+19*n] = np.asarray(ns, 'i1').tobytes()
        return bytes(raw)


class Plants:
    """trees/cells/*.bin: id, species, xyz (n,3) float32 absolute, axes (n,3,3) in 1/2048"""

    def __init__(self, raw):
        self.raw = raw
        b = np.frombuffer(raw, 'u1').reshape(35, -1)
        self.n = b.shape[1]
        self.id = np.cumsum(planes(raw, 0, self.n), dtype='u4')
        self.species = b[4]
        self.xyz = b[5:17].T.copy().view('<f4')
        self.axes = b[17:35].T.copy().view('<i2').reshape(-1, 3, 3)

    def raised(self, dy):
        raw, n = bytearray(self.raw), self.n
        y = (self.xyz[:, 1].astype('f8') + dy).astype('<f4')
        put(raw, 9*n, np.where(np.asarray(dy) == 0, self.xyz[:, 1], y).astype('<f4').view('u4'))
        return bytes(raw)


class Beds:
    """beds/c<x0>_<z0>.bin: rows (n,8) u2, xyz (n,3)"""

    def __init__(self, raw, x0, z0):
        self.raw = raw
        self.rows = np.frombuffer(raw, '<u2').reshape(-1, 8)
        self.xyz = np.c_[x0+(self.rows[:, 1]+.5)/1024, self.rows[:, 2]/512, z0+(self.rows[:, 3]+.5)/1024]

    def raised(self, dy):
        rows = self.rows.copy()
        rows[:, 2] = np.rint(rows[:, 2] + np.asarray(dy)*512)
        return rows.tobytes()


class StandIn:
    """Both base.bin: corners and centres (h,w) of an 8 m grid in 5 mm steps, x/z of the corners, centres 4 m further."""

    def __init__(self, raw):
        self.raw = raw
        left, top, nx, nz = raw[:4]
        self.w, self.h = nx*32+1, nz*32+1
        size = self.w*self.h
        self.x, self.z = (left-5)*256+8.*np.arange(self.w), (12-top)*256+8.*np.arange(self.h)
        self.corners = self._sum(unzig(planes(raw, 4, size, 2)))
        self.centres = unzig(planes(raw, 4+2*size, size, 2)).reshape(self.h, self.w) + self._mean(self.corners)

    def _sum(self, d):
        """Undo d = q[k]-q[k-1]-q[k-w]+q[k-w-1], where k-1 runs on over the end of a row"""
        w, q = self.w, np.zeros(self.w*self.h, 'i8')
        q[:w] = np.cumsum(d[:w])
        for r in range(1, self.h):
            # e[k] = q[k]-q[k-w] is a running sum along the whole array
            q[r*w:(r+1)*w] = q[(r-1)*w:r*w] + (q[r*w-1]-(q[(r-1)*w-1] if r > 1 else 0)) + np.cumsum(d[r*w:(r+1)*w])
        return q.reshape(self.h, w)

    def _mean(self, q):
        """cornerMean of src/terrain-fallback.js. Past the end it is NaN, which counts as 0."""
        f, w = np.r_[q.ravel(), np.zeros(self.w+1, 'i8')], self.w
        k = np.arange(q.size)
        total = f[k]+f[k+1]+f[k+w]+f[k+w+1]
        out = np.floor(total/4+.5).astype('i8')
        out[k+w+1 >= q.size] = 0
        return out.reshape(q.shape)

    def changed(self, corners, centres):
        """New heights in the same 5 mm steps"""
        raw, w, q = bytearray(self.raw), self.w, corners.ravel().astype('i8')
        size = q.size
        at = lambda s: np.r_[np.zeros(s, 'i8'), q[:-s]]
        put(raw, 4, (zig((q-at(1)-at(w)+at(w+1)).astype('i2')) & 65535), 2)
        put(raw, 4+2*size, (zig((centres-self._mean(corners)).ravel().astype('i2')) & 65535), 2)
        return bytes(raw)


def main():
    from collections import Counter
    from concurrent.futures import ThreadPoolExecutor
    lists = area()

    def check(job):
        kind, f = job
        file = load(f['path'])
        if kind == 'beds':
            t = Beds(file.raw, f['x0'], f['z0'])
            return kind, t.raised(0) == file.raw
        t = dict(ground=Cell, props=Tile, buildings=Tile, plants=Plants)[kind](file.raw)
        up = type(t)(t.raised(np.full(t.n, .125)))
        rest = np.array_equal(up.xyz[:, [0, 2]], t.xyz[:, [0, 2]]) and np.abs(up.xyz[:, 1]-t.xyz[:, 1]-.125).max(initial=0) < 1e-5
        return kind, t.raised(np.zeros(t.n)) == file.raw and bool(rest)

    jobs = [(k, f) for k in ('ground', 'props', 'buildings', 'plants', 'beds') for f in lists[k]]
    with ThreadPoolExecutor(4) as pool:
        print(Counter(pool.map(check, jobs)))
    for name in ('ground/cells/base.bin', 'shore/ground/base.bin'):
        file = load(name)
        t = StandIn(file.raw)
        print(name, 'same' if t.changed(t.corners, t.centres) == file.raw else 'DIFFERS', t.w, t.h, t.corners.min()/200, t.corners.max()/200)


if __name__ == '__main__':
    main()
