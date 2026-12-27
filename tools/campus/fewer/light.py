"""The baked light of a tile: where each corner lies in the light pictures. Only read, never written: tiles keep
the numbers of their corners (thinned.bin tells the page which are gone)."""
import gzip
import json
from pathlib import Path
import struct

import numpy as np


def spread(pairs, n):
    f = np.zeros(n, bool)
    v = 0
    for a, b in zip(pairs[::2], pairs[1::2]):
        f[v+a:v+a+b] = True
        v += a+b
    return f


def thinned(site):
    """props/thinned.bin: file -> [corners it had, how many stay, how many went, stay, went ...]. tools/lod-small writes
    the number of the first corner of every gap instead; that is read as well"""
    r = site.json('props/thinned.bin', {'tiles': {}, 'gaps': True})
    if r.get('gaps'):
        return r['tiles']
    out = {}
    for id, (n, *v) in r['tiles'].items():
        out[id], end = [n], 0
        for a, b in zip(v[::2], v[1::2]):
            out[id] += [a-end, b]
            end = a+b
    return out


class Light:
    """thin: the rows of thinned.bin, for tiles that lost corners after their light was made. With them a tile is asked by
    the numbers its corners have now, without them by the numbers in the light"""

    def __init__(self, folder, thin=None):
        self.thin = thin or {}
        self.folder = Path(folder)
        self.by = {m[0]: m for m in json.loads(gzip.decompress((self.folder/'index.bin').read_bytes()))['meshes']}
        self.kept = {}

    def tile(self, id):
        """place in quarter texels (n,2), -1 without light; corners on the border of two pictures. None: no light for this tile"""
        if id in self.kept:
            return self.kept[id]
        m = self.by.get('props/cells/'+id) or self.by.get('props/'+id)
        r = None
        if m:
            raw = gzip.decompress(b''.join((self.folder/str(m[1])/f'uv-{i}.bin').read_bytes() for i in range(m[2])))
            n, more, k, _ = struct.unpack_from('<4I', raw)
            s = n+more
            b = np.frombuffer(raw, 'u1', 4*s, 16).reshape(4, s).cumsum(1, dtype='u1').astype('i4')
            uv = np.stack([b[0]+256*b[1], b[2]+256*b[3]], 1)[:n]
            uv[(uv == 65535).all(1)] = -1
            patch = np.frombuffer(raw, '<u4', 6*k, 16+4*(s+more)).reshape(-1, 6)
            seam = np.zeros(n, bool)
            seam[patch[:, :3][patch[:, 3:] >= n]] = True
            if id in self.thin:
                org = np.flatnonzero(~spread(self.thin[id][1:], self.thin[id][0]))
                org = org[org < n]
                uv, seam = uv[org], seam[org]
            r = uv, seam
        self.kept[id] = r
        if len(self.kept) > 60:
            self.kept.pop(next(iter(self.kept)))
        return r
