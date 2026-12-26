"""Squares of 12.8 m for the flood of the walkable ground: fine where an object, a
building or an outline is near, coarse on open lawn and in the woods.
    python blocks.py      writes TESTS/present/blocks.npz (once)"""
import time
from concurrent.futures import ProcessPoolExecutor

from lib import *

B = 12.8


def one(f):
    p, ink, ns, F = prop(Site().raw(f[0]))
    kind = ink[F[:, 0], 3] & 15
    F = F[(kind < 7) | (kind == 11)]        # what src/props.js lets a visitor stand on or run into
    t = p[F][:, :, ::2]
    lo, hi = np.floor((t.min(1)-.5)/B).astype('i4'), np.floor((t.max(1)+.5)/B).astype('i4')
    out = set()
    for q in np.unique(np.c_[lo, hi], axis=0):
        out.update((i, j) for i in range(q[0], q[2]+1) for j in range(q[1], q[3]+1))
    return out


def main():
    t0 = time.time()
    near = set()
    with ProcessPoolExecutor(JOBS) as ex:
        for s in ex.map(one, props_files(), chunksize=40):
            near |= s
    objects = len(near)
    import shapely
    for g in (g for _, _, g in outlines() if not g.is_empty):
        x0, z0, x1, z1 = g.bounds
        for i in range(int((x0-1)//B), int((x1+1)//B)+1):
            for j in range(int((z0-1)//B), int((z1+1)//B)+1):
                if g.distance(shapely.box(i*B, j*B, i*B+B, j*B+B)) < 1:
                    near.add((i, j))
    for f in shell_files():
        near.update((i, j) for i in range(int((f[1]-1)//B), int((f[3]+1)//B)+1) for j in range(int((f[2]-1)//B), int((f[4]+1)//B)+1))
    g = Ground((-5000, -5000, 5000, 5000))
    c = g.a.reshape(-1, 3)
    ground = {tuple(q) for q in np.unique(np.floor(c[:, ::2]/B).astype('i4'), axis=0)}
    near &= ground
    # Beyond 60 m from all objects nothing leads anywhere: no flood there
    from scipy import ndimage as nd
    k = np.array(sorted(ground))
    o = k.min(0)-8
    m = np.zeros(k.max(0)-o+9, bool)
    n = np.array(sorted(near))
    m[tuple((n-o).T)] = True
    wide = nd.binary_dilation(m, np.ones((3, 3)), iterations=5)
    plain = np.array([q for q in k if not m[tuple(q-o)] and wide[tuple(q-o)]])
    (TESTS/'present').mkdir(exist_ok=True)
    np.savez(TESTS/'present'/'blocks.npz', near=n, plain=plain, step=B)
    print(f'{len(ground)} squares with ground, {objects} with objects, fine {len(n)} ({len(n)*B*B/1e4:.0f} ha), coarse {len(plain)} ({len(plain)*B*B/1e4:.0f} ha), {time.time()-t0:.0f} s')
    for a, box in AREAS.items():
        inside = lambda q: ((q[:, 0]+.5)*B >= box[0]) & ((q[:, 0]+.5)*B < box[2]) & ((q[:, 1]+.5)*B >= box[1]) & ((q[:, 1]+.5)*B < box[3])
        print(a, 'fine', inside(n).sum(), 'coarse', inside(plain).sum())


if __name__ == '__main__':
    main()
