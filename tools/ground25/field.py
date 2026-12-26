"""The change of the ground: one field for the whole campus, made in tiles.

Every tile of 128 m is worked out with 36 m around it and stored with a skirt of 4 m.
Read together (class Field) neighbours are blended over that skirt, so the field has no
edges, and a tile is the same whether one area or the whole campus is made.

What must not move, or only as one piece, asks for one value under its foot; the map is
led over to it on the way there. Values between two such places are mixed by distance, so
nothing jumps. Last, no ground may come up through a floor or go below the foot of a wall."""
import hashlib
from common import *
from cache import GROUND, Base, Shown, tile_box
from scipy import ndimage as nd
import decisions

N, HALO, SKIRT = (round(SET[k]/STEP) for k in ('tile', 'halo', 'skirt'))


def smear(raw):
    """Pad of a window that smoothing needs: 9 cells"""
    s = SET['smooth']/STEP
    return nd.gaussian_filter(raw, s, truncate=3) if s else raw


PAD = 9


def reach(kind, off):
    r = SET['reach'][kind]
    return np.clip(r['base']+off/r['per'], r['low'], r['high'])


def spread_down(a, slope=.12):
    """Every value goes on around it, lower by the slope: the highest of all cones.
    Shifts of 1, 2, 4 .. 32 cells in the eight directions make up every distance."""
    a = a.copy()
    h, w = a.shape
    for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        for k in (1, 2, 4, 8, 16, 32):
            j, i = dj*k, di*k
            if abs(j) >= h or abs(i) >= w:   # a window narrower than the shift
                break
            to = slice(max(j, 0), h+min(j, 0)), slice(max(i, 0), w+min(i, 0))
            of = slice(max(-j, 0), h+min(-j, 0)), slice(max(-i, 0), w+min(-i, 0))
            a[to] = np.maximum(a[to], a[of]-slope*STEP*k*np.hypot(dj, di))
    return a


HARD = (10, 12, 13, 14, 15, 16, 17)    # kinds of ground that are paved or packed


def beside_banks(F, raw, y0, kind, survey, slab, use):
    """A bank or wall that stands in a bed between two paved levels. A plain blur of the
    change drags the pavement up or down with it, and the map leaves such edges out.
    There the pavement takes the plane through the survey of the pavement within 2 m
    (seen without crossing a bed), and the bed alone carries the slope.
    survey: level of 2025; slab: height of paving on the ground; use: where it may be trusted"""
    hard = np.isin(kind, HARD)
    level = nd.gaussian_filter(np.nan_to_num(survey), 1)
    fall = np.hypot(*np.gradient(level, STEP))
    steep = nd.binary_opening((fall > .36) & ~hard & use, iterations=1)
    steep = nd.binary_propagation(steep, mask=(fall > .25) & ~hard & use)          # the same bank where it is lower
    # Only between two paved levels: at least half a metre apart, both seen within 2.5 m
    good = hard & use & np.isfinite(survey+y0) & (fall < .2)
    good = nd.binary_opening(good, iterations=1)
    round_ = np.hypot(*np.mgrid[-10:11, -10:11]) <= 10
    apart = nd.maximum_filter(np.where(good, level, -np.inf), footprint=round_)-nd.minimum_filter(np.where(good, level, np.inf), footprint=round_)
    steep &= apart > .5
    lab, n = nd.label(steep)
    steep &= np.r_[0, nd.sum(steep, lab, np.arange(1, n+1))][lab] >= 1.5/STEP**2
    if not steep.any():
        return F, 0.
    near = nd.distance_transform_edt(~steep)*STEP
    w = smooth((3.5-near)/1.5)
    j, i = np.nonzero(hard & use & (w > 0) & np.isfinite(y0))
    off = np.array([(a, b) for a in range(-8, 9) for b in range(-8, 9) if a*a+b*b <= 64])
    h, k = raw.shape
    V, W = np.full((len(j), len(off)), np.nan), np.exp(-(off**2).sum(1)*STEP**2/2/.9**2)
    for n, (a, b) in enumerate(off):
        ok = np.ones(len(j), bool)
        for t in (.25, .5, .75, 1):
            y, x = j+int(round(a*t)), i+int(round(b*t))
            ok &= (y >= 0) & (x >= 0) & (y < h) & (x < k)
            ok[ok] = hard[y[ok], x[ok]]
        ok[ok] = good[j[ok]+a, i[ok]+b]
        V[ok, n] = survey[j[ok]+a, i[ok]+b]-slab[j[ok]+a, i[ok]+b]
    keep = np.isfinite(V).sum(1) >= 25
    j, i, V = j[keep], i[keep], V[keep]
    Q = np.c_[np.ones(len(off)), off*STEP]
    ok, V = np.isfinite(V), np.nan_to_num(V)
    p = np.zeros((len(j), 3))
    if len(j):
        p[:, 0] = np.nanmedian(np.where(ok, V, np.nan), 1)
    for wide in (.3, .15, .08, .06, .06):
        U = np.where(ok, np.exp(-((V-p@Q.T)/wide)**2/2)*W, 0)
        A = np.einsum('ps,sa,sb->pab', U, Q, Q)+np.diag([1e-6, .15, .15])
        p = np.linalg.solve(A, np.einsum('ps,sa,ps->pa', U, Q, V)[..., None])[..., 0]
        # Paving here is no steeper than 8 %: more comes from the foot of the bank
        p[:, 1:] *= np.minimum(1, .08/np.maximum(np.hypot(p[:, 1], p[:, 2]), 1e-9))[:, None]
        p[:, 0] = ((V-p[:, 1:]@Q[:, 1:].T)*U).sum(1)/np.maximum(U.sum(1), 1e-9)
    H, known = np.zeros(raw.shape), np.zeros(raw.shape)
    H[j, i], known[j, i] = p[:, 0]-y0[j, i], 1
    # The last strip of a pavement with too little of it in sight: the level next to it
    if len(j):
        d, (a, b) = nd.distance_transform_edt(known == 0, return_indices=True)
        m = hard & (known == 0) & (d*STEP < 3) & (w > 0) & np.isfinite(y0)
        H[m] = (H+y0)[a[m], b[m]]-y0[m]
        known[m] = 1
    # The bed: the survey, but no bush above the pavement on either side and the map
    around = np.zeros(raw.shape); around[j, i] = p[:, 0]
    top = nd.maximum_filter(np.where(known > 0, around, -np.inf), 21)
    low = nd.minimum_filter(np.where(known > 0, around, np.inf), 21)
    soft = np.where(~hard & np.isfinite(survey), 1., 0)
    S = nd.gaussian_filter(np.nan_to_num(survey)*soft, .3/STEP)/np.maximum(nd.gaussian_filter(soft, .3/STEP), 1e-6)
    there = np.nan_to_num(y0+F)
    S = np.where(np.isfinite(top) & np.isfinite(low), np.clip(S, np.minimum(low, there), np.maximum(top, there)), S)-np.nan_to_num(y0)
    # The first strip of the bed belongs to the edge of the pavement
    edge = nd.uniform_filter(known, 3)
    S = np.where(~hard & (edge > .01), nd.uniform_filter(H, 3)/np.maximum(edge, 1e-6), S)
    lost = (hard & (known == 0) & (w > 0)) | ~use | ~np.isfinite(y0+survey)
    T = np.where(known > 0, H, np.where(hard | lost, F, S))
    w = w*smooth(nd.distance_transform_edt(~lost)*STEP/1.5)          # no edge where the survey may not be trusted
    return F*(1-w)+T*w, steep.sum()*STEP**2


