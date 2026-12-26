"""The outer rim of the campus ground, where the shore and the outer ground begin:
python rim.py     writes TESTS/present/rim.npy, corners (x, y, z) that must not move.

Faces that the shore has taken over (shore/ground/faces.json) do not count as
campus ground. Rim: corners that a kept face shares with such a face, and open
edges with the outside on their other side (no campus ground up to the border)."""
from scipy import ndimage as nd

from lib import *

STEP = 1.


def main():
    g = Ground((-9e9, -9e9, 9e9, 9e9))
    taken = Site().json('shore/ground/faces.json')
    gone = np.zeros(len(g.a), bool)
    for i, n in enumerate(g.names):
        if n in taken:
            m = np.flatnonzero(g.cell == i)
            r = np.array(taken[n]['ranges'])
            gone[m] = np.searchsorted(r, g.face[m], 'right') % 2 == 1
    print(len(g.a), 'triangles', int(gone.sum()), 'taken over by the shore')
    key = lambda v: np.ascontiguousarray(v[:, ::2]).view('u8').ravel()       # both f32 of the place in one number
    kept = g.a[~gone]
    seam = np.isin(key(kept.reshape(-1, 3)), np.unique(key(g.a[gone].reshape(-1, 3))))
    R = [kept.reshape(-1, 3)[seam]]
    # What lies outside, on a grid of 1 m
    lo, hi = kept[:, :, ::2].min((0, 1))-4, kept[:, :, ::2].max((0, 1))+4
    X, Z = np.meshgrid(np.arange(lo[0], hi[0], STEP), np.arange(lo[1], hi[1], STEP))
    D = Down(kept)
    solid = np.concatenate([D.hit(x, z) >= 0 for x, z in zip(np.array_split(X.ravel(), 20), np.array_split(Z.ravel(), 20))]).reshape(X.shape)
    lab, _ = nd.label(~solid)
    out = lab == lab[0, 0]
    at = lambda m, x, z: m[np.clip(((z-lo[1])/STEP+.5).astype(int), 0, m.shape[0]-1), np.clip(((x-lo[0])/STEP+.5).astype(int), 0, m.shape[1]-1)]
    wide, near = nd.binary_dilation(out, iterations=30), nd.binary_dilation(out, iterations=2)
    t = kept[at(wide, kept[:, :, 0], kept[:, :, 2]).any(1)]
    k = key(t.reshape(-1, 3)).reshape(-1, 3)
    e, p = np.concatenate([k[:, [0, 1]], k[:, [1, 2]], k[:, [2, 0]]]), np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.sort(e, 1)
    _, first, n = np.unique(e, axis=0, return_index=True, return_counts=True)
    p = p[first[n == 1]]
    m = p.mean(1)
    p = p[at(near, m[:, 0], m[:, 2])]
    R.append(p.reshape(-1, 3))
    R = [np.unique(r, axis=0) for r in R]
    A = np.unique(np.concatenate(R), axis=0)
    np.save(TESTS/'present'/'rim.npy', A)
    print('corners on the seam with the shore', len(R[0]), 'on open edges to the outside', len(R[1]), 'together', len(A))
    # how much of the rim an area has
    for a, b in AREAS.items():
        print(a, int(((A[:, 0] >= b[0]) & (A[:, 0] < b[2]) & (A[:, 2] >= b[1]) & (A[:, 2] < b[3])).sum()), end='  ')
    print()


if __name__ == '__main__':
    main()
