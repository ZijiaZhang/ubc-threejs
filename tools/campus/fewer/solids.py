"""What stands in the way of a look besides the street tiles: the ground as the page shows it and the shells of
the buildings, as triangles sorted by squares of 32 m, read back a square at a time."""
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path

from street import *           # noqa: F401,F403
import numpy as np
from scipy import ndimage
import site25

CELL = 32.


def _ground(a):
    layers, box = a
    full_speed()
    s, area = site25.Site(layers), site25.Area()
    area.on[:] = False
    i0, i1 = int((box[1]-site25.Z0)//4), int((box[3]-site25.Z0)//4)
    j0, j1 = int((box[0]-site25.X0)//4), int((box[2]-site25.X0)//4)
    area.on[max(i0, 0):i1, max(j0, 0):j1] = True
    try:
        t, k = site25.in_ground(s, area)
    except ValueError:                       # nothing there
        return np.zeros((0, 3, 3), 'f4')
    m = t.mean(1)
    on = (m[:, 0] >= box[0]) & (m[:, 0] < box[2]) & (m[:, 2] >= box[1]) & (m[:, 2] < box[3])
    return t[on].astype('f4')


def _house(a):
    """the shells up to 7 m above the ground, on roofs with planting up to 3 m above that; without parts smaller than 12 cm"""
    layers, rows, high = a
    full_speed()
    S, out = Site(layers), []
    for b in rows:
        t = codec.Tile(S.raw(f"buildings/{b['uid']}.bin"))
        q = (t.xyz+np.array(b['origin']))[t.index].astype('f4')
        i, j = (np.floor(q.mean(1)[:, [2, 0]]/8).astype(int)+[[200, 200]]).T
        lo, hi = q.min(1), q.max(1)
        out.append(q[(lo[:, 1] < high[np.clip(i, 0, 599), np.clip(j, 0, 599)]+7) & ((hi-lo).max(1) > .12)])
    return np.concatenate(out)


def store(t, file):
    m = t.mean(1)
    k = (np.floor(m[:, 0]/CELL).astype('i8')+4096)*8192+np.floor(m[:, 2]/CELL).astype('i8')+4096
    o = np.argsort(k, kind='stable')
    u, first = np.unique(k[o], return_index=True)
    np.save(file+'.npy', t[o])
    np.savez(file+'-at.npz', cell=u, first=np.r_[first, len(k)])


def make(layers, work, jobs=4):
    """after gather.py, because of the gardens on roofs"""
    S = Site(layers)
    with ProcessPoolExecutor(jobs) as e:
        boxes = [(x, z, x+400, z+400) for x in range(-900, 2100, 400) for z in range(-1100, 2500, 400)]
        g = np.concatenate(list(e.map(_ground, [(layers, b) for b in boxes])))
        # highest ground of every 24 m around a square of 8 m
        m, high = g.mean(1), np.full((600, 600), -99.)
        i, j = (np.floor(m[:, [2, 0]]/8).astype(int)+200).T
        np.maximum.at(high, (i, j), m[:, 1])
        high = ndimage.maximum_filter(high, 3)
        m = np.load(Path(work)/'p.npy', mmap_mode='r')[::7, 0]/8192.
        i, j = (np.floor(m[:, [2, 0]]/8).astype(int)+200).T
        roof = np.full((600, 600), -99.)
        np.maximum.at(roof, (i, j), m[:, 1]-4)
        high = np.maximum(high, ndimage.maximum_filter(roof, 3))
        rows = S.json('buildings/index.json')
        h = np.concatenate(list(e.map(_house, [(layers, rows[i::32], high) for i in range(32)])))
    store(g, str(Path(work)/'ground'))
    store(h, str(Path(work)/'house'))
    return len(g), len(h)


class Solids:
    def __init__(self, work):
        self.t = {n: np.load(Path(work)/f'{n}.npy', mmap_mode='r') for n in ('ground', 'house')}
        self.at = {n: dict(np.load(Path(work)/f'{n}-at.npz')) for n in ('ground', 'house')}

    def box(self, name, x0, z0, x1, z1):
        """triangles that touch the box (large ones up to 32 m beside it)"""
        t, at, out = self.t[name], self.at[name], []
        for i in range(math.floor(x0/CELL)-1, math.floor(x1/CELL)+2):
            for j in range(math.floor(z0/CELL)-1, math.floor(z1/CELL)+2):
                k = (i+4096)*8192+j+4096
                a = np.searchsorted(at['cell'], k)
                if a < len(at['cell']) and at['cell'][a] == k:
                    q = np.asarray(t[at['first'][a]:at['first'][a+1]])
                    lo, hi = q.min(1), q.max(1)
                    out.append(q[(hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 2] > z0) & (lo[:, 2] < z1)])
        return np.concatenate(out) if out else np.zeros((0, 3, 3), 'f4')


if __name__ == '__main__':
    import argparse
    import time
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('layers')
    a.add_argument('work')
    a = a.parse_args()
    t = time.time()
    print('ground and buildings:', *make(a.layers, a.work), 'triangles', round(time.time()-t), 's')
