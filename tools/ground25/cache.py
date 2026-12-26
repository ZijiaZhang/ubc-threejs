"""What does not depend on decisions, made once for all areas and only read afterwards.

    python tools/ground25/cache.py [processes]

CACHE/ground   the ground of the commit: places, shown triangles, what is fixed, and tiles
               of 128 m with its height, the floors above it and the feet of the walls
CACHE/things   the feet of all rigid groups of the inventory

Every part has a file key.json; run.py makes a part again when its key changed (another
commit, inventory or version of this file).

ground: "corner" = corner of a file, numbered through all cells; "place" = different x, z; "shown" = as the page
shows the ground (lawn edges cut and lowered, holes open).
  cells.json            path, name, box, at (entry in the index), c n: first corner and number, v nv: the same shown,
                        t m: first shown triangle and number, paint
  place.npy own.npy own3.npy       x, z of every place; place of every corner; the same with its height
  shown_v i k s.npy     corners, triangles (numbered through all cells), kind, triangle in the file
  extra_v c w.npy       shown corners that no file has, each with three corners and weights
  needles.npy           places a b c and share s: c lies on the long side a-b of a thin triangle at a + s (b-a)
  still.npy gone.npy    places of triangles the beaches have taken over; those triangles
  walls.npy             x, z, depth of the foot of a wall below the ground (9: more than 4 m), every 0.2 m
  floors.npy            points of floors -3 to 8 cm above the ground: shown triangle, weights, x, z, height over the ground
  rim.npy rim.json      metres to the edge of the ground and to the beaches, 1 m cells
  tiles/<i>_<j>.npz     0.25 m cells of a tile of 128 m: y, kind, floor (-0.06 to 0.36 m above the ground), over (next
                        face above), flag (1: floor one walks on below a roof, 2: inside a building)
things:
  foot.npy              rigid group, cell of 0.1 m, shown triangle below and weights, sorted by group
  files.json            files of every group
  beds.npz beds_share.npz    what every tuft of the garden beds goes with: group or 0 = ground, and its share of that change"""
import hashlib
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from common import *
from codec import Cell, Tile
from scipy import ndimage as nd

VERSION = 2            # raise these when the content of CACHE/ground or CACHE/things changes
THINGS_VERSION = 3
GROUND = CACHE/'ground'
INVENTORY = 'things.json', 'corner-group.bin.gz', 'corner-piece.bin.gz', 'piece-carrier.bin.gz', 'rows.json', 'rows-carrier.bin.gz'
MAPS = {'change': 'i2', 'change_wanted': 'i2', 'target': 'i2', 'paving_thickness': 'i2', 'lift': 'i2', 'reason': 'u1'}
NONE = 65535


# ---- Reading
class Shown:
    """The shown ground of the commit: triangles of whole cells, by box"""

    def __init__(self):
        self.v, self.i, self.k, self.s = (np.load(GROUND/f'shown_{n}.npy', mmap_mode='r') for n in 'viks')
        self.cells = json.loads((GROUND/'cells.json').read_text())

    def near(self, box, around=0.):
        """Numbers of the triangles that reach into the box, and their corners (n,3,3) float64"""
        box = [box[0]-around, box[1]-around, box[2]+around, box[3]+around]
        I, T = [np.empty(0, 'i8')], [np.empty((0, 3, 3))]
        for c in self.cells:
            if hits([c['box'][0]-1, c['box'][1]-1, c['box'][2]+1, c['box'][3]+1], box):
                s = slice(c['t'], c['t']+c['m'])
                v = np.asarray(self.v[c['v']:c['v']+c['nv']])
                t = v[self.i[s]-c['v']]
                x, z = t[:, :, 0], t[:, :, 2]
                q = np.flatnonzero((x.min(1) <= box[2]) & (x.max(1) >= box[0]) & (z.min(1) <= box[3]) & (z.max(1) >= box[1]))
                I.append(q+c['t']); T.append(t[q].astype('f8'))
        return np.concatenate(I), np.concatenate(T)


def tile_box(t):
    return [t[0]*TILE, t[1]*TILE, (t[0]+1)*TILE, (t[1]+1)*TILE]


