"""The whole campus on a grid of 0.5 m: present ground, ground after the change (moved
corner by corner like the tool does), slopes of both, kind of surface. Tiles of 256 m in
w/tiles/<i>_<j>.npz: y0, y1, c = change wanted, m = change with the holds of the map part,
raw = distance to the raw survey, kind. python bulk.py [name of the result, default tiles]
The change comes from data/map/change_wanted.npy when it is there, else from survey + level."""
import warnings
from concurrent.futures import ProcessPoolExecutor
import shapely as sh
from scipy import ndimage as nd
from lib import *

warnings.filterwarnings('ignore', category=RuntimeWarning)
STEP, TILE, PAD = .5, 256, 16
WIN = (-640, -720, 2020, 2830)


def change_grid(X, Z, y, houses):
    """change wanted, change with the holds of the map part, raw survey on the level of the
    model without the paving; before smoothing, on the cells X, Z"""
    e = survey(X, Z)+level(X, Z)-y
    if os.environ.get('COMBINED'):             # the result of lists.py, to see it moved corner by corner
        a = np.load(W/'combined.npy', mmap_mode='r')
        c = nd.map_coordinates(np.asarray(a[max(int((Z[0, 0]-WIN[1])/STEP), 0):int((Z[-1, 0]-WIN[1])/STEP)+2, max(int((X[0, 0]-WIN[0])/STEP), 0):int((X[0, -1]-WIN[0])/STEP)+2]),
                               [((Z-WIN[1])/STEP-.5-max(int((Z[0, 0]-WIN[1])/STEP), 0)).ravel(), ((X-WIN[0])/STEP-.5-max(int((X[0, 0]-WIN[0])/STEP), 0)).ravel()], order=1, mode='nearest').reshape(X.shape)
        return c, c, e-np.where(np.isfinite(y), field('paving_thickness', X, Z, 0.), 0), True
    c = field('change_wanted', X, Z, 0.)
    if c is not None:
        t = np.where(np.isfinite(y), field('paving_thickness', X, Z, 0.), 0)
        return c, field('change', X, Z, 0.), e-t, True
    c = e.copy()
    for g in houses:
        c[sh.intersects_xy(g, X, Z)] = np.nan
    ok = np.isfinite(c)
    if not ok.any():
        return np.zeros(X.shape), np.zeros(X.shape), e, False
    j, i = nd.distance_transform_edt(~ok, return_indices=True)[1]
    c = nd.gaussian_filter(c[j, i], .75/STEP, truncate=3)
    return c, c, e, False


def tile(a):
    i, j, G, K, houses, name = a
    x0, z0 = i*TILE-PAD, j*TILE-PAD
    n = int((TILE+2*PAD)/STEP)
    X, Z = np.meshgrid(x0+(np.arange(n)+.5)*STEP, z0+(np.arange(n)+.5)*STEP)
    if not len(G):
        return None
    M = Mesh(G)
    t, y0 = M.hit(X, Z)
    if not np.isfinite(y0).any():
        return None
    c, m, raw, _ = change_grid(X, Z, y0, houses)
    N = G.astype('f8')
    u, v = (N[:, :, 0]-x0)/STEP-.5, (N[:, :, 2]-z0)/STEP-.5
    N[:, :, 1] += nd.map_coordinates(c, [v.ravel(), u.ravel()], order=1, mode='nearest').reshape(u.shape)
    y1 = Mesh(N).hit(X, Z)[1]
    kind = np.where(t >= 0, K[t], 255).astype('u1')
    for g in houses:
        kind[sh.intersects_xy(g, X, Z)] = 254
    np.savez_compressed(W/name/f'{i}_{j}.npz', y0=y0.astype('f4'), y1=y1.astype('f4'), c=c.astype('f4'), m=m.astype('f4'), raw=raw.astype('f4'), kind=kind)
    return i, j


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else 'tiles'
    (W/name).mkdir(exist_ok=True)
    G, K = ground()
    q = Squares(G)
    H = sh.buffer(footprints()[0], .3)
    tree = sh.STRtree(H)

    def jobs():
        for i in range(WIN[0]//TILE, WIN[2]//TILE+1):
            for j in range(WIN[1]//TILE, WIN[3]//TILE+1):
                b = (i*TILE, j*TILE, (i+1)*TILE, (j+1)*TILE)
                a = q.box(b, PAD+2)
                yield i, j, G[a], K[a], list(H[tree.query(sh.box(b[0]-PAD, b[1]-PAD, b[2]+PAD, b[3]+PAD))]), name
    with ProcessPoolExecutor(2) as ex:
        done = [r for r in ex.map(tile, jobs()) if r]
    print(len(done), 'tiles')


if __name__ == '__main__':
    main()
