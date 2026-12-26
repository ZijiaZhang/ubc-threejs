"""Everything on the grid of the campus: ground of the page, both surveys, buildings, what must not move.
Reads w/live.* (dump.mjs) and w/outer.u8 (outer.mjs); writes w/*.npy, one array a file."""
from base import *
import time

t = time.time()
say = lambda *a: print(f'{time.time()-t:6.1f} s', *a, flush=True)


def survey(name, native):
    a = np.load(SURVEY/name, mmap_mode='r')
    meta = json.loads((SURVEY/'grid.json').read_text(encoding='utf8'))['corner']
    x0, z0 = (meta['x'], meta['z']) if native else (-640, -720)
    a = np.asarray(a)
    out = np.empty(SHAPE, 'f4')
    for r in rows():
        X, Z = np.meshgrid(gx, gz[r])
        out[r] = bil(a, X, Z, x0, z0, 1.)
    return out


def main():
    tri = np.fromfile(W/'live.f32', 'f4').reshape(-1, 3, 3)
    k = np.fromfile(W/'live.k', 'u1')
    q = k != PAINT
    tri, k = tri[q], k[q]
    X, Z = np.meshgrid(gx, gz)
    y, i = cast(tri, X.ravel()+.003, Z.ravel()+.002)
    save('mod', y.reshape(SHAPE).astype('f4'))
    kind = save('kind', np.where(i >= 0, k[np.maximum(i, 0)], 254).reshape(SHAPE).astype('u1'))
    say('ground of the page', {int(a): int(b/4) for a, b in zip(*np.unique(kind, return_counts=True))})
    del tri, X, Z
    for n, f, native in (('g25', 'ground25.npy', 1), ('s25', 'surface25.npy', 1), ('g16', 'g16.npy', 0), ('s16', 's16.npy', 0)):
        a = save(n, survey(f, native))
        say(n, 'void %.4f' % np.isnan(a).mean())
    P = polygons()
    bid = save('bid', paint([g for _, g in P]).astype('i2'))
    save('bd', np.where(bid > 0, -dist(bid == 0), dist(bid > 0)).astype('f4'))
    say('buildings', len(P))


if __name__ == '__main__':
    main()
