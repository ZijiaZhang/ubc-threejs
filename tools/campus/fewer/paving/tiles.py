"""The street tiles, their lists and their light coordinates, read from any state and written back.

A tile (public/props/*.bin, src/tile-codec.js) may have a third part behind its indices:

    padding to four bytes
    u32  0x544E494A "JINT"
    u32  first corner with distances        u32  how many corners
    u32  name of the light coordinates, 0: those of the published bake
    u32  in how many files they lie
    u16  four distances for each of these corners, each column as its difference to the
         corner before, in two byte planes

The distances are those of src/paver-edges.js (0.1 mm); a set top bit in the four of them
spells the kind of joint, see joint-kinds.json.
"""
import gzip
import json
import struct
import zlib
from pathlib import Path

import numpy as np

MAGIC = 0x544E494A
NONE = 65535        # no light coordinate


def _planes(delta, width):
    n = delta.size // (delta.shape[0] if delta.ndim > 1 else 1)
    return np.ascontiguousarray(delta).view('u1').reshape(-1, n, width).transpose(0, 2, 1).tobytes()


class Tile:
    """Corners (1/8192 m), finish, normals, faces, and what the third part says."""

    def __init__(self, raw):
        raw = gzip.decompress(raw)
        n, c = struct.unpack_from('<II', raw)
        planes = np.frombuffer(raw, 'u1', 12*n, 8).reshape(3, 4, n)
        d = planes.transpose(0, 2, 1).copy().view('<u4').reshape(3, n)
        q = np.cumsum((d >> 1).astype('i4') ^ -(d & 1).astype('i4'), axis=1, dtype='i4')
        self.zero = q == -1                     # the sign of a zero is kept
        self.pos = np.where(q < 0, q+1, q).T.astype('i4')
        self.zero = self.zero.T
        self.ink = np.frombuffer(raw, 'u1', 4*n, 8+12*n).reshape(n, 4).copy()
        self.normal = np.frombuffer(raw, 'i1', 3*n, 8+16*n).reshape(n, 3).copy()
        w, at = 2 if n < 65536 else 4, 8+19*n+n % 4
        d = np.frombuffer(raw, 'u1', w*c, at).reshape(w, c).T.copy().view(f'<u{w}').ravel()
        f = np.cumsum((d >> 1).astype('i8') ^ -(d & 1).astype('i8')).reshape(-1, 3)
        self.faces = (f & 65535 if w == 2 else f).astype('i4')
        self.first, self.edges, self.light, self.files = n, np.zeros((0, 4), 'u2'), 0, 0
        self.been = False                       # changed before by a tool of this folder
        at += w*c
        at += -at % 4
        if at+20 <= len(raw) and struct.unpack_from('<I', raw, at)[0] == MAGIC:
            self.been = True
            _, self.first, m, self.light, self.files = struct.unpack_from('<5I', raw, at)
            b = np.frombuffer(raw, 'u1', 8*m, at+20).reshape(4, 2, m).astype('u2')
            self.edges = np.cumsum(b[:, 0] | b[:, 1] << 8, axis=1, dtype='u2').T

    def pack(self, level=9):
        n, c = len(self.pos), self.faces.size
        q = np.where((self.pos < 0) | self.zero, self.pos-1, self.pos).T.astype('i4')
        d = np.diff(q, axis=1, prepend=0).astype('i8')
        z = ((d << 1) ^ (d >> 31)).astype('<u4')
        out = [struct.pack('<II', n, c), _planes(z, 4), self.ink.astype('u1').tobytes(),
               self.normal.astype('i1').tobytes(), bytes(n % 4)]
        w, d = 2 if n < 65536 else 4, np.diff(self.faces.ravel().astype('i8'), prepend=0)
        if w == 2:
            d = (d+32768) % 65536-32768
            z = (((d << 1) ^ (d >> 15)) & 65535).astype('<u2')
        else:
            z = ((d << 1) ^ (d >> 31)).astype('<u4')
        out.append(_planes(z, w))
        if self.been:
            size = sum(map(len, out))
            d = np.diff(self.edges.astype('i8').T, axis=1, prepend=0).astype('<u2')
            out += [bytes(-size % 4), struct.pack('<5I', MAGIC, self.first, len(self.edges), self.light, self.files),
                    _planes(d, 2) if len(self.edges) else b'']
        return gzip.compress(b''.join(out), level, mtime=0)


