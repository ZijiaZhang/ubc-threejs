"""Measures a run and says pass or fail against the limits of settings.json.

    python tools/ground25/check.py DIR [--area E] [--jobs N]     DIR: the folder of a run of run.py

--area looks at one area of a full run only and writes check-E.json.

Before = the start commit, after = the files of DIR. Accuracy is given against the raw survey of 2025
(on the level of the model) first, against the map's own target second. All other numbers compare with
the present state: nothing may get worse. DIR/work/check.json holds every number and the places."""
import argparse
import shapely
import time
from concurrent.futures import ProcessPoolExecutor
from common import *
import cache
if __name__ == '__main__' and len(sys.argv) > 1 and (Path(sys.argv[1])/'work'/'run.json').exists():
    # The versions of map and inventory this run was made with
    cache.pin(json.loads((Path(sys.argv[1])/'work'/'run.json').read_text())['pins'])
import build
import field
import rest
from cache import GROUND, Base, Shown, tile_box
from codec import Beds, Cell, Plants, StandIn, Tile
from scipy import ndimage as nd
from things import Rows, Things

KINDS = {'roads': (13, 14, 15), 'walks and plazas': (12, 16, 17), 'gravel paths': (6, 10), 'lawn and beds': (0, 2, 3, 4, 5, 7, 8)}
BINS = np.r_[np.arange(0, 1, .001), np.inf]
LIMIT = SET['limits']


def begin(folder, box, noisy, doors, name='final.npy', waits=()):
    global S, OUT, BOX, MAPS, FAR, THINGS_, DOORS_, STEPS, ROWS, WAITS
    WAITS = [shapely.Polygon(p) for p in waits]
    build.LOUD = noisy
    build.S = S = build.Sampler(folder/'work', 4)
    S.move = np.load(folder/'work'/name, mmap_mode='r')
    OUT, BOX, DOORS_ = Out(folder), box or [-1e5, -1e5, 1e5, 1e5], doors
    meta = json.loads((MAP/'grid.json').read_text(encoding='utf8'))
    MAPS = SimpleNamespace(target=field.map_raster('target', meta, np.nan), reason=field.map_raster('reason', meta), survey=field.Survey())
    FAR = None
    THINGS_, ROWS = Things(), Rows()
    f = np.load(folder/'work'/'foot.npy', mmap_mode='r')
    f = f[np.isin(f['g'], [g['id'] for g in THINGS_.groups if g['follow'] in ('set', 'building')])]
    STEPS = np.sort(np.r_[f['i'].astype('i8')*2**20+f['j'], 2**60])


def groups(m, step):
    """Connected places of a mask: (label, number, m2)"""
    lab, n = nd.label(m, np.ones((3, 3)))
    return lab, n, nd.sum(m, lab, np.arange(1, n+1))*step**2 if n else np.empty(0)


