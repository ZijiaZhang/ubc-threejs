"""Takes the meshes that new things are made of out of the published pieces (public/props) and writes
library.npz beside this file. Needed again only when other pieces shall be taken.

    python tools/things25/take.py

What belongs together is read from the inventory of tools/ground25 (local.json there: `data`). Every
mesh is turned so that x runs along its long side and the front looks to +z, the ground is y = 0.
"""
import gzip
import json
from pathlib import Path
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'ground25'), str(HERE)]
from codec import Tile, load
from mesh import tiers

INV = Path(json.loads((HERE.parent/'ground25/local.json').read_text())['data'])/'inventory'
# name here: (object, which of its groups, how it lies: back = seat with a back, arm = lamp with an
# arm, long = x along the long side, as = as it is; parts below this size are left out)
WANT = {
    'bench': ('Village | Promenade seat 1', 0, 'back', .03),
    'bench_pale': ('KAIS | Street furniture', 0, 'back', .03),
    'bench_metal': ('Flagpole | Metal seats on the north terrace', 0, 'back', .03),
    'slats': ('Walk | Slatted seat', 0, 'long', .05),
    'timber': ('Orchard landscape | South timber seats', 0, 'long', .05),
    'picnic': ('Vanier grounds | Picnic table 1', 0, 'long', .05),
    'picnic_warm': ('Stadium arrival | North lawn picnic furniture', 0, 'long', .05),
    'bins': ('Walk | Sorting station', 0, 'long', .03),
    'hydrant': ('MM walk | Hydrant', 0, 'long', .02),
    'hydrant_plain': ('Chan walk | Tower 22 and lawn hydrant', 0, 'long', .02),
    'phone': ('Walter Gage | Blue assistance point', 0, 'arm', .03),
    'tap': ('Field | Brockhouse Park drinking fountain', 0, 'as', .03),
    'globe': ('Flagpole | Diffuser rings and globes', 1, 'as', .03),
    'road': ('Gage corner | Lamp globes', 1, 'arm', .03),
    'double': ('Nobel walk | Lamp globes', 0, 'arm', .03),
    'mall': ('MM walk | Walk light', 0, 'pennant', .06),
    'board': ('AERL | Wayfinding', 0, 'long', .02),
    'directory': ('Piper | Blue directory', 0, 'long', .02),
}
STONES = [('Gage plaza | Local boulders', k) for k in (0, 1, 2, 4, 6)]+[('Brockhouse | Boulders', k) for k in (0, 2, 4, 5, 7)]+[
    ('Lower | Glacial erratics', 1), ('Vanier edge | Driveway stones', 1)]


class Pieces:
    def __init__(self):
        d = json.loads((INV/'things.json').read_text(encoding='utf8'))
        self.groups = [g for g in d['groups'] if g['id'] > 1 and g['pieces'] and isinstance(g['objects'], list)]
        self.files = {Path(f['path']).stem: f for f in d['files']}

    def get(self, name, k):
        g = [g for g in self.groups if any(name in o for o in g['objects'])][k]
        p, n, c, i, t, m = [], [], [], [], [], 0
        for key in g['files']:
            f = self.files[key]
            T = Tile(load(f['path']).raw)
            with open(INV/'corner-group.bin.gz', 'rb') as s:
                s.seek(f['group_at'][0])
                group = np.frombuffer(gzip.decompress(s.read(f['group_at'][1])), '<u2')
            I = T.index[group[T.index[:, 0]] == g['id']]
            u, v = np.unique(I, return_inverse=True)
            p.append(T.xyz[u]), n.append(T.ns[u]), c.append(T.rgba[u]), i.append(v.reshape(-1, 3)+m)
            t.append(np.full(len(I), int(key.split('_')[0])))
            m += len(u)
        p, n, c, i, t = (np.concatenate(v) for v in (p, n, c, i, t))
        p[:, 1] += min(g['over_ground'][0], 0.)-p[:, 1].min()
        return p, n/127., c, i, t


def parts(p, i):
    """number of the connected part of every corner; corners at one place belong together"""
    _, at = np.unique(np.rint(p*2000).astype(int), axis=0, return_inverse=True)
    at = at.ravel()
    root = np.arange(at.max()+1)

    def find(a):
        while root[a] != a:
            root[a] = root[root[a]]
            a = root[a]
        return a
    for f in at[i]:
        a = find(f[0])
        for b in f[1:]:
            root[find(b)] = a
    r = np.array([find(a) for a in range(len(root))])
    return np.unique(r[at], return_inverse=True)[1].ravel()


def turned(p, n, how):
    """long side along x, the front to +z"""
    q = p[:, [0, 2]]
    r = sh.get_coordinates(sh.oriented_envelope(sh.multipoints(q)))[:-1]
    e = np.diff(np.r_[r, r[:1]], axis=0)[:2]
    a = e[np.linalg.norm(e, axis=1).argmax()]
    mid = r.mean(0)
    if how == 'arm':
        low = q[(p[:, 1] < .6)]
        mid = (low.min(0)+low.max(0))/2
        far = q[p[:, 1] > p[:, 1].max()-.12]
        a = far[np.linalg.norm(far-mid, axis=1).argmax()]-mid
    if how in ('as', 'pennant'):
        low = q[(p[:, 1] < .6)]
        mid, a = (low.min(0)+low.max(0))/2, np.array([1., 0.])
    a = a/np.linalg.norm(a)

    def spin(a):
        R = np.array([[a[0], 0, a[1]], [0, 1, 0], [-a[1], 0, a[0]]])
        return (p-[mid[0], 0, mid[1]])@R.T, n@R.T
    P, N = spin(a)
    if how == 'back' and P[P[:, 1] > P[:, 1].max()-.1, 2].mean() > 0:
        P, N = spin(-a)
    return P, N


def main():
    S, out = Pieces(), {}

    def keep(name, p, n, c, i, t):
        used, v = np.unique(i, return_inverse=True)
        p, n, c, i = p[used], n[used], c[used], v.reshape(-1, 3)
        out[name+'.p'], out[name+'.n'], out[name+'.c'] = np.rint(p*8192).astype('i4'), np.rint(n*127).astype('i1'), c
        out[name+'.i'], out[name+'.t'], out[name+'.q'] = i.astype('u2'), t.astype('u1'), parts(p, i).astype('u2')
        print(f'{name:14}{len(p):6} corners {len(i):6} triangles', [int((t == k).sum()) for k in range(3)], 'size', np.ptp(p, axis=0).round(2), 'from', p[:, 1].min().round(2))

    for name, (obj, k, how, least) in WANT.items():
        p, n, c, i, t = S.get(obj, k)
        q = parts(p, i)
        size = np.array([np.ptp(p[q == j], axis=0).max() for j in range(q.max()+1)])
        f = size[q[i[:, 0]]] >= least
        if how == 'pennant':
            # the printed cloth has its own mesh in kinds.py
            f &= ~((c[i[:, 0], 3] == 0) & (p[i[:, 0], 1] > 2.1) & (p[i[:, 0], 1] < 3.7))
            t = tiers(p, i)
        if name == 'tap':
            f &= c[i[:, 0], 3] != 4                              # without its own slab
        p, n = turned(p, n, how)
        keep(name, p, n, c, i[f], t[f])
    for k, (obj, j) in enumerate(STONES):
        p, n, c, i, t = S.get(obj, j)
        p, n = turned(p, n, 'long')
        keep(f'stone{k}', p-[0, p[:, 1].min(), 0], n, c, i, t)
    np.savez_compressed(HERE/'library.npz', **out)
    print((HERE/'library.npz').stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