class Site:
    """tiles, light: folders one after the other, the first that has a file gives it."""

    def __init__(self, tiles, light=()):
        self.roots, self.lights = [Path(p) for p in tiles], [Path(p) for p in light]
        self.rows = json.loads(self.read('index.json'))
        self.cells = json.loads(self.read('cells/index.json'))
        self.paving = json.loads(gzip.decompress(self.read('paving.bin')))
        thin = self.read('thinned.bin', False)
        self.thinned = json.loads(gzip.decompress(thin)) if thin else {'version': '', 'tiles': {}}
        self.names, self.box = [], []
        for row in self.rows:
            key = '_'.join(map(str, row[:3]))
            if key in self.cells:
                for i, c in enumerate(self.cells[key]):
                    self.names.append(f'{key}_{i}')
                    self.box.append(c[:4])
            else:
                self.names.append(key)
                self.box.append(row[3:7])
        self.pages = {}
        if not self.lights:
            return
        index = json.loads(gzip.decompress(self._light('index.bin')))
        self.pages = {m[0]: (m[1], m[2]) for m in index['meshes'] if m[0].startswith('props/')}

    @staticmethod
    def file(name):
        return ('cells/' if name.count('_') == 3 else '')+name+'.bin'

    def read(self, path, needed=True):
        for root in self.roots:
            if (root/path).is_file():
                return (root/path).read_bytes()
        if needed:
            raise FileNotFoundError(path)

    def _light(self, path):
        for root in self.lights:
            if (root/path).is_file():
                return (root/path).read_bytes()
        raise FileNotFoundError(path)

    def tile(self, name):
        """The tile with the paving of paving.bin written into its finish."""
        tile = Tile(self.read(self.file(name)))
        runs = self.paving.get(name)
        if runs and runs[0] == len(tile.pos):
            v = 0
            for skip, count in zip(runs[1::2], runs[2::2]):
                tile.ink[v+skip:v+skip+count, 3] = 11
                v += skip+count
        return tile

    def uv(self, name, tile):
        """Light coordinates of the corners (quarter texels, 65535: none) and the faces with the copies
        that a seam of the light needs: corners from len(tile.pos) on, `source` says of which corner."""
        if ('props/'+self.file(name)[:-4]) not in self.pages:
            return None
        base, files = self.pages['props/'+self.file(name)[:-4]]
        stem = f'{base}/uv-'
        if tile.light:
            stem, files = f'{base}/uv-{tile.light:08x}-', tile.files
        raw = gzip.decompress(b''.join(self._light(f'{stem}{i}.bin') for i in range(files)))
        n, m, k, _ = struct.unpack_from('<4I', raw)
        b = np.frombuffer(raw, 'u1', 4*(n+m), 16).reshape(4, n+m).cumsum(1, dtype='u1').astype('i4')
        uv = np.c_[b[0]+256*b[1], b[2]+256*b[3]]
        source = np.frombuffer(raw, '<u4', m, 16+4*(n+m)).astype('i8')
        patches = np.frombuffer(raw, '<u4', 6*k, 16+4*(n+2*m)).reshape(-1, 6).astype('i8')
        thin = self.thinned['tiles'].get(name)
        if thin:
            # The page keeps the light coordinates of the bake and leaves out corners.
            assert thin[0] == n, name
            kept = np.ones(n, bool)
            for first, count in zip(thin[1::2], thin[2::2]):
                kept[first:first+count] = False
            new = np.full(n+m, -1)
            new[:n][kept] = np.arange(kept.sum())
            alive = kept[source]
            new[n:][alive] = kept.sum()+np.arange(alive.sum())
            uv, source, patches = uv[np.r_[kept, alive]], new[source[alive]], new[patches]
            patches = patches[(patches >= 0).all(1)]
            n = int(kept.sum())
        assert n == len(tile.pos), f'{name}: light for {n} corners, the tile has {len(tile.pos)}'
        faces = tile.faces.copy()
        if len(patches):
            key = lambda f: (f[:, 0].astype('i8')*(1 << 21)+f[:, 1])*(1 << 21)+f[:, 2]
            own, want = key(faces), key(patches[:, :3])
            order, turn = np.argsort(own, kind='stable'), np.argsort(want, kind='stable')
            want = want[turn]
            at = np.searchsorted(own[order], want)
            # The second of two equal triangles takes the second patch.
            start = np.r_[0, np.flatnonzero(np.diff(want))+1]
            at += np.arange(len(want))-np.repeat(start, np.diff(np.r_[start, len(want)]))
            assert (own[order][at] == want).all(), name
            faces[order[at]] = patches[turn][:, 3:]
        return base, files, uv, source, faces


def pack_light(uv, copies, patches):
    """-> name, parts"""
    n = len(uv)
    b = np.c_[uv[:, 0] & 255, uv[:, 0] >> 8, uv[:, 1] & 255, uv[:, 1] >> 8].T.astype('i4')
    raw = struct.pack('<4I', n-len(copies), len(copies), len(patches), 1)
    raw += np.diff(b, axis=1, prepend=0).astype('u1').tobytes()
    raw += np.asarray(copies, '<u4').tobytes()+np.asarray(patches, '<u4').tobytes()
    data = gzip.compress(raw, 9, mtime=0)
    files = max(1, -(-len(data)//(380*1024)))
    cut = [len(data)*i//files for i in range(files+1)]
    return zlib.crc32(raw) or 1, [data[a:b] for a, b in zip(cut, cut[1:])]
