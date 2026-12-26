"""From the field to the files: ground cells, paving and things, plants, lamps and all else that carries a height.

    ground    every place x, z has one change, so corners shared by cells and the two edges of a kerb
              stay together. Number and order of corners and triangles do not change
    loose     paving and small pieces: every corner takes the change of the ground triangle below it.
              From 0.15 m above the ground on (hedges) the smooth field takes over
    rigid     the whole group one number: the median below its foot
    sink      ground that would come up through thin paving or a floor goes down a little further

rest.py does the files of which there is only one for the whole campus."""
import zlib
from common import *
from cache import GROUND, Base, Shown, tile_box
from codec import Beds, Cell, Plants, Tile
from scipy import ndimage as nd
import field
from things import Rows, Things, merge, on_ground, raster

KEEP = .004            # paving that lies higher than this today keeps at least this much
LOUD = set()           # tiles of the field with a change


# ---- Splitting groups
def split_file(job):
    path, want = job
    t = Tile(start(path).raw)
    g, p, _ = THINGS_.of(path)
    m = np.isin(g, want)
    u, first, i = np.unique(p[m], return_index=True, return_inverse=True)
    low, top = np.full((len(u), 3), np.inf), np.full((len(u), 3), -np.inf)
    np.minimum.at(low, i.ravel(), t.xyz[m]); np.maximum.at(top, i.ravel(), t.xyz[m])
    return u, g[m][first], low, top


def split_raster(job):
    path, ids = job
    t = Tile(start(path).raw)
    g, _, _ = THINGS_.of(path)
    return raster(t, np.where(np.isin(g, ids), g, 0))


def split_start(split=None):
    global THINGS_
    THINGS_ = Things(split)


def split(D, T, pool_of, near=None):
    """Takes groups apart (key "split" of the decisions), so that each part can follow the ground by itself:
      levels   a flight of steps: pieces whose tops lie within 5 cm are one step, thick boulders stand alone
      pieces   every piece alone
      parts    pieces with their middle in a polygon: 'stand' (a thing of its own) or 'mass' (loose, like leaves)
    Returns (pieces, their group) for Things, feet of the parts, {part: note}; the parts are added to T.groups"""
    import shapely
    want = [g for g in sorted(D.split) if near is None or hits(T.groups[g]['box'], near)]
    if not want:
        return None, np.load(THINGS/'foot.npy', mmap_mode='r'), {}
    files = json.loads((THINGS/'files.json').read_text())
    paths = sorted({p for g in want for p in files[str(g)]})
    with pool_of(split_start) as pool:
        U, G, L, H = (np.concatenate(q) for q in zip(*pool.map(split_file, [(p, want) for p in paths])))
    u, i = np.unique(U, return_inverse=True)
    low, top, of = np.full((len(u), 3), np.inf), np.full((len(u), 3), -np.inf), np.zeros(len(u), 'i4')
    np.minimum.at(low, i.ravel(), L); np.maximum.at(top, i.ravel(), H)
    of[i.ravel()] = G
    mid, to, notes = (low+top)/2, of.copy(), {}
    def add(g, m, note, part=None):
        n = len(T.groups)
        T.groups.append(dict(T.groups[g], id=n, follow='stand', part_of=g, trees=[], lamps=[], receivers=[],
                             box=[low[m, 0].min(), low[m, 2].min(), top[m, 0].max(), top[m, 2].max()]))
        notes[n], to[m] = note, n
        if part and 'value' in part:
            D.groups[n] = {k: part[k] for k in ('value', 'reach', 'free') if k in part}
    charts = {c['name']: np.array(c['corners']).mean(0) for c in table('src/receivers.json')['charts']}
    for g in want:
        how, own, first = D.split[g], np.flatnonzero(of == g), len(T.groups)
        if isinstance(how, str):
            tall = (top[own, 1]-low[own, 1] > .45) | (how == 'pieces')
            o = own[~tall][np.argsort(top[own[~tall], 1], kind='stable')]
            sets = np.split(o, np.flatnonzero(np.diff(top[o, 1]) > .05)+1) if len(o) else []
            for part in sets+[np.array([k]) for k in own[tall]]:
                m = np.zeros(len(u), bool); m[part] = True
                add(g, m, 'step' if len(part) > 1 else 'piece')
            # A light chart goes with the part whose surface it lies on
            for name in T.groups[g].get('receivers') or []:
                c = charts[name]
                d = np.hypot(np.maximum(np.maximum(low[own, 0]-c[0], c[0]-top[own, 0]), 0), np.maximum(np.maximum(low[own, 2]-c[2], c[2]-top[own, 2]), 0))
                k = own[np.argmin(np.abs(top[own, 1]-c[1])+d+.2*np.hypot(mid[own, 0]-c[0], mid[own, 2]-c[2]))]
                T.groups[to[k]]['receivers'].append(name)
            T.groups[g]['receivers'] = []
        else:
            for part in how:
                m = (to == g) & shapely.contains_xy(shapely.Polygon(part['polygon']), mid[:, 0], mid[:, 2])
                if part['as'] == 'mass':
                    to[m] = 0
                elif m.any():
                    add(g, m, part['name'], part)
        print(f"  group {g} {T.groups[g]['group'] or T.groups[g]['objects'][0]}: {len(own)} pieces, {len(T.groups)-first} parts, {int((to[own] == 0).sum())} loose, {int((to[own] == g).sum())} left in the group")
    ids = sorted(set(to[to > 1].tolist()))
    with pool_of(split_start, (u, to)) as pool:
        R = merge(np.concatenate(list(pool.map(split_raster, [(p, ids) for p in paths]))))
    foot = np.load(THINGS/'foot.npy')
    foot = np.concatenate([foot[~np.isin(foot['g'], want)], on_ground(R, Shown())])
    return (u, to), foot[np.argsort(foot['g'], kind='stable')], notes