class Base:
    """The tiles of CACHE/ground, read as one raster. All windows start on multiples of STEP"""

    def __init__(self):
        self.tiles, self.kept = set(map(tuple, json.loads((GROUND/'tiles.json').read_text()))), {}

    def tile(self, t):
        if t not in self.kept:
            if len(self.kept) > 30:
                self.kept.pop(next(iter(self.kept)))
            f = np.load(GROUND/'tiles'/f'{t[0]}_{t[1]}.npz')
            base = float(f['base'])
            y = np.where(f['y'] == NONE, np.nan, f['y']*float(f['unit'])/1000+base)
            q = [np.where(f[k] == NONE, np.nan, f[k]/1000.-1) for k in ('floor', 'over')]
            self.kept[t] = dict(y=y, kind=f['kind'], floor=q[0], over=q[1], walked=(f['flag'] & 1) > 0, inside=(f['flag'] & 2) > 0)
        return self.kept[t]

    def window(self, x0, z0, nx, nz):
        """y: height of the shown ground; kind; floor: height over the ground of a floor of a building that lies
        on it (-0.06 to 0.36 m); over: height over the ground of the next face above it, below 3 m;
        walked: that floor is walked on under a roof; inside: within an outline of places.json"""
        n = round(TILE/STEP)
        i0, j0 = round(x0/STEP), round(z0/STEP)
        out = dict(y=np.full((nz, nx), np.nan), kind=np.full((nz, nx), 255, 'u1'), floor=np.full((nz, nx), np.nan), over=np.full((nz, nx), np.nan),
                   walked=np.zeros((nz, nx), bool), inside=np.zeros((nz, nx), bool))
        for tj in range(j0//n, (j0+nz-1)//n+1):
            for ti in range(i0//n, (i0+nx-1)//n+1):
                if (ti, tj) not in self.tiles:
                    continue
                q = self.tile((ti, tj))
                a, b, c, d = max(i0, ti*n), max(j0, tj*n), min(i0+nx, (ti+1)*n), min(j0+nz, (tj+1)*n)
                for k, v in q.items():
                    out[k][b-j0:d-j0, a-i0:c-i0] = v[b-tj*n:d-tj*n, a-ti*n:c-ti*n]
        return out


def outlines():
    """(polygon, code) of all buildings of places.json"""
    import shapely
    out = []
    for b in table('places.json')['buildings']:
        for ring in b['polygons']:
            p = shapely.Polygon(ring).buffer(0)
            if not p.is_empty:
                out.append((p, b.get('code'), ring))
    return out


def shells(box):
    """Triangles of the building shells that reach into the box"""
    out = [np.empty((0, 3, 3))]
    for f in lists()['buildings']:
        if hits(f['box'], box):
            t = Tile(start(f['path']).raw)
            p = (t.xyz+np.array(f['origin']))[t.index]
            x, z = p[:, :, 0], p[:, :, 2]
            out.append(p[(x.min(1) <= box[2]) & (x.max(1) >= box[0]) & (z.min(1) <= box[3]) & (z.max(1) >= box[1])])
    return np.concatenate(out)


# ---- Making CACHE/ground
def places(folder):
    """Corners, places (x, z) and heights at a place; which shown corner hangs on which corners"""
    L = lists()['ground']
    raws = [start(f['path']).raw for f in L]
    part = folder/'start'
    for f, raw in zip(L, raws):
        (part/f['path']).parent.mkdir(parents=True, exist_ok=True)
        (part/f['path']).write_bytes(raw)
    (folder/'list.json').write_text(json.dumps([dict(path=f['path'], name=f['name'], box=f['box']) for f in L]))
    subprocess.run(['node', str(HERE/'shown.mjs'), str(folder/'shown'), str(folder/'list.json'), str(part)], check=True)
    shutil.rmtree(part)
    C = [Cell(raw) for raw in raws]
    rows = json.loads((folder/'shown.json').read_text())
    first = np.cumsum([0]+[c.n for c in C])
    fv, ft = np.cumsum([0]+[r['nv'] for r in rows]), np.cumsum([0]+[r['m'] for r in rows])
    cells = [dict(path=f['path'], name=f['name'], box=f['box'], at=f['at'], c=int(first[k]), n=c.n, v=int(fv[k]), nv=r['nv'], t=int(ft[k]), m=r['m'], paint=c.paint)
             for k, (f, c, r) in enumerate(zip(L, C, rows))]
    (folder/'cells.json').write_text(json.dumps(cells))
    xyz = np.concatenate([c.xyz for c in C])
    bits = xyz.view('u4').reshape(-1, 3).astype('u8')
    xz = bits[:, 0] << np.uint64(32) | bits[:, 2]
    _, at, own = np.unique(xz, return_index=True, return_inverse=True)
    with np.errstate(over='ignore'):
        full_ = xz*np.uint64(0x9E3779B97F4A7C15)+bits[:, 1]*np.uint64(0xC2B2AE3D27D4EB4F)
    _, own3 = np.unique(full_, return_inverse=True)
    P = xyz[at][:, [0, 2]]
    np.save(folder/'place.npy', P); np.save(folder/'own.npy', own.ravel().astype('u4')); np.save(folder/'own3.npy', own3.ravel().astype('u4'))
    P = P.astype('f8')

    # Shown corners beyond those of the file lie in the plane of their triangle
    v, i, s = np.fromfile(folder/'shown.v', '<f4').reshape(-1, 3), np.fromfile(folder/'shown.i', '<u4').reshape(-1, 3), np.fromfile(folder/'shown.s', '<u4')
    k = np.fromfile(folder/'shown.k', 'u1')
    X = [], [], []
    for q, c in zip(cells, C):
        t = slice(q['t'], q['t']+q['m'])
        flat = i[t].ravel()
        extra, one = np.unique(flat, return_index=True)
        one, extra = one[extra >= q['n']], extra[extra >= q['n']]
        if not len(extra):
            continue
        id = c.index[s[t][one//3]]
        p, (a, b, d) = v[q['v']+extra].astype('f8'), (c.xyz[id[:, j]].astype('f8') for j in range(3))
        bx, bz, cx, cz, qx, qz = b[:, 0]-a[:, 0], b[:, 2]-a[:, 2], d[:, 0]-a[:, 0], d[:, 2]-a[:, 2], p[:, 0]-a[:, 0], p[:, 2]-a[:, 2]
        det = bx*cz-bz*cx
        with np.errstate(divide='ignore', invalid='ignore'):
            u, w = (qx*cz-qz*cx)/det, (qz*bx-qx*bz)/det
        W = np.stack([1-u-w, u, w], 1)
        # Upright and vanishing triangles: along their longest edge
        E = np.stack([a, b, d], 1)
        e = np.argmax(np.linalg.norm(np.roll(E, -1, 1)-E, axis=2), 1)
        r = np.arange(len(e))
        o, along = E[r, e], E[r, (e+1) % 3]-E[r, e]
        f = np.clip(((p-o)*along).sum(1)/np.maximum((along**2).sum(1), 1e-12), 0, 1)
        flat = np.zeros(W.shape)
        flat[r, e], flat[r, (e+1) % 3] = 1-f, f
        W = np.clip(np.nan_to_num(W, nan=0, posinf=0, neginf=0), 0, 1)
        W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        # In space, for upright triangles
        e0, e1, q_ = b-a, d-a, p-a
        n00, n01, n11, n20, n21 = ((r_*s_).sum(1) for r_, s_ in ((e0, e0), (e0, e1), (e1, e1), (q_, e0), (q_, e1)))
        with np.errstate(divide='ignore', invalid='ignore'):
            f, g = (n11*n20-n01*n21)/(n00*n11-n01**2), (n00*n21-n01*n20)/(n00*n11-n01**2)
        space = np.clip(np.nan_to_num(np.stack([1-f-g, f, g], 1), nan=0, posinf=0, neginf=0), 0, 1)
        space /= np.maximum(space.sum(1, keepdims=True), 1e-9)
        # Of a sliver take whichever comes closest. Grass at an edge is shown up to 2 cm lower, so height counts less
        def miss(W, tall=0.):
            off = np.abs(np.einsum('nk,nka->na', W, E)-p)
            side = off[:, [0, 2]].max(1)
            return np.maximum(side, np.maximum(off[:, 1]-.02, 0)*tall)+(side > .01)*tall*9
        for other in (space, flat):
            W = np.where((miss(other, 1.) < miss(W, 1.)-1e-6)[:, None], other, W)
        assert miss(W).max() < .02, (q['name'], miss(W).max())
        X[0].append(extra+q['v']); X[1].append(id+q['c']); X[2].append(W)
    np.save(folder/'extra_v.npy', np.concatenate(X[0]).astype('u4')); np.save(folder/'extra_c.npy', np.concatenate(X[1]).astype('u4')); np.save(folder/'extra_w.npy', np.concatenate(X[2]).astype('f4'))
    for q in cells:
        i[q['t']:q['t']+q['m']] += q['v']          # numbers through all cells
    for n, a in (('v', v), ('i', i), ('k', k), ('s', s)):
        np.save(folder/f'shown_{n}.npy', a)
        (folder/f'shown.{n}').unlink()

    # Needles: a corner c on the long side a-b of a thin triangle
    t = np.concatenate([own.ravel()[c.index[:len(c.index)-c.paint//3]+f] for c, f in zip(C, first)])
    N = []
    for j in range(3):
        a, b, c = t[:, j], t[:, (j+1) % 3], t[:, (j+2) % 3]
        ab, ac = P[b]-P[a], P[c]-P[a]
        L_ = np.hypot(*ab.T)
        with np.errstate(divide='ignore', invalid='ignore'):
            f, h = (ab*ac).sum(1)/L_**2, np.abs(ab[:, 0]*ac[:, 1]-ab[:, 1]*ac[:, 0])/L_
        m = (L_ > .25) & (h < .04) & (f > .01) & (f < .99)
        N.append(np.c_[a[m], b[m], c[m], f[m]])
    np.save(folder/'needles.npy', np.concatenate(N))

    # Places of ground that the beaches have cut away keep the seam to the bit
    still = np.zeros(len(P), bool)
    cut = json.loads(start('shore/ground/faces.json').raw)
    gone = [np.empty((0, 3, 2))]
    for q, c in zip(cells, C):
        if q['name'] in cut:
            # Ranges of face numbers of the larger cell this one may be cut from
            faces = np.searchsorted(np.array(cut[q['name']]['ranges'], 'i8').ravel(), c.order(), 'right') % 2 == 1
            p = own.ravel()[c.index[faces]+q['c']]
            still[p.ravel()] = True
            gone.append(P[p])
    np.save(folder/'still.npy', still); np.save(folder/'gone.npy', np.concatenate(gone).astype('f4'))
    return dict(cells=len(cells), corners=len(xyz), places=len(P), shown=len(i), extra=int(sum(map(len, X[0]))), needles=int(sum(map(len, N))), still=int(still.sum()))


def base_tile(t):
    """One tile of CACHE/ground/tiles; returns the feet of its walls and the floors just above its ground"""
    import shapely
    S = globals().setdefault('_shown', Shown())
    n = round(TILE/STEP)
    x0, z0, x1, z1 = tile_box(t)
    id, tri = S.near((x0, z0, x1, z1), 8)
    if not len(id):
        return t, None, None
    B = Below(tri)
    G = Grid(np.empty((n, n)), x0, z0)
    X, Z = G.centres()
    hit, w = B.hit(X.ravel(), Z.ravel())
    if (hit < 0).all():
        return t, None, None
    y = np.where(hit >= 0, (tri[hit, :, 1]*w).sum(1), np.nan).reshape(X.shape)
    kind = np.where(hit >= 0, S.k[id[hit]], 255).reshape(X.shape).astype('u1')
    P = shells((x0-6, z0-6, x1+6, z1+6))
    there, y_ = np.isfinite(y), np.nan_to_num(y)
    floor, over = np.full(X.shape, np.nan), np.full(X.shape, np.nan)
    walked, inside = np.zeros(X.shape, bool), np.zeros(X.shape, bool)
    walls = floors = None
    near = [p for p, _, _ in OUTLINES if hits(p.bounds, (x0-5, z0-5, x1+5, z1+5))]
    if len(P):
        # Floors of buildings that lie on or just above the ground, and where one walks on them
        nrm = np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0])
        size = np.linalg.norm(nrm, axis=1)
        D = Below(P[np.abs(nrm[:, 1]) > .8*size])
        floor = .36-D.ray(X, y_+.36, Z)
        floor[~(floor > -.06) | ~there] = np.nan
        over = D.ray(X, y_-.03, Z, True)-.03
        over[~(over < 2.97) | ~there] = np.nan
        q = COVERED[(COVERED[:, 0] > x0) & (COVERED[:, 0] < x1) & (COVERED[:, 1] > z0) & (COVERED[:, 1] < z1)]
        j, i = G.cell(q[:, 0], q[:, 1])
        m = np.abs(q[:, 2]-(y+floor)[j, i]) < .2
        walked[j[m], i[m]] = True
    for p in near:
        a, b, c, d = p.bounds
        j0, i0 = G.cell(a, b); j1, i1 = G.cell(c, d)
        s = slice(max(j0, 0), max(j1+1, 0)), slice(max(i0, 0), max(i1+1, 0))
        if X[s].size:
            inside[s] |= shapely.contains_xy(p, X[s], Z[s])
    if len(P) and near:
        walls = feet(t, P, B)
        # Floors just above the ground, at points 8 cm apart, for soil that would come through
        F = Below(P[np.abs(nrm[:, 1]) > .9*size])
        m = nd.binary_dilation((floor > -.05) & (floor < .1), iterations=1) & there
        m &= shapely.contains_xy(shapely.unary_union(near).buffer(3), X, Z)
        if m.any():
            a, b = np.meshgrid(np.array([-1, 0, 1])*STEP/3, np.array([-1, 0, 1])*STEP/3)
            x, z = (X[m][:, None]+a.ravel()).ravel(), (Z[m][:, None]+b.ravel()).ravel()
            g, w = B.hit(x, z)
            x, z, g, w = (q[g >= 0] for q in (x, z, g, w))
            h = (tri[g, :, 1]*w).sum(1)
            f, v = F._hit(x, z, h+.08)
            old = (F.tri[f, :, 1]*v).sum(1)-h
            use = (f >= 0) & (old > -.03) & (old < .08)
            floors = np.zeros(int(use.sum()), [('t', '<u4'), ('w', '<f4', 3), ('x', '<f4'), ('z', '<f4'), ('old', '<f4')])
            floors['t'], floors['w'], floors['x'], floors['z'], floors['old'] = id[g[use]], w[use], x[use], z[use], old[use]
    base = np.floor(np.nanmin(y))
    # In steps of 1 mm; heights in coarser ones where a tile is steep
    unit = 1. if np.nanmax(y)-base < 65 else 4.
    mm = lambda a, add, unit=1.: np.where(np.isfinite(a), np.rint((np.nan_to_num(a)+add)*1000/unit), NONE).astype('u2')
    assert np.nanmax(y)-base < 65*unit
    np.savez_compressed(GROUND_/'tiles'/f'{t[0]}_{t[1]}.npz', base=base, unit=unit, y=mm(y, -base, unit), kind=kind, floor=mm(floor, 1), over=mm(over, 1), flag=(walked*1+inside*2).astype('u1'))
    return t, walls, floors


def feet(t, P, B):
    """Walls end below the ground of today. (x, z, depth) every 0.2 m along the outlines: how far the wall
    goes down below the ground before a level ray from outside passes under it; 9: more than 4 m"""
    x0, z0, x1, z1 = tile_box(t)
    O, N = [np.empty((0, 2))], [np.empty((0, 2))]
    for p, _, ring in OUTLINES:
        if not hits(p.bounds, (x0-1, z0-1, x1+1, z1+1)):
            continue
        q = np.array(ring, 'f8')
        if np.allclose(q[0], q[-1]):
            q = q[:-1]
        r = np.roll(q, -1, 0)
        turn = np.sign((q[:, 0]*r[:, 1]-q[:, 1]*r[:, 0]).sum())
        for a, c in zip(q, r):
            L = np.hypot(*(c-a))
            if L >= .3:
                u = (c-a)/L
                O.append(a+np.arange(.1, L, .2)[:, None]*u)
                N.append(np.tile([u[1]*turn, -u[0]*turn], (len(O[-1]), 1)))
    o, n = np.concatenate(O), np.concatenate(N)
    m = (o[:, 0] >= x0) & (o[:, 0] < x1) & (o[:, 1] >= z0) & (o[:, 1] < z1)
    o, n = o[m], n[m]
    if not len(o):
        return None
    D = Below(P, upright=True)
    begin = o+n*1.2
    def ray(p, n, h):
        # A ray without a height costs embree minutes
        q = np.stack([p[:, 0]-D.o[0], h, p[:, 1]-D.o[2]], 1).astype('f4')
        return D.scene.run(q, np.stack([-n[:, 0], np.zeros(len(n)), -n[:, 1]], 1).astype('f4'), query='DISTANCE').astype('f8')
    g = B.height(*begin.T)
    ok = np.isfinite(g)
    begin, n, g = begin[ok], n[ok], g[ok]
    wall = ray(begin, n, g+.25)
    ok = (wall < 3.5) & (wall > .05)
    begin, n, wall = begin[ok], n[ok], wall[ok]
    out = begin-n*wall[:, None]+n*.04
    g = B.height(*out.T)
    ok = np.isfinite(g)
    begin, n, out, wall, g = begin[ok], n[ok], out[ok], wall[ok], g[ok]
    # The same wall just above its own ground
    wall2 = ray(begin, n, g+.08)
    ok = np.abs(wall2-wall) < .3
    begin, n, out, wall, g = begin[ok], n[ok], out[ok], wall2[ok], g[ok]
    depth = np.full(len(g), 9.)
    for d in np.arange(.02, 4, .04):
        todo = np.flatnonzero(depth == 9)
        gap = ray(begin[todo], n[todo], g[todo]-d) > wall[todo]+.12
        depth[todo[gap]] = d
    return np.c_[out, depth].astype('f4')


def base_start(folder, covered):
    global GROUND, GROUND_, OUTLINES, COVERED
    GROUND = GROUND_ = folder
    OUTLINES, COVERED = outlines(), np.load(covered, mmap_mode='r')


def arcades():
    """Floors under a roof where one can walk: x, z, y of the cells of covered.bin"""
    raw = start('ground/covered.bin').raw
    k = struct.unpack_from('<I', raw)[0]
    head = np.frombuffer(raw, '<f4', 3*k, 4).reshape(-1, 3).astype('f8')
    cell = np.frombuffer(raw, 'u1', 1024*k, 4+12*k).reshape(-1, 1024)
    b, c = np.nonzero(cell)
    return np.c_[(head[b, 0]*32+c % 32+.5)*.2, (head[b, 1]*32+c//32+.5)*.2, head[b, 2]+.1*(cell[b, c].astype('f8')-1)]


def rim(folder, tiles):
    """rim.npy: distance in metres, at 1 m cells, to the outer edge of the campus ground and to what the beaches cut away"""
    import shapely
    global GROUND
    GROUND = folder
    a = np.array(tiles)
    i0, j0, i1, j1 = a[:, 0].min()-1, a[:, 1].min()-1, a[:, 0].max()+2, a[:, 1].max()+2
    corner = [int(i0*TILE), int(j0*TILE)]
    there = np.zeros(((j1-j0)*TILE, (i1-i0)*TILE), bool)
    k = round(1/STEP)
    for i, j in tiles:
        y = np.load(folder/'tiles'/f'{i}_{j}.npz')['y'] != NONE
        there[(j-j0)*TILE:(j-j0+1)*TILE, (i-i0)*TILE:(i-i0+1)*TILE] = y.reshape(TILE, k, TILE, k).any((1, 3))
    lab, _ = nd.label(~there)
    away = lab == lab[0, 0]
    g = np.load(folder/'gone.npy').astype('f8')
    # Triangles of the beaches: their cells, by points on them
    p, _ = spread(np.stack([g[:, :, 0], np.zeros(g.shape[:2]), g[:, :, 1]], 2), .5)
    away[np.floor(p[:, 2]-corner[1]).astype(int), np.floor(p[:, 0]-corner[0]).astype(int)] = True
    d = nd.distance_transform_edt(np.pad(~away, 1, constant_values=False))[1:-1, 1:-1]
    np.save(folder/'rim.npy', np.minimum(d, 500).astype('f2'))
    (folder/'rim.json').write_text(json.dumps(dict(corner=corner, step=1)))
    return int(there.sum())


# ---- Making CACHE/things
def file_start():
    global T_, S_
    from things import Things
    T_, S_ = Things(), Shown()


def file_raster(path):
    from things import raster
    t = Tile(start(path).raw)
    g, _, _ = T_.of(path)
    return path, [int(k) for k in np.unique(g) if k > 1], raster(t, g).astype('f8')


def ground_below(R):
    from things import on_ground
    return on_ground(R, S_)


def beds(job):
    """What every tuft of the garden beds goes with: (group, or 0 = the ground below, share of its change).
    Tufts are parts of a plant, so many hang in the air. One goes with a group (planter, hanging basket)
    when it touches it above the ground. Climbers on a wall follow the ground less the higher they are"""
    from scipy.spatial import cKDTree
    from codec import Beds
    f, R = job
    b = Beds(start(f['path']).raw, f['x0'], f['z0'])
    x, y, z = b.xyz.T
    box = [x.min(), z.min(), x.max(), z.max()]
    id, tri = S_.near(box, 1)
    on, share = np.zeros(len(x), 'i4'), np.ones(len(x), 'f4')
    if not len(id):
        return f['path'], on, share*0
    k, w = Below(tri).hit(x, z)
    ground = np.where(k >= 0, (tri[k, :, 1]*w).sum(1), y)
    low, h = y-.5*b.rows[:, 6]/16384-ground, y-ground
    if len(R):
        T = cKDTree(R[:, 1:3]/10+.05)
        for reach, m in ((.36, low > .1), (.09, low <= .1)):
            q = np.flatnonzero(m)
            near = T.query_ball_point(np.c_[x[q], z[q]], reach)
            n = np.array([len(e) for e in near], int)
            if not n.sum():
                continue
            i, c = np.repeat(q, n), np.concatenate([np.array(e, int) for e in near])
            up = np.maximum(np.maximum(R[c, 3]-y[i], y[i]-R[c, 4]-.3*(low[i] <= .1)), 0)
            d = np.hypot(np.hypot(R[c, 1]/10+.05-x[i], R[c, 2]/10+.05-z[i]), up)
            ok = (d < reach) & (R[c, 4] > ground[i]+.08)
            i, c, d = i[ok], c[ok], d[ok]
            o = np.lexsort((R[c, 0], d, i))
            i, first = np.unique(i[o], return_index=True)
            on[i] = R[c[o][first], 0]
    B = Base()
    t = np.floor(x/TILE).astype(int), np.floor(z/TILE).astype(int)
    for a in sorted(set(zip(*map(np.ndarray.tolist, t)))):
        m = (t[0] == a[0]) & (t[1] == a[1])
        if a in B.tiles:
            j, i = ((z[m]-a[1]*TILE)/STEP).astype(int), ((x[m]-a[0]*TILE)/STEP).astype(int)
            share[m] = np.where(B.tile(a)['inside'][j, i], 0, 1)
    v = np.load(GROUND/'walls.npy')
    v = v[(v[:, 0] > box[0]-2) & (v[:, 0] < box[2]+2) & (v[:, 1] > box[1]-2) & (v[:, 1] < box[3]+2)]
    if len(v):
        d, _ = cKDTree(v[:, :2]).query(np.c_[x, z], distance_upper_bound=1.)
        share[np.isfinite(d)] *= (1-smooth(h-.3))[np.isfinite(d)]
    share[k < 0] = 0
    return f['path'], on, share


# ---- Keys, lock, main
def digest(paths):
    h = hashlib.sha1()
    for p in paths:
        s = Path(p)
        h.update(s.name.encode()+str(s.stat().st_size).encode())
        with open(s, 'rb') as f:
            for part in iter(lambda: f.read(1 << 22), b''):
                h.update(part)
    return h.hexdigest()[:16]


def stamp(paths):
    # Size and time are enough here: the hash of 300 MB at every start would cost seconds
    return ' '.join(f'{p.name}:{p.stat().st_size}:{int(p.stat().st_mtime)}' for p in paths)


def keys():
    ground = f'{START} {VERSION} {STEP} {TILE}'
    return dict(ground=ground, map=lambda: stamp([p for p in [NEW['map']/'grid.json']+[NEW['map']/f'{n}.npy' for n in MAPS] if p.exists()]),
                things=lambda: f'{ground} {THINGS_VERSION} '+stamp([p for p in (NEW['inventory']/n for n in INVENTORY) if p.exists()]))


def make_ground(new, jobs, key):
    (new/'tiles').mkdir(parents=True)
    t0 = time.time()
    print(places(new), f'{time.time()-t0:.0f} s', flush=True)
    np.save(new/'covered.npy', arcades())
    want = sorted({(i, j) for c in json.loads((new/'cells.json').read_text()) for i in range(int(c['box'][0]//TILE), int((c['box'][2]-1e-6)//TILE)+1) for j in range(int(c['box'][1]//TILE), int((c['box'][3]-1e-6)//TILE)+1)})
    W, F, tiles = [], [], []
    with ProcessPoolExecutor(jobs, initializer=base_start, initargs=(new, new/'covered.npy')) as pool:
        for t, w, f in pool.map(base_tile, want):
            if (new/'tiles'/f'{t[0]}_{t[1]}.npz').exists():
                tiles.append(t)
            W += [w] if w is not None else []
            F += [f] if f is not None else []
    np.save(new/'walls.npy', np.concatenate(W)); np.save(new/'floors.npy', np.concatenate(F))
    (new/'tiles.json').write_text(json.dumps(tiles))
    m2 = rim(new, tiles)
    print(f'{len(tiles)} tiles, {m2/1e6:.2f} km2 of ground, {sum(map(len, W))} places along walls, {sum(map(len, F))} points of floors, {time.time()-t0:.0f} s', flush=True)


class Changed(Exception):
    pass


def make_map(new, jobs, key):
    """A copy of the map in whole numbers of 0.25 mm (heights: 2.5 mm), a quarter of the size"""
    meta = json.loads((NEW['map']/'grid.json').read_text(encoding='utf8'))
    meta['stored'] = {}
    for n, kind in MAPS.items():
        if (NEW['map']/f'{n}.npy').exists():
            a = np.load(NEW['map']/f'{n}.npy')
            assert list(a.shape) == list(meta['shape']), f'{n}.npy has another shape than grid.json says'
            if kind == 'i2':
                unit = (.0025, 65.) if n == 'target' else (.00025, 0.)
                meta['stored'][n] = unit
                q = np.rint((np.nan_to_num(a, nan=unit[1])-unit[1])/unit[0])
                assert np.abs(q).max() < 32767, f'{n}.npy: too large'
                a = np.where(np.isfinite(a), q, -32768).astype('i2')
            np.save(new/f'{n}.npy', a.astype(kind))
    (new/'grid.json').write_text(json.dumps(meta), encoding='utf8')
    if keys()['map']() != key:
        raise Changed


def make_things(new, jobs, key):
    from things import Things, merge
    t0 = time.time()
    for n in INVENTORY:
        if (NEW['inventory']/n).exists():
            shutil.copyfile(NEW['inventory']/n, new/n)
    if keys()['things']() != key:
        raise Changed
    T = Things()
    where, R = {}, []
    with ProcessPoolExecutor(jobs, initializer=file_start) as pool:
        for path, groups, r in pool.map(file_raster, sorted(T.files, key=lambda p: -T.files[p]['corners']), chunksize=4):
            for g in groups:
                where.setdefault(g, []).append(path)
            R.append(r)
        R = merge(np.concatenate(R))
        tile = np.floor(R[:, 1]/10/TILE).astype(int)*10000+np.floor(R[:, 2]/10/TILE).astype(int)
        o = np.argsort(tile, kind='stable')
        parts = np.split(o, np.flatnonzero(np.diff(tile[o]))+1)
        foot = np.concatenate(list(pool.map(ground_below, [R[p] for p in parts], chunksize=2)))
        foot = foot[np.lexsort((foot['j'], foot['i'], foot['g']))]
        x, z = (R[:, 1]+.5)/10, (R[:, 2]+.5)/10
        jobs_ = [(f, R[(x > f['box'][0]-1) & (x < f['box'][2]+1) & (z > f['box'][1]-1) & (z < f['box'][3]+1)]) for f in lists()['beds']]
        on, share = {}, {}
        for path, a, q in pool.map(beds, jobs_):
            on[path.replace('/', '|')], share[path.replace('/', '|')] = a, q
    np.save(new/'foot.npy', foot)
    np.savez(new/'beds.npz', **on); np.savez(new/'beds_share.npz', **share)
    (new/'files.json').write_text(json.dumps({str(k): sorted(v) for k, v in sorted(where.items())}))
    n, q = np.concatenate(list(on.values())), np.concatenate(list(share.values()))
    print(f'{len(T.files)} files, {len(R)} raster cells of {len(where)} rigid groups, {len(foot)} on the ground; {len(n)} bed plants, {int((n > 0).sum())} on a group, {int(((n == 0) & (q < 1)).sum())} at walls, {time.time()-t0:.0f} s', flush=True)


def folder_of(part, key):
    return CACHE/part if part == 'ground' else CACHE/f"{part}-{hashlib.sha1(key.encode()).hexdigest()[:10]}"


def ready(jobs=3):
    """Makes what is missing or old and names the folders to all modules. Several runs may ask at the
    same time: one works, the others wait. Import modules that read the map or the inventory after this"""
    import common
    CACHE.mkdir(parents=True, exist_ok=True)
    lock = CACHE/'busy'
    pins = {}
    for part, make in (('ground', make_ground), ('map', make_map), ('things', make_things)):
        while True:
            key = keys()[part]
            key = key() if callable(key) else key
            to = folder_of(part, key)
            if (to/'key.json').exists() and json.loads((to/'key.json').read_text()) == key:
                break
            try:
                lock.mkdir()
            except FileExistsError:
                print('waiting for another run to finish', CACHE, '(if none is running, remove the folder "busy" in it)', flush=True)
                while lock.exists():
                    time.sleep(2)
                continue
            try:
                new = CACHE/(part+'.new')
                shutil.rmtree(new, ignore_errors=True)
                new.mkdir()
                os.environ['GROUND25_THINGS'] = str(new)
                common.THINGS = new
                try:
                    make(new, jobs, key)
                except Changed:
                    print(f'the {part} changed while it was read; again', flush=True)
                    time.sleep(10)
                    continue
                (new/'key.json').write_text(json.dumps(key))
                shutil.rmtree(to, ignore_errors=True)
                new.rename(to)
            finally:
                lock.rmdir()
        if part != 'ground':
            pins[part] = str(to)
            (to/'used').write_text('')
            # Versions that no run has asked for in 25 minutes
            for old in CACHE.glob(part+'-*'):
                if old != to and time.time()-(old/'used' if (old/'used').exists() else old).stat().st_mtime > 1500:
                    shutil.rmtree(old, ignore_errors=True)
    pin(pins)
    return pins


def pin(pins):
    """Lets this process and those it starts read these versions of map and inventory"""
    import common
    for part, to in pins.items():
        if not (Path(to)/'key.json').exists():
            raise SystemExit(f'The version of the {part} this run was made with is gone ({to}): make the run again')
        (Path(to)/'used').write_text('')
        os.environ['GROUND25_'+part.upper()] = to
        for m in [common]+[sys.modules[n] for n in ('things', 'field', 'build', 'rest', 'check', '__main__') if n in sys.modules]:
            setattr(m, part.upper(), Path(to))


if __name__ == '__main__':
    ready(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
