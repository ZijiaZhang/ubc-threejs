"""Which triangles of the tiles belong to which object of the exported scene.

They are found by the place of their three corners on the map (1/8192 m), whatever the number of the
corners, the order in the file or the height: the ground of 2025 moved many stones up or down, and other
steps take corners out of the tiles.
"""
import json
from pathlib import Path

import numpy as np


class Scene:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.objects = json.loads((self.folder/'site.json').read_text(encoding='utf8'))['objects']
        self.at, at = {}, 0
        for name, corners, faces, tinted in self.objects:
            self.at[name] = at, corners, faces
            at += corners*(15 if tinted else 12)+faces*23
        self.raw = np.memmap(self.folder/'site.raw', 'u1', 'r')

    def keys(self, name):
        at, corners, faces = self.at[name]
        xyz = np.frombuffer(self.raw[at:at+12*corners].tobytes(), '<f4').reshape(-1, 3)
        at += 12*corners
        f = np.frombuffer(self.raw[at:at+12*faces].tobytes(), '<i4').reshape(-1, 3)
        return keys(np.rint(xyz.astype('f8')*8192).astype('i4'), f)


def keys(pos, faces):
    x, z = (pos[:, i].astype('i8').view('u8') for i in (0, 2))
    q = x*np.uint64(0x9E3779B97F4A7C15)+z*np.uint64(0x165667B19E3779F9)
    q ^= q >> np.uint64(29)
    q *= np.uint64(0xBF58476D1CE4E5B9)
    q ^= q >> np.uint64(32)
    return q[faces].sum(1, dtype='u8')


class Owners:
    """The triangles of the wanted objects: sorted keys and the number of the object of each."""

    def __init__(self, scene, names):
        self.names, parts = list(names), []
        for i, name in enumerate(self.names):
            k = np.unique(scene.keys(name))
            parts.append(np.c_[k, np.full(len(k), i, 'u8')])
        both = np.concatenate(parts)
        both = both[np.lexsort((both[:, 1], both[:, 0]))]
        self.key, self.object = both[:, 0].copy(), both[:, 1].astype('i4')

    def of(self, tile):
        """-> faces of the tile, object of each"""
        k = keys(tile.pos, tile.faces)
        at = np.searchsorted(self.key, k)
        at[at == len(self.key)] = 0
        hit = np.flatnonzero(self.key[at] == k)
        return hit, self.object[at[hit]]