# ---- What the ground does at a point
class Sampler:
    """The shown ground below points, by tiles; the last tiles are kept"""

    def __init__(self, folder, most=6, name='move.npy'):
        self.shown, self.kept, self.most = Shown(), {}, most
        self.field, self.soft = field.Field(folder/'field'), Soft(folder)
        p = folder/name
        self.move = np.load(p, mmap_mode='r') if p.exists() else None

    def tile(self, t):
        if t not in self.kept:
            if len(self.kept) >= self.most:
                self.kept.pop(next(iter(self.kept)))
            id, tri = self.shown.near(tile_box(t), .1)
            self.kept[t] = id, Below(tri), self.move[self.shown.i[id]].astype('f8') if self.move is not None else None
        return self.kept[t]

    def below(self, x, z):
        """number of the shown triangle (-1: none), weights, height of the ground, its change there"""
        id, w, y, d = np.full(len(x), -1, 'i8'), np.zeros((len(x), 3)), np.full(len(x), np.nan), np.zeros(len(x))
        for t, m in by_tile(x, z):
            n, B, move = self.tile(t)
            if not len(n):
                continue
            k, v = B.hit(x[m], z[m])
            ok = k >= 0
            q, k, v = m[ok], k[ok], v[ok]
            id[q], w[q], y[q] = n[k], v, (B.tri[k, :, 1]*v).sum(1)
            if move is not None:
                d[q] = (move[k]*v).sum(1)
        return id, w, y, d

    def smooth(self, x, z):
        """The change of the ground, softened over about a metre"""
        out = np.zeros(len(x))
        for t, m in by_tile(x, z):
            if beside(t):
                out[m] = self.soft.grid(tile_box(t)).at(x[m], z[m])
        return out