# ---- One tile of the ground
def tile(t):
    out, places = {}, []
    x0, z0, x1, z1 = tile_box(t)
    b, pad, n = .25, 8, round(TILE/.25)
    X, Z = np.meshgrid(x0-pad*b+(np.arange(n+2*pad)+.5)*b, z0-pad*b+(np.arange(n+2*pad)+.5)*b)
    id, _, y, d = S.below(X.ravel(), Z.ravel())
    id, y, d = id.reshape(X.shape), y.reshape(X.shape), d.reshape(X.shape)
    kind = np.where(id >= 0, S.shown.k[np.maximum(id, 0)], 255)
    c = slice(pad, -pad), slice(pad, -pad)
    mine = (X >= BOX[0]) & (X < BOX[2]) & (Z >= BOX[1]) & (Z < BOX[3])
    core = np.zeros(X.shape, bool)
    core[c] = mine[c]
    base = Base().window(x0-pad*b, z0-pad*b, *X.shape[::-1])
    there = np.isfinite(y)

    # Accuracy, every 0.5 m
    s = slice(pad, -pad, 2), slice(pad, -pad, 2)
    if core[s].any():
        q = X[s].ravel(), Z[s].ravel()
        w = (round(x0/.5), round(z0/.5), TILE*2, TILE*2)
        target = MAPS.target.window(x0, z0, TILE*2, TILE*2, .5)
        survey = MAPS.survey.window(x0, z0, TILE*2, TILE*2, .5)
        why = MAPS.reason.cells(x0, z0, TILE*2, TILE*2, .5)
        # Heights at the middle of the cells of the map
        P = np.meshgrid(x0+np.arange(.25, TILE, .5), z0+np.arange(.25, TILE, .5))
        i2, _, y2, d2 = (e.reshape(P[0].shape) if e.ndim == 1 else e for e in S.below(P[0].ravel(), P[1].ravel()))
        k2 = np.where(i2 >= 0, S.shown.k[np.maximum(i2, 0)], 255)
        ok = core[s] & (i2 >= 0) & ~base['inside'][s]
        out['reasons'] = np.bincount(why[ok].astype(int), minlength=32)*.25
        ok &= why != 14
        for p in WAITS:
            if p.intersects(shapely.box(x0, z0, x1, z1)):
                ok &= ~shapely.contains_xy(p, *P)
        for name, kinds in list(KINDS.items())+[('all', None)]:
            m = ok & (np.isin(k2, kinds) if kinds else True)
            row = []
            for level in (survey, target):
                v = m & np.isfinite(level)
                row += [np.histogram(np.abs(y2-level)[v], BINS)[0], np.histogram(np.abs(y2+d2-level)[v], BINS)[0]]
            out[name] = np.array(row)

    # Slopes over 0.5 m, before and after
    def slope(h):
        g = np.zeros(h.shape)
        g[1:-1, 1:-1] = np.hypot(h[1:-1, 2:]-h[1:-1, :-2], h[2:, 1:-1]-h[:-2, 1:-1])/2/b
        return np.nan_to_num(g)
    was, now = slope(y), slope(y+d)
    # What the survey itself has there, over 1 m
    h = nd.gaussian_filter(np.nan_to_num(MAPS.survey.window(x0-pad*b, z0-pad*b, *X.shape[::-1])), 1.5)
    real = np.zeros(X.shape)
    real[2:-2, 2:-2] = np.hypot(h[2:-2, 4:]-h[2:-2, :-4], h[4:, 2:-2]-h[:-4, 2:-2])/4/b
    wall = nd.binary_dilation(base['inside'], iterations=2)
    hard = np.isin(kind, field.HARD)
    # Paving that is a bank or the face of a step today already is not walked on
    steep = hard & (now > LIMIT['steep']['from']) & (now-was > LIMIT['steep']['more']) & (was < LIMIT['steep']['walked'])
    ramp = (now < LIMIT['steep']['ramp']) & (nd.median_filter(real, 5) > now-.04)          # 2025 has a ramp there that one can walk
    for name, m, least in (('steep paving', steep & ~ramp, .5), ('ramp as in 2025', steep & ramp, 1.),
                           ('new bank', ~hard & (now > LIMIT['bank']['from']) & (now-was > LIMIT['bank']['more']), 1.)):
        lab, k, size = groups(m & there & core & ~wall, b)
        for g in np.flatnonzero(size >= least)+1:
            j, i = np.nonzero(lab == g)
            e = np.argmax(now[j, i]-was[j, i])
            places.append(dict(what=name, x=X[j[e], i[e]], z=Z[j[e], i[e]], much=float(size[g-1]), text=f'{size[g-1]:.1f} m2, slope {was[j, i][e]:.2f} -> {now[j, i][e]:.2f} (survey {np.median(real[j, i]):.2f}), change {d[j, i].min():+.2f}..{d[j, i].max():+.2f}'))
    # Beside the edge to the next tile of the field: no step in the change
    out['seam'] = 0.
    if there[c].any():
        e, a = np.arange(0, TILE, .1), S.field.grid([x0-1, z0-1, x1+1, z1+1])
        for at in (lambda r: (np.full(len(e), x0+r), z0+e), lambda r: (x0+e, np.full(len(e), z0+r))):
            h = [a.at(*at(r)) for r in (-.03, -.01, .01, .03)]
            out['seam'] = max(out['seam'], float((np.abs(h[2]-h[1])-np.maximum(np.abs(h[1]-h[0]), np.abs(h[3]-h[2]))).max()))

    # Stand-in ground: not above the ground where it was not
    global FAR
    if FAR is None:
        FAR = {p: (StandIn(start(p).raw), StandIn(OUT.read(p).raw)) for p in ('ground/cells/base.bin', 'shore/ground/base.bin')}
    for p, (a, e) in FAR.items():
        i, j = int((x0-a.x[0])//8), int((z0-a.z[0])//8)
        if i < 0 or j < 0 or i+TILE//8 >= a.w or j+TILE//8 >= a.h:
            continue
        g = (np.arange(4*TILE)+.5)*b/8
        U, V = np.meshgrid(g, g)
        i_, j_ = np.floor(U).astype(int), np.floor(V).astype(int)
        h = [rest.stand_in(q.corners, q.centres, i+i_, j+j_, U % 1, V % 1)-f[c] for q, f in ((a, y), (e, y+d))]
        over = np.where(there[c] & mine[c], h[1]-np.maximum(h[0], .38), 0)
        out['stand-in '+p.split('/')[0]] = (float(np.nanmax(over)), float((over > .02).sum()*b*b))

    # Feet of walls that come out of the ground
    v = WALLS()
    v = v[(v[:, 0] >= max(x0, BOX[0])) & (v[:, 0] < min(x1, BOX[2])) & (v[:, 1] >= max(z0, BOX[1])) & (v[:, 1] < min(z1, BOX[3]))]
    out['walls'] = len(v)
    if len(v):
        # Beside the wall the ground is seen on one side only: take the change of the nearest ground within 0.3 m
        i3, _, _, e = S.below(v[:, 0], v[:, 1])
        free = np.where(i3 >= 0, v[:, 2]+e, 1)
        bad = np.flatnonzero((free < -.005) & (e < -.01) & (v[:, 2] > -.005))
        for k in clusters(v[bad, :2], 1.5):
            k = bad[k]
            m = k[np.argmin(free[k])]
            places.append(dict(what='wall foot', x=v[m, 0], z=v[m, 1], much=float(-free[m]), text=f'{len(k)*.25:.0f} m of wall end up to {-free[m]:.2f} m above the ground'))
        out['free walls'] = len(bad)

    # Doors
    for r in DOORS_:
        if not (max(x0, BOX[0]) <= r['x'] < min(x1, BOX[2]) and max(z0, BOX[1]) <= r['z'] < min(z1, BOX[3])):
            continue
        p, q = np.meshgrid(np.linspace(-.6, .6, 7), np.linspace(.1, 1, 10))
        p, q = (r['x']+q*r['out_x']-p*r['out_z']).ravel(), (r['z']+q*r['out_z']+p*r['out_x']).ravel()
        i4, _, h, e = S.below(p, q)
        out['doors'] = out.get('doors', 0)+1
        # Where a doorstep or a set lies on the ground, that is what one walks on
        key = np.floor(p*10).astype('i8')*2**20+np.floor(q*10).astype('i8')
        m = (i4 >= 0) & ~(STEPS[np.minimum(np.searchsorted(STEPS, key), len(STEPS)-1)] == key)
        if not m.any():
            continue
        h, e = h[m], e[m]
        a, sill = r['action'], r['threshold']
        most = float(e[np.argmax(np.abs(e))])
        text = f"door {r['id']} {r['building']} ({a}): change {e.min():+.3f}..{e.max():+.3f}"
        if sill is not None:
            text += f', ground minus sill {np.median(h)-sill:+.2f} -> {np.median(h+e)-sill:+.2f}'
        if abs(most) > .02:
            out['doors moved'] = out.get('doors moved', 0)+1
        if a == 'stay':
            if abs(most) > LIMIT['door stays']:
                places.append(dict(what='door', x=r['x'], z=r['z'], much=abs(most), text=text))
        elif isinstance(a, float):
            off = float(np.percentile(np.abs(h+e-a), 80))
            if off > LIMIT['door level']:
                places.append(dict(what='door level' if r['own'] else 'door level of doors.json not met', x=r['x'], z=r['z'], much=off, text=text+f', wanted {a}'))
        if a != 'stay' and sill is not None:
            before, after = (abs(float(np.median(v))-sill) for v in (h, h+e))
            if after > max(before, .05)+.03:
                places.append(dict(what='door sill', x=r['x'], z=r['z'], much=after-before, text=text))
    return t, out, places


def WALLS():
    global _walls
    if '_walls' not in globals():
        _walls = np.load(GROUND/'walls.npy')
    return _walls


def clusters(p, far):
    """Points closer than far belong together: lists of numbers"""
    if not len(p):
        return []
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    q = cKDTree(p).query_pairs(far, output_type='ndarray')
    _, lab = connected_components(csr_matrix((np.ones(len(q)), (q[:, 0], q[:, 1])), (len(p), len(p))), False)
    o = np.argsort(lab, kind='stable')
    return np.split(o, np.flatnonzero(np.diff(lab[o]))+1)


# ---- One file of paving and things
def prop(job):
    path, whole = job
    file, new = start(path), OUT.read(path)
    t = Tile(file.raw)
    out, places = dict(path=path, thin=np.zeros(6), pairs=np.zeros(4, int)), []
    d = np.zeros(t.n)
    if new.bytes is not file.bytes:
        u = Tile(new.raw)
        same = np.array_equal(t.index, u.index) and np.array_equal(t.steps[:, [0, 2]], u.steps[:, [0, 2]]) and np.array_equal(t.rgba, u.rgba)
        out['same'] = bool(same)
        d = u.xyz[:, 1]-t.xyz[:, 1]
    x, z = t.xyz[:, 0], t.xyz[:, 2]
    if x.max() < BOX[0] or x.min() >= BOX[2] or z.max() < BOX[1] or z.min() >= BOX[3]:
        return out, places
    q = build.thin(t, .1)
    if q is not None:
        i, P, F, N, I, V, old, A = q
        m = (P[:, 0] >= BOX[0]) & (P[:, 0] < BOX[2]) & (P[:, 2] >= BOX[1]) & (P[:, 2] < BOX[3])
        after = old+(d[t.index[i[F]]]*N).sum(1)-(S.move[S.shown.i[I]]*V).sum(1)
        lost = m & (old > .001) & (after < 0)
        high = m & (after > .05) & (after > old+.02)
        out['thin'] = np.array([A[m].sum(), A[m & (old < 0)].sum(), A[m & (after < 0)].sum(), A[lost].sum(), A[m & (old > .05)].sum(), A[m & (after > .05)].sum()])
        for what, bad, v in (('buried paving', lost, -after), ('paving in the air', high, after)):
            k = np.flatnonzero(bad)
            for c in clusters(P[k][:, [0, 2]], .6) if len(k) < 40000 else [np.arange(len(k))]:
                c = k[c]
                e = c[np.argmax(v[c])]
                if A[c].sum() > .02:
                    places.append(dict(what=what, x=P[e, 0], z=P[e, 2], much=float(A[c].sum()), text=f'{A[c].sum():.2f} m2, up to {v[e]*100:.1f} cm'))
    if whole or np.ptp(d) > .005:
        g, p, _ = THINGS_.of(path)
        i, j = touching(t, p, d, whole)
        m = (x[i] >= BOX[0]) & (x[i] < BOX[2]) & (z[i] >= BOX[1]) & (z[i] < BOX[3])
        i, j = i[m], j[m]
        if len(i):
            e = np.abs(d[i]-d[j])
            lo, hi = np.minimum(p[i], p[j]), np.maximum(p[i], p[j])
            o = np.lexsort((-e, hi, lo))
            o = o[np.r_[True, (np.diff(lo[o]) != 0) | (np.diff(hi[o]) != 0)]]
            i, j, e = i[o], j[o], e[o]
            leaves = (g[i] == 0) & (g[j] == 0)              # hedges and leaves give way without a gap one could see
            out['leaves'] = int((leaves & (e > .02)).sum())
            i, j, e = i[~leaves], j[~leaves], e[~leaves]
            out['pairs'] = np.array([len(e), (e > .005).sum(), (e > .01).sum(), (e > .02).sum()])
            k = np.flatnonzero(e > .02)
            for c in clusters(np.c_[x[i[k]], z[i[k]]], 1.):
                c = k[c]
                b = c[np.argmax(e[c])]
                places.append(dict(what='torn pieces', x=x[i[b]], z=z[i[b]], much=float(e[b]), text=f'{len(c)} pairs of pieces of groups {g[i[b]]} and {g[j[b]]} up to {e[b]*100:.1f} cm apart at height {t.xyz[i[b], 1]:.1f}, {path}'))
    return out, places


def touching(t, p, d, whole):
    """Corners of two pieces closer than 4 mm. Unless whole: only where neighbours can differ by more than 5 mm in their move"""
    from scipy.spatial import cKDTree
    key = np.unique(np.c_[p, t.steps], axis=0, return_index=True)[1] if whole else np.arange(t.n)
    if not whole:
        near = np.zeros(t.n, bool)
        for a in (0, 82):
            for b in (0, 82):                # squares of 164 steps = 2 cm, shifted by half
                c = ((t.steps[:, 0]+a)//164).astype('i8')*2**31+(t.steps[:, 2]+b)//164
                _, i = np.unique(c, return_inverse=True)
                i = i.ravel()
                low, top = np.full(i.max()+1, np.inf), np.full(i.max()+1, -np.inf)
                np.minimum.at(low, i, d); np.maximum.at(top, i, d)
                near |= (top-low > .005)[i]
        key = np.flatnonzero(near)
        if len(key):
            key = key[np.unique(np.c_[p[key], t.steps[key]], axis=0, return_index=True)[1]]
    if len(key) < 2:
        return key[:0], key[:0]
    q = cKDTree(t.xyz[key]).query_pairs(.004, output_type='ndarray')
    i, j = key[q[:, 0]], key[q[:, 1]]
    m = p[i] != p[j]
    return i[m], j[m]


# ---- Plants
def plant(f):
    file, new = start(f['path']), OUT.read(f['path'])
    if new.bytes is file.bytes:
        return 0, 0, True, []
    if f['path'].startswith('beds/'):
        a, b = Beds(file.raw, f['x0'], f['z0']), Beds(new.raw, f['x0'], f['z0'])
        k = [0, 1, 3, 4, 5, 6, 7]
        return int((a.xyz[:, 1] != b.xyz[:, 1]).sum()), 0, np.array_equal(a.rows[:, k], b.rows[:, k]), []
    a, b = Plants(file.raw), Plants(new.raw)
    x, _, z = a.xyz.astype('f8').T
    e = b.xyz[:, 1].astype('f8')-a.xyz[:, 1]
    k = np.flatnonzero((x >= BOX[0]) & (x < BOX[2]) & (z >= BOX[1]) & (z < BOX[3]))
    id, _, _, d = S.below(x[k], z[k])
    off = np.where(id >= 0, e[k]-d, 0)
    on = ROWS.of(f['path'])                   # what stands on a thing goes with it
    if on is not None:
        off[on[k] > 1] = 0
    k_ = np.flatnonzero(np.abs(off) > LIMIT['plant'])
    places = [dict(what='plant', x=x[k[i]], z=z[k[i]], much=float(abs(off[i])), text=f"{f['name']}: root {off[i]:+.2f} m off the ground compared with today") for i in k_]
    same = np.array_equal(a.xyz[:, [0, 2]], b.xyz[:, [0, 2]]) and np.array_equal(a.id, b.id) and np.array_equal(a.axes, b.axes)
    return int((e != 0).sum()), len(k_), same, places


# ---- The files of the ground and the ground as the page shows it
def cells(folder, run, name='final.npy'):
    """Moves of all corners from the files of the run; writes work/final.npy"""
    L = {c['path']: c for c in json.loads((GROUND/'cells.json').read_text())}
    own3, own = np.load(GROUND/'own3.npy'), np.load(GROUND/'own.npy', mmap_mode='r')
    out, move, high = Out(folder), np.zeros(len(own3)), np.zeros(len(own3), 'f4')
    same, paint = True, np.zeros(len(own3), bool)
    for path in run['cells']:
        c, file, new = L[path], start(path), out.read(path)
        a = Cell(file.raw)
        s = slice(c['c'], c['c']+c['n'])
        high[s] = a.xyz[:, 1]
        if a.paint:                       # its corners lie within triangles of the road
            k = a.paint//3
            paint[c['c']+np.setdiff1d(np.unique(a.index[-k:]), np.unique(a.index[:-k]))] = True
        if new.bytes is file.bytes:
            continue
        b = Cell(new.raw)
        same &= np.array_equal(a.index, b.index) and np.array_equal(a.bits[:, [0, 2]], b.bits[:, [0, 2]]) and np.array_equal(a.kind, b.kind) and np.array_equal(a.verge, b.verge) and a.paint == b.paint
        move[s] = b.xyz[:, 1].astype('f8')-a.xyz[:, 1]
        high[s] = b.xyz[:, 1]
    # Corners on one place with one height stay together. Only cells of the run count: the others did not change
    use = np.concatenate([np.arange(L[p]['c'], L[p]['c']+L[p]['n']) for p in run['cells']]) if run['cells'] else np.empty(0, int)
    use = use[~paint[use]]
    o = use[np.argsort(own3[use], kind='stable')]
    pair = own3[o][1:] == own3[o][:-1]
    gap = np.abs(high[o][1:].astype('f8')-high[o][:-1])[pair]
    P = np.load(GROUND/'place.npy', mmap_mode='r')
    m = move != 0
    p = P[own[m]]
    r = run['region']
    beyond = int(((p[:, 0] < r[0]) | (p[:, 0] > r[2]) | (p[:, 1] < r[1]) | (p[:, 1] > r[3])).sum())
    q = json.loads((GROUND/'rim.json').read_text())
    rim = Raster(GROUND/'rim.npy', q['corner'], q['step'], 0.)
    j, i = np.floor((p[:, 1]-q['corner'][1])/q['step']).astype(int), np.floor((p[:, 0]-q['corner'][0])/q['step']).astype(int)
    edge = int((rim.a[np.clip(j, 0, rim.a.shape[0]-1), np.clip(i, 0, rim.a.shape[1]-1)] <= .5).sum())
    still = int(np.load(GROUND/'still.npy')[own[m]].sum())
    shown = build.moved(move)
    np.save(folder/'work'/name, shown)
    return dict(corners=int(sum(L[p]['n'] for p in run['cells'])), same=bool(same), shared=int(pair.sum()), gaps=int((gap > 0).sum()), widest=float(gap.max(initial=0)), beyond=beyond, edge=edge, still=still), shown


def as_shown(folder, run, shown, after='after'):
    """The page's own code on the new files: the shown corners have to be where the check takes them to be"""
    if not run['cells']:
        return 0., 0, 0.
    L = {c['path']: c for c in json.loads((GROUND/'cells.json').read_text())}
    have = [p for p in run['cells'] if (folder/'public'/p).exists()]
    work = folder/'work'
    (work/f'{after}.json.list').write_text(json.dumps([dict(path=p, name=L[p]['name'], box=L[p]['box']) for p in have]))
    subprocess.run(['node', str(HERE/'shown.mjs'), str(work/after), str(work/f'{after}.json.list'), str(folder/'public')], check=True)
    v, i = np.fromfile(work/f'{after}.v', '<f4').reshape(-1, 3), np.load(GROUND/'shown_v.npy', mmap_mode='r')
    T = np.load(GROUND/'shown_i.npy', mmap_mode='r')
    rows, at, most, other, off, n = json.loads((work/f'{after}.json').read_text()), 0, 0., 0, 0, 0
    for p, r in zip(have, rows):
        c = L[p]
        assert r['name'] == c['name']
        if r['nv'] != c['nv'] or r['m'] != c['m']:
            other += 1                    # an edge was cut otherwise
        else:
            a, k = i[c['v']:c['v']+c['nv']], np.unique(np.asarray(T[c['t']:c['t']+c['m']]))-c['v']        # corners in use
            e = np.abs(v[at:at+r['nv'], 1].astype('f8')-a[:, 1]-shown[c['v']:c['v']+c['nv']])[k]
            most, off, n = max(most, float(e.max())), off+int((e > .003).sum()), n+len(e)
        at += r['nv']
    for q in ('v', 'i', 'k', 's', 'json', 'json.list'):
        (work/f'{after}.{q}').unlink()
    return most, other, 100*off/max(n, 1)


def main(folder, jobs=3, whole=False, area=None):
    folder = Path(folder).resolve()
    run = json.loads((folder/'work'/'run.json').read_text())
    G = json.loads((folder/'work'/'groups.json').read_text())
    box, noisy = AREAS[area] if area else run['box'], {tuple(t) for t in run['tiles']}
    result, final, after = ('check-'+area+'.json', f'final-{area}.npy', f'after-{area}') if area else ('check.json', 'final.npy', 'after')
    B = box or [-1e5, -1e5, 1e5, 1e5]
    doors = json.loads((folder/'work'/'doors.json').read_text())
    t0 = time.time()
    ground, shown = cells(folder, run, final)
    most, other, off = as_shown(folder, run, shown, after)
    f = np.load(GROUND/'floors.npy', mmap_mode='r')
    e = np.array(f['old'], 'f8')
    e -= (shown[Shown().i[f['t']]]*f['w']).sum(1)
    build.LOUD = noisy
    e = np.where(build.indoors(f['x'], f['z']), np.minimum(e, .05), e)           # seen from outdoors only
    mine = (f['x'] >= B[0]) & (f['x'] < B[2]) & (f['z'] >= B[1]) & (f['z'] < B[3])
    places = []
    for what, bad, v in (('soil on a floor', mine & (f['old'] > .001) & (e < 0), -e), ('floor above the ground', mine & (e > np.maximum(f['old'], 0)+.1), e-f['old'])):
        k = np.flatnonzero(bad)
        for c in clusters(np.c_[f['x'][k], f['z'][k]], 1.):
            c = k[c]
            b = c[np.argmax(v[c])]
            if len(c) > 1:
                places.append(dict(what=what, x=float(f['x'][b]), z=float(f['z'][b]), much=float(v[b]), text=f'{len(c)} points, {v[b]*100:.0f} cm'))
    tiles = [tuple(t) for t in json.loads((GROUND/'tiles.json').read_text())]
    tiles = [t for t in tiles if hits(tile_box(t), B)]
    L = lists()
    tier = {f['path']: f['box'] for f in L['props']}
    go = [p for p in run['props'] if hits(tier[p], B)]
    with ProcessPoolExecutor(jobs, initializer=begin, initargs=(folder, box, noisy, doors, final, run.get('waits', []))) as pool:
        # Tiles without a change still count for the accuracy
        T = pool.map(tile, sorted(tiles), chunksize=2)
        A = pool.map(prop, [(p, whole) for p in go], chunksize=max(1, min(6, len(go)//jobs//8)))
        Q = pool.map(plant, [f for f in L['plants']+L['beds'] if hits(f['box'], B) and (folder/'public'/f['path']).exists()])
        T, A, Q = list(T), list(A), list(Q)
    (folder/'work'/final).unlink()
    for r in (T, A, Q):
        for q in r:
            places += q[-1]
    thin, pairs = sum((a['thin'] for a, _ in A), np.zeros(6)), sum((a['pairs'] for a, _ in A), np.zeros(4, int))
    get = lambda k: [o[k] for _, o, _ in T if k in o]
    R = dict(area=area or run['area'], ground=ground, thin=thin.tolist(), pairs=pairs.tolist(), needs=len(run['needs']), accuracy={})
    print(f"{'area '+R['area'] if R['area'] else 'whole campus'}: {ground['corners']} corners of the ground, {len(go)} files of paving and things, {len(tiles)} tiles")
    print('off the raw survey of 2025 by more than 10 cm, outside buildings (median); in brackets off the target of the map'+(' (far places and the rim not counted)' if run.get('waits') else ''))
    for name in list(KINDS)+['all']:
        h = sum(get(name), np.zeros((4, len(BINS)-1), int))
        if not h[0].sum():
            continue
        far = [100*q[100:].sum()/max(q.sum(), 1) for q in h]
        mid = [100*BINS[np.searchsorted(np.cumsum(q), q.sum()/2)] for q in h]
        R['accuracy'][name] = dict(m2=float(h[0].sum()/4), survey_over10=far[:2], survey_median_cm=mid[:2], target_over10=far[2:], target_median_cm=mid[2:])
        print(f"  {name:17s}{h[0].sum()/4:9.0f} m2  {far[0]:5.2f} -> {far[1]:5.2f} %  ({mid[0]:.1f} -> {mid[1]:.1f} cm)   [{far[2]:5.2f} -> {far[3]:5.2f} %  ({mid[2]:.1f} -> {mid[3]:.1f} cm)]")
    why = sum(get('reasons'), np.zeros(32))
    names = json.loads((MAP/'grid.json').read_text(encoding='utf8')).get('reasons', {})
    names = names if isinstance(names, dict) else dict(enumerate(names))
    R['reasons_m2'] = {str(k): float(v) for k, v in enumerate(why) if v}
    print('  the map by reason, m2:', ', '.join(f"{k} {str(names.get(str(k), names.get(k, '')))[:28]} {v:.0f}" for k, v in enumerate(why) if v))
    uneven = [r for r in G['uneven'] if max(-r[3], r[4]) > LIMIT['uneven']]
    groups = {}
    if uneven:
        full_groups = json.loads((THINGS/'things.json').read_text(encoding='utf8'))['groups']
        for g, follow, v, low, top in uneven:
            q = full_groups[g] if g < len(full_groups) else None
            b = q['box'] if q else None
            if b and hits(b, B):
                places.append(dict(what='uneven foot', x=(b[0]+b[2])/2, z=(b[1]+b[3])/2, much=max(-low, top), text=f"group {g} {q['group'] or q['objects'][0]} ({follow}) moves {v:+.3f}, the ground below it {v+low:+.3f}..{v+top:+.3f}"))
    # name, value, limit, unit
    count = lambda what: [p for p in places if p['what'] == what]
    total = lambda what: sum(p['much'] for p in count(what))
    scale = max(thin[0], 1)
    rows = [
        ('corner count, order, plan, colours unchanged', 0 if ground['same'] and all(a.get('same', True) for a, _ in A) and all(q[2] for q in Q) else 1, 0, 'broken'),
        ('corners shared by cells that no longer meet', ground['gaps'], 0, f"of {ground['shared']}"),
        ('corners moved at the beaches or the rim', ground['still']+ground['edge'], 0, ''),
        ('page and check differ by 3 mm or more in the shown ground', round(off, 4), LIMIT['shown_percent'], f'% of corners (most {most*1000:.0f} mm; {other} cells cut otherwise)'),
        ('step in the change between two tiles', round(max(get('seam'), default=0)*1000, 1), LIMIT['seam_mm'], 'mm'),
        ('paving newly buried', round(100*thin[3]/scale, 4), LIMIT['buried_percent'], f'% of {thin[0]:.0f} m2 (all buried {100*thin[1]/scale:.2f} -> {100*thin[2]/scale:.2f} %)'),
        ('paving newly more than 5 cm above the ground', round(100*total('paving in the air')/scale, 3), LIMIT['high_percent'], f'% (all {100*thin[4]/scale:.2f} -> {100*thin[5]/scale:.2f} %)'),
        ('touching pieces torn apart by more than 2 cm', int(pairs[3]), int(np.ceil(LIMIT['torn_per_file']*len(A))), f'pairs (over 1 cm {pairs[2]}, 5 mm {pairs[1]}; leaves not counted: {sum(a.get("leaves", 0) for a, _ in A)}'+(f', of {pairs[0]} pairs)' if whole else ')')),
        ('new steep paving, not a ramp of 2025', round(total('steep paving'), 1), round(LIMIT['steep']['m2_per_ha']*R['accuracy'].get('all', dict(m2=0))['m2']/1e4, 1), 'm2'),
        ('new banks', round(total('new bank'), 1), round(LIMIT['bank']['m2_per_ha']*R['accuracy'].get('all', dict(m2=0))['m2']/1e4, 1), 'm2'),
        ('feet of walls that come out', sum(get('free walls')), int(LIMIT['walls_share']*sum(get('walls'))), f"of {sum(get('walls'))} places"),
        ('soil on floors', len(count('soil on a floor')), 0, 'places'),
        ('floors newly 10 cm more above the ground', len(count('floor above the ground')), LIMIT['floors_above'], 'places'),
        ('doors that should stay and moved', len(count('door')), 0, f"of {sum(get('doors'))} ({sum(get('doors moved'))} changed by more than 2 cm)"),
        ('doors off the level decided for them', len(count('door level')), 0, ''),
        ('doors further from their sill', len(count('door sill')), 0, ''),
        ('things on uneven ground', len(count('uneven foot')), LIMIT['uneven_count'], f"groups ({LIMIT['uneven']*100:.0f} cm or more)"),
        ('plants off the ground', len(count('plant')), LIMIT['plants'], f'of {sum(q[0] for q in Q)} moved'),
        ('stand-in ground newly through the ground', round(sum(v[1] for k in ('stand-in ground', 'stand-in shore') for v in get(k)), 1), LIMIT['stand_in_m2'], f"m2 (most {max((v[0] for k in ('stand-in ground', 'stand-in shore') for v in get(k)), default=0):.2f} m)"),
    ]
    R['rows'] = [dict(name=n, value=v, limit=m, unit=u, good=bool(v <= m)) for n, v, m, u in rows]
    R['pass'] = all(r['good'] for r in R['rows'])
    for r in R['rows']:
        print(f"  {'pass' if r['good'] else 'FAIL'}  {r['name']}: {r['value']} {r['unit']} (limit {r['limit']})")
    order = [r[0] for r in rows]
    places.sort(key=lambda p: (p['what'], -p['much'], p['x'], p['z']))
    R['places'] = [dict(p, x=round(float(p['x']), 1), z=round(float(p['z']), 1), much=round(float(p['much']), 3)) for p in places]
    (folder/'work'/result).write_text(json.dumps(R, indent=1))
    for what in sorted({p['what'] for p in R['places']}):
        L_ = [p for p in R['places'] if p['what'] == what]
        print(f'  {what}: {len(L_)} places, the largest')
        for p in L_[:SET['show']]:
            print(f"      x {p['x']} z {p['z']}  {p['text']}")
    print(f"{'PASS' if R['pass'] else 'FAIL'}  ({time.time()-t0:.0f} s, all places in {folder/'work'/result})")
    return R['pass']


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('folder')
    a.add_argument('--area', choices=list(AREAS))
    a.add_argument('--jobs', type=int, default=3)
    a.add_argument('--all-pairs', action='store_true', help='count all touching pairs, not only those that may differ (slow)')
    a = a.parse_args()
    raise SystemExit(0 if main(a.folder, a.jobs, a.all_pairs, a.area) else 1)
