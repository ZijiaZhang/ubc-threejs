"""Pieces (corners joined at equal places) of all building shells below 9 m over the lowest door height, with the
upright box that fits each one best: WORK/pieces.npz and pieces-of.json.  Doors are looked for among them by find.py."""
from base import *
from codec import Tile, load
from concurrent.futures import ProcessPoolExecutor
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def pieces(xyz, index):
    """number of the piece per corner"""
    q = np.rint(xyz*4096).astype('i8')
    _, at = np.unique(q[:, 0]*4000000007+q[:, 1]*2000003+q[:, 2], return_inverse=True)
    t = at.ravel()[index]
    n = int(at.max())+1
    e = np.r_[t[:, :2], t[:, 1:]]
    _, lab = connected_components(coo_matrix((np.ones(len(e), 'i1'), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    return lab[at.ravel()]


def fitted(p, lab, n):
    """For each piece: middle x z, lowest, highest, direction of its long side, half lengths along and across"""
    o = np.argsort(lab, kind='stable')
    p, lab = p[o], lab[o]
    s = np.flatnonzero(np.r_[True, lab[1:] != lab[:-1]])
    count = np.diff(np.r_[s, len(lab)])
    low, high = np.minimum.reduceat(p, s), np.maximum.reduceat(p, s)
    mid = (low+high)/2
    d = p[:, [0, 2]]-mid[lab][:, [0, 2]] if n == len(s) else None
    best = np.full(n, np.inf)
    out = np.zeros((n, 6))
    # The narrowest of 90 directions: exact for the upright boxes doors are made of, to one degree
    for k in range(180):
        a = np.radians(k)
        u, v = np.cos(a), np.sin(a)
        along, across = d[:, 0]*u+d[:, 1]*v, -d[:, 0]*v+d[:, 1]*u
        l0, l1 = np.minimum.reduceat(along, s), np.maximum.reduceat(along, s)
        c0, c1 = np.minimum.reduceat(across, s), np.maximum.reduceat(across, s)
        better = c1-c0 < best-1e-5
        best = np.where(better, c1-c0, best)
        m, w = (l0+l1)/2, (c0+c1)/2
        row = np.stack([mid[:, 0]+m*u-w*v, mid[:, 2]+m*v+w*u, np.full(n, float(k)), (l1-l0)/2, (c1-c0)/2, count], 1)
        out[better] = row[better]
    return np.c_[out[:, :2], low[:, 1], high[:, 1], out[:, 2:]]


def one(b):
    t = Tile(load(f"buildings/{b['uid']}.bin", PUBLIC).raw)
    xyz = t.xyz+np.array(b['origin'])
    lab = pieces(xyz, t.index)
    n = int(lab.max())+1
    F = fitted(xyz, lab, n)
    kind = np.zeros(n, 'i8')
    kind[lab] = t.rgba[:, 3] & 15
    rgb = np.zeros((n, 3))
    rgb[lab] = t.rgba[:, :3]
    return b['uid'], np.c_[F, kind, rgb].astype('f4')


if __name__ == '__main__':
    WORK.mkdir(parents=True, exist_ok=True)
    B = json.loads((PUBLIC/'buildings/index.json').read_text())
    with ProcessPoolExecutor(JOBS) as pool:
        R = list(pool.map(one, sorted(B, key=lambda b: -b['triangles']), chunksize=4))
    np.savez(WORK/'pieces.npz', **dict(R))
    print(len(R), 'shells', sum(len(r[1]) for r in R), 'pieces')