class Soft:
    """The change the ground of a run really makes, every 0.5 m (work/soft), softened: for what stands higher
    than the ground (leaves of a hedge) and for the slope of normals"""
    step, pad = .5, 6

    def __init__(self, folder):
        self.folder, self.kept, self.done = folder/'soft', {}, {}

    def tile(self, t):
        if t not in self.kept:
            if len(self.kept) > 60:
                self.kept.pop(next(iter(self.kept)))
            p = self.folder/f'{t[0]}_{t[1]}.npy'
            self.kept[t] = np.load(p) if p.exists() else None
        return self.kept[t]

    def grid(self, box, slope=False):
        key = tuple(box), slope
        if key in self.done:
            return self.done[key]
        s, n = self.step, round(TILE/self.step)
        i0, j0 = int(np.floor(box[0]/s))-self.pad, int(np.floor(box[1]/s))-self.pad
        i1, j1 = int(np.ceil(box[2]/s))+self.pad, int(np.ceil(box[3]/s))+self.pad
        a = np.zeros((j1-j0, i1-i0))
        for tj in range(j0//n, (j1-1)//n+1):
            for ti in range(i0//n, (i1-1)//n+1):
                q = self.tile((ti, tj))
                if q is not None:
                    u0, u1, v0, v1 = max(i0, ti*n), min(i1, ti*n+n), max(j0, tj*n), min(j1, tj*n+n)
                    a[v0-j0:v1-j0, u0-i0:u1-i0] = q[v0-tj*n:v1-tj*n, u0-ti*n:u1-ti*n]
        there = np.isfinite(a).astype('f8')
        blur = lambda q: nd.gaussian_filter(q, .75/s, truncate=3)
        a = blur(np.nan_to_num(a))/np.maximum(blur(there), 1e-6)
        G = Grid(a, i0*s, j0*s, s)
        out = G
        if slope:
            gz, gx = np.gradient(a, s)
            out = G, gx, gz
        if len(self.done) > 8:
            self.done.pop(next(iter(self.done)))
        self.done[key] = out
        return out


def soft(t):
    b, n = tile_box(t), round(TILE/Soft.step)
    q = (np.arange(n)+.5)*Soft.step
    X, Z = np.meshgrid(b[0]+q, b[1]+q)
    id, _, _, d = S.below(X.ravel(), Z.ravel())
    np.save(FOLDER/'soft'/f'{t[0]}_{t[1]}.npy', np.where(id >= 0, d, np.nan).reshape(X.shape).astype('f4'))


def by_tile(x, z):
    if not len(x):
        return
    i, j = np.floor(np.asarray(x)/TILE).astype(int), np.floor(np.asarray(z)/TILE).astype(int)
    if i.min() == i.max() and j.min() == j.max():
        yield (int(i[0]), int(j[0])), np.arange(len(x))
        return
    key = i*100000+j
    o = np.argsort(key, kind='stable')
    for m in np.split(o, np.flatnonzero(np.diff(key[o]))+1):
        yield (int(i[m[0]]), int(j[m[0]])), m


def tilt(ns, gx, gz):
    """Normals after y += c(x, z): the plane leans by the slope of c"""
    n = ns.astype('f8')
    m = np.stack([n[:, 0]-gx*n[:, 1], n[:, 1], n[:, 2]-gz*n[:, 1]], 1)
    m *= 127/np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    use = np.hypot(gx, gz) > .004
    return np.where(use[:, None], np.rint(m), n).astype('i1')


def beside(t):
    return any((t[0]+i, t[1]+j) in LOUD for i in (-1, 0, 1) for j in (-1, 0, 1))


def loud(box):
    """Is there a tile with a change in reach of the box?"""
    a, b, c, d = (int(np.floor(v/TILE)) for v in (box[0]-5, box[1]-5, box[2]+5, box[3]+5))
    return any((i, j) in LOUD for i in range(a, c+1) for j in range(b, d+1))


# ---- Places of the ground
def levels(folder, cells, doors, foot, stays):
    """The change of every corner. The field, but
      - a corner that lies on the long side of a needle-thin triangle follows
        that side, or the ground would get a small cliff there
      - corners of triangles in front of a door that stays stay, and those of
        triangles below things that stay (stays: their groups), where they would
        move by more than 2 cm
      - the ground does not go below the foot of a wall or far below a floor outdoors
      - the seam to the beaches and the typed garden stay to the bit"""
    P, own = np.load(GROUND/'place.npy', mmap_mode='r'), np.load(GROUND/'own.npy')
    F = field.Field(folder/'field')
    use = np.unique(np.concatenate([own[c['c']:c['c']+c['n']] for c in cells])) if cells else np.empty(0, int)
    p = np.asarray(P[use], 'f8')
    D = np.zeros(len(P))
    for t, m in by_tile(p[:, 0], p[:, 1]):
        if beside(t):
            D[use[m]] = F.grid(tile_box(t)).at(p[m, 0], p[m, 1])
    D[np.abs(D) < 2e-4] = 0
    fixed = np.load(GROUND/'still.npy')
    fixed[use[field.typed_garden(p[:, 0], p[:, 1])]] = True
    D[fixed] = 0

    # Triangles of the ground at doors that stay (0.1 to 1 m in front) and below things that stay
    q = [np.empty((0, 2))]
    for r in doors:
        if r['action'] == 'stay' and loud([r['x'], r['z'], r['x'], r['z']]):
            a, b = np.meshgrid(np.linspace(-.6, .6, 7), np.linspace(.1, 1, 10))
            q.append(np.c_[(r['x']+b*r['out_x']-a*r['out_z']).ravel(), (r['z']+b*r['out_z']+a*r['out_x']).ravel()])
    q = np.concatenate(q)
    np.save(folder/'first.npy', moved(D[own]))
    S = Sampler(folder, 2, 'first.npy')
    move, shown = S.move, S.shown
    id, _, _, d = S.below(q[:, 0], q[:, 1])
    f = foot[np.isin(foot['g'], stays)]
    e = (move[shown.i[f['t']]]*f['w']).sum(1) if len(f) else np.empty(0)
    held = np.unique(own[source(shown, np.unique(np.r_[id[(id >= 0) & (np.abs(d) > .008)], f['t'][np.abs(e) > .02].astype('i8')])).ravel()])
    held = held[D[held] != 0]
    near = [(r['x'], r['z']) for r in doors if r.get('own') and not isinstance(r['action'], str)]
    for a, b in near:                        # an own level at a door comes first
        held = held[np.hypot(*(np.asarray(P[held], 'f8')-(a, b)).T) > 3]
    by = -D[held]
    D[held], fixed[held] = 0, True
    ease(D, P, use, held, by, fixed)

    # Lower bounds: (triangle, weights, least change)
    T, W, L = [], [], []
    def bound(x, z, t, w, least):
        ok = np.ones(len(x), bool)
        for a, b in near:
            ok &= np.hypot(x-a, z-b) > 6
        T.append(t[ok].astype('i8')); W.append(w[ok]); L.append(least[ok])
    q = np.load(GROUND/'walls.npy')
    q = q[q[:, 2] < 4]
    q = q[near_loud(q[:, 0], q[:, 1])]
    id, w, _, _ = S.below(q[:, 0], q[:, 1])
    k = id >= 0
    bound(q[k, 0], q[k, 1], id[k], w[k], np.minimum(.005-q[k, 2], 0))
    f = np.load(GROUND/'floors.npy', mmap_mode='r')
    f = f[(move[shown.i[f['t']]]*f['w']).sum(1) < -.05]
    f = f[~indoors(f['x'], f['z'])]
    bound(f['x'], f['z'], f['t'], f['w'], np.minimum(f['old'], 0)-.09)
    T, W, L = np.concatenate(T), np.concatenate(W), np.concatenate(L)
    raised, before = np.zeros(len(P), bool), D.copy()
    if len(T):
        c = own[source(shown, T)]
        # Weights in the triangle of the file, which is larger than the shown one where an edge was cut
        x, z = ((np.asarray(shown.v[shown.i[T]])[:, :, k]*W).sum(1).astype('f8') for k in (0, 2))
        W = weights(np.asarray(P[c], 'f8'), x, z)
        for _ in range(4):
            short = L-(D[c]*W).sum(1)
            m = short > .002
            if not m.any():
                break
            up = np.zeros(len(P))
            np.maximum.at(up, c[m].ravel(), np.repeat(short[m]+.001, 3))
            m = (up > 0) & ~fixed & (D < 0)
            D[m] = np.minimum(D[m]+up[m], 0)
            raised |= m
        k = np.flatnonzero(raised)
        ease(D, P, use, k, (D-before)[k], fixed)

    # Upper bounds: the ground does not rise through the floor of a building
    f = np.load(GROUND/'floors.npy', mmap_mode='r')
    f = f[(f['old'] > .001) & ((move[shown.i[f['t']]]*f['w']).sum(1) > f['old']-KEEP)]
    before, sunk = D.copy(), np.zeros(len(P), bool)
    if len(f):
        c, W = own[source(shown, f['t'].astype('i8'))], np.asarray(f['w'], 'f8')
        x, z = ((np.asarray(shown.v[shown.i[f['t']]])[:, :, k]*W).sum(1).astype('f8') for k in (0, 2))
        W = weights(np.asarray(P[c], 'f8'), x, z)
        for _ in range(4):
            v = (D[c]*W).sum(1)-np.maximum(f['old']-KEEP, 0)
            m = v > 2e-4
            if not m.any():
                break
            down = np.zeros(len(P))
            np.maximum.at(down, c[m].ravel(), shares(v[m]+3e-4, W[m], np.where(fixed[c[m]], 0, np.maximum(D[c[m]], 0))).ravel())
            D -= down
            sunk |= down > 0
        k = np.flatnonzero(sunk)
        ease(D, P, use, k, (D-before)[k], fixed)
    del S, move, shown

    r = np.load(GROUND/'needles.npy')
    r = r[(D[r[:, :3].astype('i8')] != 0).any(1)]
    e = np.zeros(0)
    if len(r):
        n, k = np.unique(r[:, :3].astype('i8'), return_inverse=True)
        a, b, c = k.reshape(-1, 3).T
        s, here = r[:, 3], D[n]
        before, count = here.copy(), np.maximum(np.bincount(c, minlength=len(n)), 1)
        free = ~fixed[n] & (np.bincount(c, minlength=len(n)) > 0)
        for _ in range(200):
            step = np.where(free, np.bincount(c, here[a]*(1-s)+here[b]*s, len(n))/count-here, 0)
            here = here+step
            if np.abs(step).max() < 1e-5:
                break
        e = np.abs(here-before)
        D[n] = here
    D[np.abs(D) < 2e-4] = 0
    np.save(folder/'first.npy', moved(D[own]))
    print(f'  {len(use)} places in {len(cells)} cells, change {D.min():.3f} to {D.max():.3f} m; {len(held)} held at doors and under things that stay, {int(raised.sum())} raised to the foot of a wall or a floor, {int(sunk.sum())} lowered below a floor, {int((e > .005).sum())} moved by more than 5 mm to fit the side of a needle (most {e.max(initial=0):.3f} m)')
    return D[own]


def ease(D, P, use, at, by, fixed, slope=.1, far=12.):
    """Around places that were set by themselves (moved by 'by') the others come along, less with every metre by
    this slope. A drop of the ground that was there before, at a wall or a bank, stays"""
    from scipy.spatial import cKDTree
    if not len(at):
        return
    near = use[(D[use] != 0) & ~fixed[use]]
    near = near[~np.isin(near, at)]
    d, k = cKDTree(np.asarray(P[at], 'f8')).query(np.asarray(P[near], 'f8'), k=min(8, len(at)), distance_upper_bound=far)
    d, k = (q.reshape(len(near), -1) for q in (d, k))
    ok = np.isfinite(d)
    k = np.where(ok, k, len(at))
    v, by = np.r_[D[at], 0][k], np.r_[by, 0][k]
    d = np.where(ok, slope*d, np.inf)
    now = D[near]
    low = np.minimum(np.where(by > 0, v-d, -np.inf).max(1), now+np.maximum(by-d, 0).max(1))
    high = np.maximum(np.where(by < 0, v+d, np.inf).min(1), now-np.maximum(-by-d, 0).max(1))
    D[near] = np.maximum(np.minimum(now, high), low)


def weights(t, x, z):
    """Weights of the corners t (n,3,2) for points in a triangle"""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    det = (b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0]
    with np.errstate(divide='ignore', invalid='ignore'):
        v = ((x-a[:, 0])*(c-a)[:, 1]-(z-a[:, 1])*(c-a)[:, 0])/det
        w = ((z-a[:, 1])*(b-a)[:, 0]-(x-a[:, 0])*(b-a)[:, 1])/det
    W = np.clip(np.nan_to_num(np.stack([1-v-w, v, w], 1), nan=1/3, posinf=1/3, neginf=1/3), 0, 1)
    return W/W.sum(1, keepdims=True)


def near_loud(x, z):
    """Which points have a tile with a change beside them"""
    out = np.zeros(len(x), bool)
    for t, m in by_tile(x, z):
        out[m] = beside(t)
    return out


def indoors(x, z):
    """Which points lie inside the outline of a building"""
    B, out = Base(), np.zeros(len(x), bool)
    for t, m in by_tile(x, z):
        if t in B.tiles:
            out[m] = B.tile(t)['inside'][((z[m]-t[1]*TILE)/STEP).astype(int).clip(0, round(TILE/STEP)-1), ((x[m]-t[0]*TILE)/STEP).astype(int).clip(0, round(TILE/STEP)-1)]
    return out


def moved(corner):
    """Change of every shown corner from the change of the corners of the files"""
    out = np.zeros(len(np.load(GROUND/'shown_v.npy', mmap_mode='r')), 'f4')
    for c in json.loads((GROUND/'cells.json').read_text()):
        out[c['v']:c['v']+c['n']] = corner[c['c']:c['c']+c['n']]
    out[np.load(GROUND/'extra_v.npy')] = (corner[np.load(GROUND/'extra_c.npy')]*np.load(GROUND/'extra_w.npy')).sum(1)
    return out


def source(shown, triangles):
    """Corners (of the files, numbered through all cells) of the file's triangle that each shown triangle belongs to"""
    out = np.zeros((len(triangles), 3), 'i8')
    if len(triangles):
        at = np.searchsorted([c['t'] for c in shown.cells], triangles, 'right')-1
        for k in np.unique(at):
            c, m = shown.cells[k], at == k
            out[m] = Cell(start(c['path']).raw).index[np.asarray(shown.s[triangles[m]])]+c['c']
    return out


def stands(folder, foot, T, values):
    """The value of every rigid group, and the groups below which the ground moves by another amount"""
    shown, move = Shown(), np.load(folder/'first.npy', mmap_mode='r')
    out, rows = {g: round(v*8192)/8192 for g, v in values.items() if v}, []
    if len(foot):
        d = (move[shown.i[foot['t']]]*foot['w']).sum(1)
        a = np.flatnonzero(np.r_[True, foot['g'][1:] != foot['g'][:-1]])
        for a, b in zip(a, np.r_[a[1:], len(foot)]):
            g, q = int(foot['g'][a]), d[a:b]
            v = values.get(g, 0.)
            if v is None:
                v = float(np.median(q))
            out[g] = round(v*8192)/8192
            if np.abs(q-v).max() > .02:
                rows.append((g, T.groups[g]['follow'], out[g], float((q-v).min()), float((q-v).max())))
    return {g: v for g, v in out.items() if v}, rows


# ---- One file of paving and things
def begin(folder, out, level, split_, values, loud_, apart=(), name='move.npy'):
    global S, OUT, THINGS_, ROWS, TABLE, LOUD, LAST, FOLDER, APART
    LOUD = loud_
    S, OUT, THINGS_, LAST = Sampler(folder, name=name), Out(out, level), Things(split_), None
    FOLDER, ROWS, APART = folder, Rows(), sorted(apart)
    TABLE = np.zeros(max(65536, max(values, default=0)+1))
    TABLE[list(values)] = list(values.values())


def last():
    """The ground as it is after sink"""
    global LAST
    if LAST is None:
        LAST = Sampler(FOLDER, 6, 'last.npy')
    return LAST


def cover(x, z):
    """Numbers of the different points, and which each point is"""
    key = (x.astype('i8') << 32)+z.astype('i8')
    _, one, back = np.unique(key, return_index=True, return_inverse=True)
    return one, back.ravel()


def prop(f):
    """Writes one file of props/. need: shown triangles of the ground that lie too high, and by how much"""
    file = start(f['path'])
    out = dict(path=f['path'], size=None, span=None, need=None, most=0.)
    t = Tile(file.raw)
    g, _, on = THINGS_.of(f['path'])
    loose = (g < 2) & (on == 0)
    dy = np.where(loose, 0, np.where(g > 1, TABLE[g], np.where((on > 0) & (on < 65535), TABLE[on], 0)))
    x, y, z = t.xyz.T
    k, ns = np.flatnonzero(loose), t.ns
    if len(k):
        one, back = cover(t.steps[k, 0], t.steps[k, 2])
        u, v = x[k][one], z[k][one]
        id, _, h, d = S.below(u, v)
        c = S.smooth(u, v)
        if d.any() or c.any():
            here = id[back] >= 0
            a = smooth((np.where(here, y[k]-np.nan_to_num(h[back]), 0)-.15)/.5)
            dy[k] = np.where(here, d[back], c[back])*(1-a)+c[back]*a
            G, gx, gz = S.soft.grid([x[k].min(), z[k].min(), x[k].max(), z[k].max()], True)
            ns = t.ns.copy()
            ns[k] = tilt(t.ns[k], G.at(x[k], z[k], gx), G.at(x[k], z[k], gz))
    out['most'] = float(np.abs(dy).max(initial=0))
    if f['tier'] < 2:
        # Span of the objects that throw shadows, as in tools/pack-props.mjs
        q = (t.xyz[:, 1]+np.rint(dy*8192)/8192).astype('f4').astype('f8')
        out['span'] = int(np.ceil(q.max()-q.min()))
    n = OUT.save(file, t.raised(dy, ns) if out['most'] else file.raw)
    if out['most']:
        out['size'] = n
    out['need'] = need(t, dy)
    return out


def thin(t, step=.1):
    """Upward faces of thin paving near the ground: their numbers, then for points on them the point, its face, the
    weights in it, the shown triangle below, the weights in that, the height over the ground today and the area.
    Paving is mostly cut along the triangles of the ground; a face within one of them needs only its corners"""
    i = np.flatnonzero((t.rgba[t.index[:, 0], 3] & 15) != 6)
    p = t.xyz[t.index[i]]
    n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
    size = np.linalg.norm(n, axis=1)
    up = (n[:, 1] > .9*size) & (size > 1e-6) & (t.ns[t.index[i]].astype(int).sum(1)[:, 1] > 340)
    i, p, size = i[up], p[up], size[up]
    if not len(i):
        return None
    c = p.mean(1)
    id, w, y, _ = S.below(c[:, 0], c[:, 2])
    h = c[:, 1]-np.nan_to_num(y)
    ok = (id >= 0) & (h > -.05) & (h < .1)
    i, p, size, id = i[ok], p[ok], size[ok], id[ok]
    if not len(i):
        return None
    # Corners in the plane of the triangle below the middle
    g = S.shown.v[S.shown.i[id]].astype('f8')
    a, b, c = g[:, :1], g[:, 1:2], g[:, 2:]
    det = (b-a)[..., 0]*(c-a)[..., 2]-(b-a)[..., 2]*(c-a)[..., 0]
    det = np.where(np.abs(det) < 1e-9, np.nan, det)
    q = p-a
    v = (q[..., 0]*(c-a)[..., 2]-q[..., 2]*(c-a)[..., 0])/det
    u = (q[..., 2]*(b-a)[..., 0]-q[..., 0]*(b-a)[..., 2])/det
    W = np.stack([1-v-u, v, u], 2)
    # A corner may lie 2 mm outside, measured across the triangle from each side
    side = np.linalg.norm((np.roll(g, -1, 1)-np.roll(g, -2, 1))[:, :, [0, 2]], axis=2)
    whole = (W*(np.abs(det)/np.maximum(side, 1e-9))[:, None] > -.002).all((1, 2))
    j = np.flatnonzero(whole)
    out = [[p[j].reshape(-1, 3), np.repeat(j, 3), np.tile(np.eye(3), (len(j), 1)), np.repeat(id[j], 3), W[j].reshape(-1, 3), np.repeat(size[j]/6, 3)]]
    j = np.flatnonzero(~whole)
    if len(j):
        r, k = spread(p[j], step)
        q = p[j][k]
        e1, e2, d = q[:, 1]-q[:, 0], q[:, 2]-q[:, 0], r-q[:, 0]
        det = e1[:, 0]*e2[:, 2]-e1[:, 2]*e2[:, 0]
        u, v = (d[:, 0]*e2[:, 2]-d[:, 2]*e2[:, 0])/det, (d[:, 2]*e1[:, 0]-d[:, 0]*e1[:, 2])/det
        m, w, _, _ = S.below(r[:, 0], r[:, 2])
        ok = m >= 0
        out.append([r[ok], j[k[ok]], np.stack([1-u-v, u, v], 1)[ok], m[ok], w[ok], (size[j]/2/np.bincount(k, minlength=len(j)))[k][ok]])
    P, F, N, I, V, A = (np.concatenate(q) for q in zip(*out))
    old = P[:, 1]-(S.shown.v[S.shown.i[I], 1]*V).sum(1)
    ok = (old > -.03) & (old < .08)
    return i, P[ok], F[ok], N[ok], I[ok], V[ok], old[ok], A[ok]


def need(t, dy):
    """Points of thin paving above ground that lies (too high, too low): shown triangle, weights in it, by how much,
    change of the paving there"""
    q = thin(t)
    if q is None:
        return None, None
    i, P, F, N, I, V, old, _ = q
    own = (dy[t.index[i[F]]]*N).sum(1)
    new = old+own-(S.move[S.shown.i[I]]*V).sum(1)
    part = lambda m, v: (I[m].astype('u4'), V[m].astype('f4'), v[m].astype('f4'), own[m].astype('f4')) if m.any() else None
    high, low = np.where(old > .001, np.minimum(old, KEEP)-new, 0), new-np.maximum(old, .04)-.005
    return part(high > 2e-4, high), part(low > .005, low)


def shares(v, W, most):
    """The smallest steps of three corners that add up to v at a point with the weights W, none more than 'most'"""
    full = most <= 0
    step = np.zeros(W.shape)
    for _ in range(3):
        rest = np.maximum(v-(np.where(full, most, 0)*W).sum(1), 0)
        step = np.where(full, most, W*(rest/np.maximum((np.where(full, 0, W)**2).sum(1), 1e-9))[:, None])
        full |= step >= most
    return np.minimum(step, most)


class Asked:
    """Points that ask for another height of the triangle of the ground below them"""

    def __init__(self, corner, needs):
        self.shown = shown = Shown()
        needs = [q for q in needs if q is not None]
        self.n = sum(len(q[0]) for q in needs)
        if not self.n:
            return
        T, W, self.v, self.own = (np.concatenate([q[k] for q in needs]) for k in range(4))
        own, self.own3 = np.load(GROUND/'own.npy', mmap_mode='r'), np.load(GROUND/'own3.npy')
        self.still = np.zeros(int(self.own3.max())+1, bool)
        self.still[self.own3[np.load(GROUND/'still.npy')[own]]] = True
        x, z = ((shown.v[shown.i[T]][:, :, k].astype('f8')*W).sum(1) for k in (0, 2))
        c = source(shown, T.astype('i8'))
        P = np.load(GROUND/'place.npy', mmap_mode='r')
        self.w, self.c = weights(np.asarray(P[own[c]], 'f8'), x, z), self.own3[c]
        self.now = np.zeros(len(self.still))
        self.now[self.own3] = corner

    def steps(self, way):
        """The smallest steps of the corners (way 1: up, -1: down) that do for each point, after their weight. None goes
        more than 1 cm beyond the change of the thing above, so it may not be enough where a corner has to stay"""
        most = np.where(self.still[self.c], 0, np.maximum(way*(self.own[:, None]-self.now[self.c]), 0)+.01)
        out = np.zeros(len(self.still))
        np.maximum.at(out, self.c.ravel(), shares(self.v, self.w, most).ravel())
        return out


def touched(shown, before, after, files):
    """Files on ground that moved between the two states"""
    m = (before != after)[shown.i].any(1)
    t = shown.v[shown.i[m]][:, :, [0, 2]]
    low, high = t.min(1), t.max(1)
    return [f for f in files if ((low[:, 0] < f['box'][2]) & (high[:, 0] > f['box'][0]) & (low[:, 1] < f['box'][3]) & (high[:, 1] > f['box'][1])).any()]


def fill(folder, corner, needs, files):
    """Raises the ground where thin paving would come to lie higher above it than today: a large slab over ground that
    follows a hollow. Writes second.npy; returns the changes and the files on ground that moved by this"""
    q, first = Asked(corner, needs), np.load(folder/'first.npy')
    if not q.n:
        np.save(folder/'second.npy', first)
        return corner, []
    up = q.steps(1)[q.own3]
    corner = corner+up
    move = moved(corner)
    np.save(folder/'second.npy', move)
    again = touched(q.shown, first, move, files)
    print(f'  {q.n} points of the ground too low below paving, median {np.median(q.v)*1000:.0f} mm, most {q.v.max()*1000:.0f} mm; {int((up > 0).sum())} corners higher (most {up.max()*1000:.0f} mm), {len(again)} files again')
    return corner, again


def lower(folder, corner, needs, name):
    """How far the ground has to go down where it lies too high for the paving or floor above it, per corner"""
    shown, move = Shown(), np.load(folder/name, mmap_mode='r')
    # The same for the floors of buildings, which never move
    f = np.load(GROUND/'floors.npy', mmap_mode='r')
    m = (move[shown.i[f['t']]]*f['w']).sum(1)
    v = np.where(f['old'] > .001, np.minimum(f['old'], KEEP)-f['old']+m, 0)
    q = Asked(corner, needs+[(f['t'][v > 2e-4], f['w'][v > 2e-4], v[v > 2e-4], np.zeros(int((v > 2e-4).sum()), 'f4'))])
    if not q.n:
        return np.zeros(len(corner)), 'no ground comes through'
    q.v = q.v+3e-4
    down, W, c, left = q.steps(-1), q.w, q.c, np.arange(q.n)
    free = np.where(q.still[c], 0, W)
    part = free/np.maximum((free*W).sum(1, keepdims=True), 1e-6)
    first = (q.v-(down[c]*W).sum(1) < 1e-4).sum()
    for k in range(60):
        short = q.v[left]-(down[c[left]]*W[left]).sum(1)
        m = short > 1e-4
        left, short = left[m], short[m]
        if not len(left):
            break
        # The last rounds lower all three corners alike, which always ends
        step = down[c[left]]+short[:, None]*(part[left] if k < 40 else np.where(q.still[c[left]], 0, 1))
        np.maximum.at(down, c[left].ravel(), step.ravel())
    down[q.still] = 0
    down = down[q.own3]
    d = down[down > 0]
    return down, f'{q.n} points of the ground too high, median {np.median(q.v)*1000:.1f} mm, most {q.v.max()*1000:.0f} mm; {len(d)} corners lower (most {d.max()*1000:.0f} mm), {q.n-first} points needed more rounds, {len(left)} left'


def dip(folder, corner, needs, files, least=.015):
    """Where the ground has to go down by more than some mm the paving goes with it, or it would hang in the air.
    Writes move.npy; returns the changes and the files on ground that moved by this"""
    down, text = lower(folder, corner, needs, 'second.npy')
    print('  '+text)
    second, corner = np.load(folder/'second.npy'), corner-np.where(down > least, down, 0)
    move = moved(corner) if (down > least).any() else second
    np.save(folder/'move.npy', move)
    return corner, touched(Shown(), second, move, files) if move is not second else []


def sink(folder, corner, needs):
    """The last step: writes last.npy"""
    down, text = lower(folder, corner, needs, 'move.npy')
    print('  '+text)
    np.save(folder/'last.npy', moved(corner-down))
    return corner-down


# ---- One cell of the ground
def cell(job):
    """Writes a cell: (path, bytes on disk, checksum)"""
    c, dy = job
    file = start(c['path'])
    if not dy.any():
        OUT.save(file, file.raw)
        return c['path'], None, zlib.crc32(file.raw)
    q = Cell(file.raw)
    x, _, z = q.xyz.astype('f8').T
    dy = dy.copy()
    # Road paint lies in the middle of road triangles
    if q.paint:
        k = q.paint//3
        own = np.setdiff1d(np.unique(q.index[-k:]), np.unique(q.index[:-k]))
        if len(own):
            id, w = Below(q.xyz.astype('f8')[q.index[:-k]]).hit(x[own], z[own])
            dy[own] = np.where(id >= 0, (dy[q.index[id]]*w).sum(1), dy[own])
    G, gx, gz = S.soft.grid(c['box'], True)
    raw = q.raised(dy, tilt(q.ns, G.at(x, z, gx), G.at(x, z, gz)))
    return c['path'], OUT.save(file, raw), zlib.crc32(raw)


# ---- Plants
def carriers(path):
    """Rows of a group that was taken apart count as standing on the ground"""
    on = ROWS.of(path)
    return on if on is None else np.where(np.isin(on, APART), 0, on)


def plants(f):
    """Plants stand on the ground below their root; trees in a well go with it"""
    file = start(f['path'])
    p = Plants(file.raw)
    x, _, z = p.xyz.astype('f8').T
    dy = np.zeros(p.n)
    k = np.concatenate([np.empty(0, int)]+[m for t, m in by_tile(x, z) if beside(t)])
    id, _, _, d = last().below(x[k], z[k])
    dy[k] = np.where(id >= 0, d, S.smooth(x[k], z[k]))
    on = carriers(f['path'])
    if on is not None:
        dy = np.where(on > 1, TABLE[np.where(on < 65535, on, 0)], dy)
    for g, rows in f.get('with', []):
        dy[rows] = TABLE[g]
    dy[np.abs(dy) < 2e-4] = 0
    OUT.save(file, p.raised(dy) if dy.any() else file.raw)
    return int((dy != 0).sum())


def beds(f):
    file = start(f['path'])
    b = Beds(file.raw, f['x0'], f['z0'])
    x, _, z = b.xyz.T
    on, share = (np.load(THINGS/n)[f['path'].replace('/', '|')] for n in ('beds.npz', 'beds_share.npz'))
    dy, k = np.zeros(len(x)), np.flatnonzero(on == 0)
    dy[k] = last().below(x[k], z[k])[3]*share[k]
    given = carriers(f['path'])
    if given is None:
        given = on
    else:
        # The inventory knows better what they stand in; a tuft on a wall was found here
        k = np.flatnonzero((given < 2) & (on > 0))
        dy[k] = S.below(x[k], z[k])[3]*share[k]
    k = given > 1
    dy[k] = TABLE[np.where(given[k] < 65535, given[k], 0)]
    dy[np.abs(dy) < 1/1024] = 0
    OUT.save(file, b.raised(dy) if dy.any() else file.raw)
    return int((dy != 0).sum())