def carry_level(raw, y0, known, zone):
    """Beside a building that is newer than the old ground: the level of the new ground
    is carried on to it, not the change, because the present ground has another shape there"""
    from scipy.sparse import csr_matrix
    from scipy.sparse.linalg import spsolve
    out = raw.copy()
    free = zone & ~known & np.isfinite(y0)
    free[[0, -1]] = free[:, [0, -1]] = False
    j, i = np.nonzero(free)
    if not len(j):
        return out
    number = np.full(raw.shape, -1)
    number[j, i] = np.arange(len(j))
    level = raw+y0
    rows, cols, rhs, sides = [], [], np.zeros(len(j)), np.zeros(len(j))
    for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        y, x = j+a, i+b
        ok = np.isfinite(y0[y, x])
        f = ok & (number[y, x] >= 0)
        rows.append(np.flatnonzero(f)); cols.append(number[y[f], x[f]])
        g = ok & ~f
        rhs[g] += level[y[g], x[g]]
        sides += ok
    A = csr_matrix((-np.ones(sum(map(len, rows))), (np.concatenate(rows), np.concatenate(cols))), (len(j), len(j)))+csr_matrix((np.maximum(sides, 1), (np.arange(len(j)),)*2), (len(j), len(j)))
    out[j, i] = spsolve(A.tocsr(), rhs)-y0[j, i]
    return out


def typed_garden(X, Z):
    """Heights typed in src/sedgewick-grade.js win over the file: nothing to change there"""
    u, v = .88294759*(X-10.44009164)-.46947156*(Z+55.54872128), -.46947156*(X-10.44009164)-.88294759*(Z+55.54872128)
    return ((Z > 0) & (X > -43) & (X < -20) & (Z > 5) & (Z < 32) & (u > -78) & (u < -65.65) & (v > -57) & (v < -34) |
            (Z < 0) & (X > -75) & (X < -46) & (Z > -46) & (Z < -16) & (u > -83.9) & (u < -64.6) & (v > .75) & (v < 22.2))


def covers(polygon, X, Z):
    """Which cells of a window (centres X, Z) have their middle in the polygon"""
    import shapely
    out, b = np.zeros(X.shape, bool), bounds(polygon, STEP)
    i, j = np.searchsorted(X[0], (b[0], b[2])), np.searchsorted(Z[:, 0], (b[1], b[3]))
    s = slice(*j), slice(*i)
    if out[s].size:
        out[s] = shapely.contains_xy(shapely.Polygon(polygon), X[s], Z[s])
    return out


def bounds(p, around=0.):
    p = np.asarray(p, 'f8')
    return [p[:, 0].min()-around, p[:, 1].min()-around, p[:, 0].max()+around, p[:, 1].max()+around]


def map_raster(name, meta, outside=0.):
    return Raster(MAP/f'{name}.npy', meta['corner'], meta['step'], outside, meta.get('stored', {}).get(name))


class Survey:
    """The raw survey of 2025, only put on the level of the model: bushes, objects and wall edges are still in it"""

    def __init__(self):
        meta = json.loads((MAP/'grid.json').read_text(encoding='utf8'))
        g = json.loads((Path(LOCAL['survey'])/'grid.json').read_text())
        self.ground = Raster(Path(LOCAL['survey'])/'ground25.npy', (g['corner']['x'], g['corner']['z']), g['step'], outside=np.nan)
        self.lift = map_raster('lift', meta) if (MAP/'lift.npy').exists() else None
        self.offset = meta.get('level_offset_2025', 0.) if self.lift is None else 0.

    def window(self, x0, z0, nx, nz, step=STEP):
        s = self.ground.window(x0, z0, nx, nz, step)
        return s+(self.lift.window(x0, z0, nx, nz, step) if self.lift is not None else self.offset)


class Work:
    """Everything a tile needs, read once per process"""

    def __init__(self, D, doors, foot, notes, area=None):
        """foot: rows of cache FOOT, sorted by group; notes: {group: note} of the parts of split groups"""
        self.D, self.doors, self.area = D, doors, area
        meta = json.loads((MAP/'grid.json').read_text(encoding='utf8'))
        self.change, self.target, self.slab = (map_raster(n, meta, o) for n, o in (('change', 0.), ('target', np.nan), ('paving_thickness', 0.)))
        self.reason = map_raster('reason', meta)
        self.wanted = map_raster('change_wanted', meta) if D.release else None
        self.raw = Survey()
        self.base = Base()
        r = json.loads((GROUND/'rim.json').read_text())
        self.rim = Raster(GROUND/'rim.npy', r['corner'], r['step'])
        self.foot, self.notes = foot, notes
        g = foot['g']
        self.first = np.flatnonzero(np.r_[True, g[1:] != g[:-1]]) if len(g) else np.empty(0, int)
        self.ids = g[self.first]
        x, z = (foot['i']+.5)/10, (foot['j']+.5)/10
        if len(g):
            self.box = np.stack([np.minimum.reduceat(x, self.first), np.minimum.reduceat(z, self.first), np.maximum.reduceat(x, self.first), np.maximum.reduceat(z, self.first)], 1)
        else:
            self.box = np.empty((0, 4))
        self.end = np.r_[self.first[1:], len(g)]
        self.walls = np.load(GROUND/'walls.npy')
        self.patches = {}

    # ---- Windows: (first column, first row, columns, rows) in cells of STEP
    def survey(self, w):
        return self.raw.window(w[0]*STEP, w[1]*STEP, w[2], w[3])

    def feet_in(self, box):
        """(group, slice of foot) of the groups that reach into the box"""
        b = self.box
        m = (b[:, 0] < box[2]) & (b[:, 2] > box[0]) & (b[:, 1] < box[3]) & (b[:, 3] > box[1])
        return [(int(self.ids[k]), slice(int(self.first[k]), int(self.end[k])), b[k]) for k in np.flatnonzero(m)]

    def mask(self, w, s):
        f = self.foot[s]
        j, i = np.floor((f['j']+.5)/10/STEP).astype(int)-w[1], np.floor((f['i']+.5)/10/STEP).astype(int)-w[0]
        ok = (i >= 0) & (j >= 0) & (i < w[2]) & (j < w[3])
        return j[ok], i[ok], len(f)

    def fixed_and_still(self, w, base, X, Z):
        """fixed: floors one walks on under a roof, and terraces; still: under sets and parts of buildings that stay"""
        import shapely
        fixed = base['walked'].copy()
        for t in self.D.terraces:
            if hits(bounds(t['polygon']), box_of(w)):
                fixed |= shapely.contains_xy(shapely.Polygon(t['polygon']), X, Z) & (np.abs(base['y']-t['level']) < .08)
        still = np.zeros(X.shape, bool)
        for g, s, _ in self.feet_in(box_of(w)):
            o = self.D.groups.get(g, {})
            v = own_value(o, T_FOLLOW[g])
            if v == 0 and not o.get('free') and 'reach' not in o:
                j, i, _ = self.mask(w, s)
                still[j, i] = True
        # Small gaps between their parts belong to them
        still = nd.binary_closing(np.pad(still, 8), iterations=4)[8:-8, 8:-8]
        still |= typed_garden(X, Z)
        return fixed, nd.binary_dilation(still, iterations=1)

    def by_level(self, codes):
        """Around buildings newer than the old ground: (window, change, share of it)"""
        import shapely
        key = 'new '+','.join(codes)
        if key in self.patches:
            return self.patches[key]
        polys = [p for p, c, _ in OUTLINES if c in codes]
        a = np.array([p.bounds for p in polys])
        w = window([a[:, 0].min()-12, a[:, 1].min()-12, a[:, 2].max()+12, a[:, 3].max()+12])
        X, Z = centres(w)
        x0, z0, nx, nz = w[0]*STEP, w[1]*STEP, w[2], w[3]
        base = self.base.window(*(w[0]*STEP, w[1]*STEP, nx, nz))
        raw, why, y0 = self.change.window(x0, z0, nx, nz), self.reason.cells(x0, z0, nx, nz), base['y']
        fixed, still = self.fixed_and_still(w, base, X, Z)
        # In the bushes at a terrace under a roof the map guesses too low: there only what was seen counts
        guess = np.zeros(X.shape, bool)
        for t in self.D.terraces:
            if hits(bounds(t['polygon'], 4), box_of(w)):
                guess |= (shapely.distance(shapely.Polygon(t['polygon']), shapely.points(X, Z)) < 3.5) & (why == 5)
        known = np.isin(why, (0, 5)) & ~guess
        d = shapely.distance(shapely.union_all(polys), shapely.points(X, Z))
        zone, within, near = (d < 3) | guess, d == 0, smooth((6-d)/2)
        # The level itself, because the present ground has edges here that are gone
        level = self.target.window(x0, z0, nx, nz)-y0
        raw = np.where(np.isfinite(level) & known, raw*(1-near)+np.nan_to_num(level)*near, raw)
        raw = carry_level(np.where((fixed | still) & zone, 0, raw), y0, known | fixed | still, zone)
        raw = np.where(within, np.minimum(raw, 0), raw)        # no soil rises inside a building
        self.patches[key] = w, raw, near, zone
        return self.patches[key]

    def clusters(self):
        """New buildings, those closer than 24 m together"""
        if not hasattr(self, '_clusters'):
            left = {c: bounds(np.concatenate([np.array(p.bounds).reshape(2, 2) for p, k, _ in OUTLINES if k == c]), 12) for c in self.D.new_buildings if any(k == c for _, k, _ in OUTLINES)}
            out = []
            while left:
                c, b = left.popitem()
                have = [(c, b)]
                more = True
                while more:
                    more = [q for q in left if any(hits(left[q], e) for _, e in have)]
                    have += [(q, left.pop(q)) for q in more]
                a = np.array([e for _, e in have])
                out.append((sorted(c for c, _ in have), [a[:, 0].min(), a[:, 1].min(), a[:, 2].max(), a[:, 3].max()]))
            self._clusters = out
        return self._clusters

    def bank(self, k):
        """A bank of the decisions: (window, smoothed change with the bank in it, its polygon as a mask)"""
        import shapely
        key = f'bank {k}'
        if key not in self.patches:
            p = self.D.banks[k]['polygon']
            w = window(bounds(p, 6))
            X, Z = centres(w)
            x0, z0, nx, nz = w[0]*STEP, w[1]*STEP, w[2], w[3]
            F, raw, near, _ = self.smoothed(w, banks=False)
            base = self.base.window(x0, z0, nx, nz)
            fixed, still = self.fixed_and_still(w, base, X, Z)
            there = shapely.contains_xy(shapely.Polygon(p), X, Z)
            wall = nd.distance_transform_edt(~base['inside'])*STEP
            use = there & ~np.isin(self.reason.cells(x0, z0, nx, nz), (1, 3, 4, 8, 10, 11, 12, 13, 14)) & (wall > .7) & ~still & ~fixed & (near < .5)
            F, m2 = beside_banks(F, raw, base['y'], base['kind'], self.survey(w), self.slab.window(x0, z0, nx, nz), use)
            self.patches[key] = w, F, there
        return self.patches[key]

    def beside_built(self, F, w):
        """The ground on both sides of new steps and walls (key "sides"): the level along a line, up to the line, so
        that the jump lies under the flight or behind the wall and is not smeared. The change around it is led over"""
        import shapely
        E = [e for e in self.D.sides if hits(bounds(e['polygon'], e.get('reach', 2.)), box_of(w))]
        if not E:
            return F
        X, Z = centres(w)
        x0, z0, nx, nz = w[0]*STEP, w[1]*STEP, w[2], w[3]
        y0, slab = self.base.window(x0, z0, nx, nz)['y'], self.slab.window(x0, z0, nx, nz)
        # Where two of them meet, the nearer line counts
        best, V, of = np.full(X.shape, np.inf), np.full(X.shape, np.nan), np.full(X.shape, -1)
        for k, e in enumerate(E):
            m = covers(e['polygon'], X, Z) & np.isfinite(y0)
            if not m.any():
                continue
            q = np.asarray(e['line'], 'f8')
            L, P = shapely.LineString(q[:, :2]), shapely.points(X[m], Z[m])
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
            off = shapely.distance(L, P)
            level = np.interp(shapely.line_locate_point(L, P), s, q[:, 2])+e.get('across', 0.)*off
            j, i = np.nonzero(m)
            n = off < best[j, i]
            j, i = j[n], i[n]
            best[j, i], V[j, i], of[j, i] = off[n], level[n]-slab[j, i]-y0[j, i], k
        there = of >= 0
        if not there.any():
            return F
        top, bottom, most = np.zeros(X.shape), np.zeros(X.shape), np.zeros(X.shape)
        for k in np.unique(of[there]):
            r = E[k].get('reach', 2.)
            j, i = np.nonzero(of == k)
            c = int(np.ceil(r/STEP))+2
            s = slice(max(j.min()-c, 0), j.max()+c+1), slice(max(i.min()-c, 0), i.max()+c+1)
            d, (a, b) = nd.distance_transform_edt(of[s] != k, return_indices=True)
            u = smooth(1-d*STEP/r)
            weight = np.where(d > 0, u/np.maximum(1-u, 1e-9), 0)
            top[s] += weight*V[s][a, b]
            bottom[s] += weight
            most[s] = np.maximum(most[s], np.where(d > 0, u, 0))
        mixed = np.where(bottom > 0, top/np.maximum(bottom, 1e-30), 0)
        return np.where(there, np.nan_to_num(V), F*(1-most)+mixed*most)

    def smoothed(self, w, banks=True):
        """The map in a window, smoothed, with new buildings and banks: (F, map, share taken by level, that zone)"""
        p = (w[0]-PAD, w[1]-PAD, w[2]+2*PAD, w[3]+2*PAD)
        raw = self.change.window(p[0]*STEP, p[1]*STEP, p[2], p[3])
        for e in self.D.release:         # a place the map holds takes part after all
            r = e.get('reach', 2.)
            if hits(bounds(e['polygon'], r), box_of(p)):
                import shapely
                c, d = overlap(p, window(bounds(e['polygon'], r)))         # only the part it reaches
                q = (p[0]+c[1].start, p[1]+c[0].start, c[1].stop-c[1].start, c[0].stop-c[0].start)
                if q[2] < 1 or q[3] < 1:
                    continue
                P = shapely.Polygon(e['polygon'])
                shapely.prepare(P)
                u = smooth(1-shapely.distance(P, shapely.points(*centres(q)))/r)
                raw[c] = raw[c]*(1-u)+self.wanted.window(q[0]*STEP, q[1]*STEP, q[2], q[3])*u
        near, zone = np.zeros(raw.shape), np.zeros(raw.shape, bool)
        for codes, box in self.clusters():
            if hits(box, box_of(p)):
                q, r, n, z = self.by_level(codes)
                a, b = overlap(p, q)
                raw[a], near[a], zone[a] = r[b], n[b], z[b]
        F = smear(raw)*(1-near)+raw*near
        c = slice(PAD, -PAD), slice(PAD, -PAD)
        F, raw, near, zone = F[c], raw[c], near[c], zone[c]
        F = self.beside_built(F, w)
        if banks:
            for k, e in enumerate(self.D.banks):
                if hits(bounds(e['polygon']), box_of(w)):
                    q, f, there = self.bank(k)
                    a, b = overlap(w, q)
                    F[a] = np.where(there[b], f[b], F[a])
        return F, raw, near, zone

    # ---- One tile
    def inputs(self, t):
        """All that a tile depends on beside the map and the inventory"""
        w = tile_window(t)
        box = box_of(w)
        wide = [box[0]-14, box[1]-14, box[2]+14, box[3]+14]
        D = self.D
        ids = {g for g, _, _ in self.feet_in(wide)}
        out = dict(groups=[(g, D.groups[g]) for g in sorted(ids & set(D.groups))], split=[(g, D.split.get(g)) for g in sorted(ids & set(D.split))],
                   parts=sorted((g, self.notes[g]) for g in ids & set(self.notes)), new=[c for c, b in self.clusters() if hits(b, wide)],
                   doors=[q for q in self.doors if hits([q['x'], q['z'], q['x'], q['z']], wide)],
                   **{k: [{a: b for a, b in e.items() if a in ('polygon', 'value', 'level', 'reach', 'line', 'across')} for e in getattr(D, k) if hits(bounds(e['polygon']), wide)] for k in ('hold', 'release', 'sides', 'levels', 'terraces', 'banks')})
        if self.area is not None and not inside(box, self.area):
            out['area'] = self.area
        return out

    def quiet(self, t, have):
        """Nothing moves in the tile: no change in the map and no decision that brings one"""
        import shapely
        w = tile_window(t)
        if any(not e.get('value') and shapely.Polygon(e['polygon']).contains(shapely.box(*box_of(w))) for e in have['hold']):
            return True
        if have['banks'] or have['levels'] or have['release'] or have['sides'] or any(e.get('value') for e in have['hold']) or any(o.get('value', 'ground') not in (0, 'ground') for _, o in have['groups']) or any(not isinstance(q['action'], str) for q in have['doors']):
            return False
        return not np.abs(self.change.window(w[0]*STEP, w[1]*STEP, w[2]//2, w[3]//2, 2*STEP)).max() > 1e-4

    def tile(self, t):
        """(change in the tile and its skirt, {group: moves as one by the median below it (None) or stays (0)}, notes)"""
        import shapely
        w = tile_window(t)
        X, Z = centres(w)
        x0, z0, nx, nz = w[0]*STEP, w[1]*STEP, w[2], w[3]
        D, box = self.D, box_of(w)
        base = self.base.window(x0, z0, nx, nz)
        y0 = base['y']
        why = self.reason.cells(x0, z0, nx, nz)
        F, raw, near, zone = self.smoothed(w)
        fixed, still = self.fixed_and_still(w, base, X, Z)
        values, holds = {}, []           # holds: (name, rows, columns, value, reach: metres or None)
        def put(name, mask, value, r=None):
            if mask.any():
                j, i = np.nonzero(mask)
                holds.append([name, j, i, value, r])
        for g, s, b in self.feet_in(box):
            o = D.groups.get(g, {})
            v = own_value(o, T_FOLLOW[g])
            if o.get('free') or (v == 0 and 'reach' not in o):
                continue
            j, i, whole = self.mask(w, s)
            if not len(j):
                continue
            j, i = np.unique(np.c_[j, i], axis=0).T
            if v is None:
                f = F[j, i]
                if len(f) and not inside(b, box):
                    q = window(b)
                    a, c, _ = self.mask(q, s)
                    f = self.smoothed(q)[0][tuple(np.unique(np.c_[a, c], axis=0).T)]
                holds.append([g, j, i, float(np.mean(f)), o.get('reach', 1. if self.notes.get(g) in ('step', 'piece') else None)])
                values[g] = None
            elif 'reach' in o:
                holds.append([g, j, i, v, o['reach']])
            else:
                m = np.zeros(X.shape, bool)
                m[j, i] = True
                put(g, nd.binary_dilation(nd.binary_closing(np.pad(m, 8), iterations=4)[8:-8, 8:-8], iterations=2), v)
        put('floors', fixed, 0., .6)
        put('landings', (why == 8) & (np.abs(raw) < .001), 0., 1.2)
        for h in D.hold:
            if hits(bounds(h['polygon'], 0), box):
                m = covers(h['polygon'], X, Z)
                put('hold '+h['name'], m, float(h.get('value', 0)), h.get('reach'))
        # Doors: the ground in front keeps its level, unless the decision is another
        flat = []
        for q in self.doors:
            if q['action'] == 'map' or not (box[0] < q['x'] < box[2] and box[1] < q['z'] < box[3]):
                continue
            r = q['half']+max(q['depth'], .8)+1          # only the cells around it
            (i, k), (j, l) = np.searchsorted(X[0], (q['x']-r, q['x']+r)), np.searchsorted(Z[:, 0], (q['z']-r, q['z']+r))
            c, m = (slice(j, l), slice(i, k)), np.zeros(X.shape, bool)
            along, off = (X[c]-q['x'])*q['out_z']-(Z[c]-q['z'])*q['out_x'], (X[c]-q['x'])*q['out_x']+(Z[c]-q['z'])*q['out_z']
            m[c] = (np.abs(along) < q['half']) & (off > -.8) & (off < q['depth'])
            if q['action'] == 'stay':
                put('door '+q['id'], m, 0., q['reach'] or (float(reach('doors', np.abs(F[m]).max())) if m.any() else None))
            else:
                flat.append((m, float(q['action']), q['reach'] or 2.5, q['own']))
        for e in D.levels:
            if hits(bounds(e['polygon'], 0), box):
                flat.append((shapely.contains_xy(shapely.Polygon(e['polygon']), X, Z), e['level'], e.get('reach', 2.5), True))

        # A bench or lamp half on ground that stays, stays with it
        zero = still.copy()
        for name, j, i, v, _ in holds:
            if v == 0 and not isinstance(name, int):
                zero[j, i] = True
        zero = nd.binary_dilation(zero, iterations=2)
        for h in holds:
            if isinstance(h[0], int) and values.get(h[0], 0) is None and abs(h[3]) < .15 and zero[h[1], h[2]].sum() > .15*len(h[1]):
                h[3], values[h[0]] = 0., 0.

        # Mix. The weight goes to infinity at a foot, so the value there is exactly its own.
        top, bottom, most, sure = np.zeros(X.shape), np.zeros(X.shape), np.zeros(X.shape), np.full(X.shape, np.nan)
        def mix(s, d, r, value):
            u = smooth(1-d/r)
            weight = np.where(d > 0, u/np.maximum(1-u, 1e-9), 0)
            top[s] += weight*value
            bottom[s] += weight
            most[s] = np.maximum(most[s], np.where(d > 0, u, 0))
        def stay(mask, kind):
            # How far it reaches follows the change beside it, place by place, so it does not depend on the tile
            high = nd.maximum_filter(np.where(mask, np.abs(F), 0), 25)
            d, (a, b) = nd.distance_transform_edt(~mask, return_indices=True)
            mix(slice(None), d*STEP, reach(kind, high[a, b]), 0.)
            sure[mask] = 0
        if still.any():
            stay(still, 'stays')
        free = np.zeros(X.shape, bool)
        for name, j, i, value, r in holds:
            if r is None and value == 0 and not isinstance(name, int):
                free[j, i] = True
                continue
            off = float(np.abs(F[j, i]-value).max())
            if off < 2e-4 and isinstance(name, int):
                continue
            r = r or float(reach('things' if isinstance(name, int) else 'hold', off))
            k = int(np.ceil(r/STEP))+2
            s = slice(max(j.min()-k, 0), j.max()+k+1), slice(max(i.min()-k, 0), i.max()+k+1)
            m = np.ones((min(s[0].stop, nz)-s[0].start, min(s[1].stop, nx)-s[1].start), bool)
            m[j-s[0].start, i-s[1].start] = False
            mix(s, nd.distance_transform_edt(m)*STEP, r, value)
            # Two feet on one cell: what stays wins, then the smaller change
            a = sure[j, i]
            sure[j, i] = np.where(np.isnan(a) | (abs(value) < np.abs(a)), value, a)
        if free.any():
            stay(free, 'hold')
        mixed = np.where(bottom > 0, top/np.maximum(bottom, 1e-30), 0)
        C = np.where(np.isfinite(sure), sure, F*(1-most)+mixed*most)

        # Typed levels: cell by cell, because the ground there slopes too much today for one value
        for m, level, r, _ in flat:
            if m.any():
                u = smooth(1-nd.distance_transform_edt(~m)*STEP/r)
                u[np.isfinite(sure) | ~np.isfinite(y0)] = 0
                C = C*(1-u)+np.where(u > 0, level-y0, 0)*u

        # No ground may rise through a floor that covers it today
        cap = np.where(base['over'] < 1.9, np.maximum(base['over']-.02, 0), np.inf)
        high = C > cap+1e-4
        if high.any():
            C = np.minimum(C, -spread_down(np.where(high, -cap, -np.inf)))
        # Beside a floor under a roof: not so low that one cannot step up any more (0.36 m)
        if base['walked'].any():
            step = np.where(base['walked'], y0+base['floor'], -np.inf)
            step = np.where(base['walked'], 0, nd.maximum_filter(step, 5)-y0)
            m = np.isfinite(step) & ~base['walked'] & (step > -.05) & (step < .36) & (C < np.minimum(step-.25, 0))
            if m.any():
                C = np.maximum(C, np.minimum(spread_down(np.where(m, np.minimum(step-.25, 0), -np.inf), .3), 0))
        # Not lower than the foot of a wall. How fast it may fall beside it: a bank, or a place that has its steps and
        # walls now, is meant to be steep
        abrupt = np.zeros(X.shape, bool)
        for e in D.banks+D.release+D.sides:
            if hits(bounds(e['polygon']), box):
                abrupt |= covers(e['polygon'], X, Z)
        def fall(L, slope):
            up = spread_down(L, slope)
            if abrupt.any():             # with 1.2 m a metre nothing comes from further than 5 m
                j, i = np.nonzero(abrupt)
                s = slice(max(j.min()-20, 0), j.max()+21), slice(max(i.min()-20, 0), i.max()+21)
                up[s] = np.where(abrupt[s], spread_down(L[s], 1.2), up[s])
            return up
        q = self.walls
        q = q[(q[:, 0] > box[0]) & (q[:, 0] < box[2]) & (q[:, 1] > box[1]) & (q[:, 1] < box[3])]
        far = np.ones(X.shape, bool)
        for m, _, _, own in flat:        # a level of its own at a door comes before the foot of the wall beside it
            if own and m.any():
                j, i = np.nonzero(m)
                k = np.hypot(q[:, 0]-X[0, i].mean(), q[:, 1]-Z[j, 0].mean()) > 6
                q, far = q[k], far & (np.hypot(X-X[0, i].mean(), Z-Z[j, 0].mean()) > 6)
        # Not far below a floor outdoors that one steps on from the ground
        m = np.isfinite(base['floor']) & (base['floor'] < .3) & ~base['inside'] & ~base['walked'] & far & (C < -.08)
        if m.any():
            C = np.maximum(C, np.minimum(fall(np.where(m, -.08, -np.inf), .12), 0))
        G = Grid(C, x0, z0)
        for _ in range(2):
            c = G.at(q[:, 0], q[:, 1], C)
            m = (c < -.01) & (c+.01 <= -q[:, 2])
            if not m.any():
                break
            L = np.full(C.shape, -np.inf)
            np.maximum.at(L, G.cell(q[m, 0], q[m, 1]), np.minimum(.03-q[m, 2], 0))
            L = nd.maximum_filter(L, 5)
            C = np.maximum(C, np.minimum(fall(L, .3), 0))

        # Nothing moves at the outer edge of the campus and at the seam to the beaches
        r = self.rim.window(x0, z0, nx, nz)
        C = C*smooth((r-SET['rim']['still'])/SET['rim']['fade'])
        if self.area is not None:
            a = self.area
            d = np.maximum.reduce([a[0]-X, X-a[2], a[1]-Z, Z-a[3], np.zeros(X.shape)])
            C = C*smooth(1-(d-SET['around']['full'])/SET['around']['fade'])
        c = slice(HALO-SKIRT, HALO+N+SKIRT)
        core = tile_box(t)
        mine = {g: v for g, v in values.items() if core[0] <= (self.box[self.at(g)][[0, 2]].mean()) < core[2] and core[1] <= (self.box[self.at(g)][[1, 3]].mean()) < core[3]}
        return C[c, c].astype('f4'), mine

    def at(self, g):
        return int(np.searchsorted(self.ids, g))


def own_value(o, follow):
    """How a group moves: a number, or None: as one by the ground below it"""
    v = o.get('value', 'ground' if follow == 'stand' else 0.)
    return None if v == 'ground' else v


def tile_window(t):
    return t[0]*N-HALO, t[1]*N-HALO, N+2*HALO, N+2*HALO


def box_of(w):
    return [w[0]*STEP, w[1]*STEP, (w[0]+w[2])*STEP, (w[1]+w[3])*STEP]


def window(box):
    i0, j0, i1, j1 = np.floor(box[0]/STEP), np.floor(box[1]/STEP), np.ceil(box[2]/STEP), np.ceil(box[3]/STEP)
    return int(i0), int(j0), int(max(i1-i0, 1)), int(max(j1-j0, 1))


def centres(w):
    return np.meshgrid((w[0]+np.arange(w[2])+.5)*STEP, (w[1]+np.arange(w[3])+.5)*STEP)


def inside(box, other):
    return box[0] >= other[0] and box[1] >= other[1] and box[2] <= other[2] and box[3] <= other[3]


def overlap(p, q):
    """The common part of two windows, as slices of each"""
    i0, j0, i1, j1 = max(p[0], q[0]), max(p[1], q[1]), min(p[0]+p[2], q[0]+q[2]), min(p[1]+p[3], q[1]+q[3])
    i1, j1 = max(i1, i0), max(j1, j0)
    return tuple((slice(j0-w[1], j1-w[1]), slice(i0-w[0], i1-w[0])) for w in (p, q))


# ---- The field on disk
class Field:
    """Tiles of a run (folder with <i>_<j>.npy), read as one. A tile that is missing is 0"""

    def __init__(self, folder):
        self.folder, self.kept = Path(folder), {}
        r = np.arange(-SKIRT, N+SKIRT)+.5
        self.w = smooth((r+SKIRT)/2/SKIRT)*smooth((N+SKIRT-r)/2/SKIRT)

    def tile(self, t):
        if t not in self.kept:
            if len(self.kept) > 40:
                self.kept.pop(next(iter(self.kept)))
            p = self.folder/f'{t[0]}_{t[1]}.npy'
            self.kept[t] = np.load(p).astype('f8') if p.exists() else None
        return self.kept[t]

    def window(self, w):
        out = np.zeros((w[3], w[2]))
        for tj in range((w[1]-SKIRT)//N, (w[1]+w[3]-1+SKIRT)//N+1):
            for ti in range((w[0]-SKIRT)//N, (w[0]+w[2]-1+SKIRT)//N+1):
                a = self.tile((ti, tj))
                if a is not None:
                    p, q = overlap(w, (ti*N-SKIRT, tj*N-SKIRT, N+2*SKIRT, N+2*SKIRT))
                    out[p] += a[q]*self.w[q[0], None]*self.w[q[1]]
        return out

    def grid(self, box, slope=False):
        """The field in a box, with its slopes if asked for"""
        w = window([box[0]-3, box[1]-3, box[2]+3, box[3]+3])
        c = self.window(w)
        G = Grid(c, w[0]*STEP, w[1]*STEP)
        if slope:
            gz, gx = np.gradient(nd.gaussian_filter(c, 2), STEP)
            return G, gx, gz
        return G


# ---- Processes
def begin(D, doors, foot, notes, area, follow, folder):
    global W, T_FOLLOW, OUTLINES, FOLDER
    from cache import outlines
    T_FOLLOW, OUTLINES, FOLDER = follow, outlines(), Path(folder)
    W = Work(D, doors, np.load(foot, mmap_mode='r') if isinstance(foot, (str, Path)) else foot, notes, area)


def version():
    h = hashlib.sha1()
    for n in ('field.py', 'common.py'):
        h.update((HERE/n).read_bytes())
    settings = {k: v for k, v in SET.items() if k not in ('limits', 'show', 'take_not')}
    return h.hexdigest()+(MAP/'key.json').read_text()+(THINGS/'key.json').read_text()+json.dumps(settings, sort_keys=True)


def make(job):
    """Works out a tile unless it is there already: (tile, key, made, groups)"""
    t, common = job
    have = W.inputs(t)
    key = hashlib.sha1((common+json.dumps(have, sort_keys=True, default=str)).encode()).hexdigest()
    a, b = FOLDER/f'{t[0]}_{t[1]}.npy', FOLDER/f'{t[0]}_{t[1]}.json'
    if b.exists():
        old = json.loads(b.read_text())
        if old['key'] == key and (old['quiet'] or a.exists()):
            return t, False, {int(k): v for k, v in old["groups"].items()}, old["quiet"]
    b.unlink(missing_ok=True)
    quiet = W.quiet(t, have)
    groups = {}
    if quiet:
        a.unlink(missing_ok=True)
    else:
        c, groups = W.tile(t)
        np.save(a, c)
    b.write_text(json.dumps(dict(key=key, quiet=bool(quiet), groups=groups)))
    return t, True, groups, bool(quiet)
