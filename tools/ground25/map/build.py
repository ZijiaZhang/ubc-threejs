"""The change of the ground of the whole campus from the present state to the 2025 survey.

T: level the ground should have (top of paving), D: how far the surface people stand on has to move.
    python tools/ground25/map/build.py            after dump.mjs, outer.mjs, grids.py, stand.py, level.py
Places that rules cannot settle stand in places.json: pits, heaps, sites and hand decisions."""
from base import *
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import shared_memory

warnings.filterwarnings('ignore')
t0 = time.time()
say = lambda *a: print(f'{time.time()-t0:6.1f} s', *a, flush=True)
SET = json.loads((HERE/'places.json').read_text(encoding='utf8'))
STEEP = .06                                     # how fast a held place may let go: metres of change per metre
WHY = {0: '2025 survey, smoothed inside one kind of surface', 1: 'under a building: carried in from outside',
       2: 'less than 1.5 m from a wall: carried on from outside', 3: 'open to a lower level in both surveys, or a door yard: present ground kept',
       4: 'false pit: filled', 5: 'bush, hedge, hump or car taken as ground by the survey: corrected',
       6: 'below or beside a large object of the model (planter, stair, deck): change carried over, the survey sees the object',
       7: 'wall or steep edge that stands a little elsewhere in the model: change carried over',
       8: 'landing or stair that touches a building: stays', 9: 'object that the 2016 survey left out of the ground: change carried over',
       10: 'water: keeps its level', 11: 'the page has no ground here (target is NaN)',
       12: 'held at the present level by the map: the right height needs steps, a wall or a rebuilt object',
       13: 'pit, heap or building site of 2025: present ground kept', 14: 'rim of the campus: nothing moves'}


# ---- filters on the whole grid, cut into bands for three processes
def _band(job):
    f, names, shape, a, b, m, kw = job
    mem = [shared_memory.SharedMemory(name=n) for n, _ in names]
    A = [np.ndarray(shape, t, buffer=s.buf)[max(a-m, 0):b+m] for s, (_, t) in zip(mem, names)]
    o = f(*A, **kw)
    o = o if isinstance(o, tuple) else (o,)
    c = a-max(a-m, 0)
    o = tuple(np.array(q[c:c+b-a]) for q in o)
    del A
    for s in mem:
        s.close()
    return a, b, o


def par(f, *arrays, margin=24, band=512, **kw):
    "f(arrays) on bands of rows with a margin"
    mem, names = [], []
    for q in arrays:
        s = shared_memory.SharedMemory(create=True, size=q.nbytes)
        np.ndarray(q.shape, q.dtype, buffer=s.buf)[:] = q
        mem.append(s)
        names.append((s.name, q.dtype))
    shape, out = arrays[0].shape, None
    jobs = [(f, names, shape, a, min(a+band, shape[0]), margin, kw) for a in range(0, shape[0], band)]
    for a, b, o in POOL.map(_band, jobs):
        if out is None:
            out = [np.empty(shape, q.dtype) for q in o]
        for q, r in zip(out, o):
            q[a:b] = r
    for s in mem:
        s.close()
        s.unlink()
    return out[0] if len(out) == 1 else out


def f_median(a, n=3):
    return nd.median_filter(a, n)


def f_range(a, n):
    return nd.maximum_filter(a, n)-nd.minimum_filter(a, n)


def f_open(a, r):
    return nd.grey_opening(a, footprint=disk(r))


def f_close(a, r):
    return nd.grey_closing(a, footprint=disk(r))


def f_facet(g):
    "scatter about a plane in 3 x 3 m of the native grid: interpolated ground is a plain facet"
    t = np.arange(-1, 2)
    U, V = np.meshgrid(t, t)
    P = np.c_[np.ones(9), U.ravel(), V.ravel()]
    Q = np.eye(9)-P@np.linalg.pinv(P)
    s = 0
    g = np.nan_to_num(g).astype('f8')
    for q in Q:
        k = np.zeros((5, 5))
        k[::2, ::2] = q.reshape(3, 3)
        s = s+nd.correlate(g, k)**2
    return np.sqrt(s/6).astype('f4')


def f_smooth(T, ok, cls, sg=1.2, sr=.05, it=2):
    """A plane through the neighbours of the same kind of surface within 3 m (Gauss, sigma 1.2 m). Cells that stand
    out from their own plane by more than a few cm count less, and a cell moves by at most 12 cm."""
    out = np.where(ok, T, np.nan).astype('f4')
    if not ok.any():
        return out
    if T.shape[1] > 700:                         # in pieces, most of the grid is sea and forest
        for a in range(0, T.shape[1], 512):
            c = slice(max(a-8, 0), a+520)
            out[:, a:a+512] = f_smooth(T[:, c], ok[:, c], cls[:, c], sg, sr, it)[:, a-c.start:a-c.start+512]
        return out
    k = np.arange(-6, 7)
    g0 = np.exp(-(k*S/sg)**2/2)
    G = [g0, g0*k*S, g0*(k*S)**2]                # weights, first and second moments
    conv = lambda a, i, j: nd.correlate1d(nd.correlate1d(a, G[i], 0, mode='constant'), G[j], 1, mode='constant')
    base = np.where(ok, T, 0).astype('f8')
    for c in np.unique(cls[ok]):
        m = ok & (cls == c)
        j, i = np.nonzero(m)
        s = np.s_[max(j.min()-6, 0):j.max()+7, max(i.min()-6, 0):i.max()+7]
        m, v = m[s], np.where(m[s], base[s]-60, 0)
        w = m.astype('f8')
        for r in range(it+1):
            S0, S1, S2 = conv(w, 0, 0), conv(w, 0, 1), conv(w, 1, 0)
            S11, S12, S22 = conv(w, 0, 2), conv(w, 1, 1), conv(w, 2, 0)
            y = w*v
            Y0, Y1, Y2 = conv(y, 0, 0), conv(y, 0, 1), conv(y, 1, 0)
            # sums about the cell itself: moments of the plane; the height enters relative to the local mean
            Yc = Y0/np.maximum(S0, 1e-9)
            Y1, Y2 = Y1-Yc*S1, Y2-Yc*S2
            e = .15*S0*sg*sg+1e-6
            S11, S22, S0 = S11+e, S22+e, S0+1e-9
            det = S0*(S11*S22-S12*S12)-S1*(S1*S22-S12*S2)+S2*(S1*S12-S11*S2)
            p = Yc+(-S1*(Y1*S22-S12*Y2)+S2*(Y1*S12-S11*Y2))/det
            if r < it:
                q = (sr if r else 3*sr)
                w = m*np.exp(-np.clip((v-p)/q, -9, 9)**2/2)+m*1e-4
        o = out[s]
        o[m] = (base[s]+np.clip(p-v, -.12, .12))[m]
    return out


# ---- filling
def fill(a, ok, rounds=16):
    "push-pull: smooth continuation into everything that is not known"
    L = [(np.where(ok, a, 0).astype('f4'), ok.astype('f4'))]
    while min(L[-1][0].shape) > 2:
        v, w = L[-1]
        p = [(0, v.shape[0] % 2), (0, v.shape[1] % 2)]
        v, w = np.pad(v*w, p), np.pad(w, p)
        f = lambda q: q[::2, ::2]+q[1::2, ::2]+q[::2, 1::2]+q[1::2, 1::2]
        ww = f(w)
        L.append((f(v)/np.maximum(ww, 1e-12), np.minimum(ww, 1.)))
    o = L[-1][0]
    for v, w in L[-2::-1]:
        u = nd.zoom(o, 2, order=1, grid_mode=True, mode='nearest')[:v.shape[0], :v.shape[1]]
        o = v*w+u*(1-w)
    return par(f_relax, o.astype('f4'), a.astype('f4'), ok, margin=rounds, rounds=rounds)


def f_relax(o, a, ok, rounds):
    for _ in range(rounds):
        o = np.where(ok, a, nd.uniform_filter(o, 3))
    return o


def nearest(mask, *arrays):
    "distance in metres to the mask and the values of the arrays there"
    d, ix = nd.distance_transform_edt(~mask, return_indices=True)
    return (d.astype('f4')*S,)+tuple(q[ix[0], ix[1]] for q in arrays)


def soften(E, m, paved, reach=1.5, over=False):
    "a correction E inside m that runs out over unpaved ground beside it"
    d, e = nearest(m, np.where(m, E, 0).astype('f4'))
    w = smoothstep(1-d/reach)
    return np.where(m, 1, np.where(paved & (not over), 0, w))*e


def stats(lab, n, *fs):
    return [np.r_[0, f] for f in fs]


def region(p):
    "mask of a place of places.json: circle or polygon"
    import shapely as sh
    if 'polygon' in p:
        return paint([sh.Polygon(p['polygon'])]) > 0
    m = np.zeros(SHAPE, bool)
    w = window(p['x']-p['r'], p['z']-p['r'], p['x']+p['r'], p['z']+p['r'])
    X, Z = np.meshgrid(gx[w[1]], gz[w[0]])
    m[w] = np.hypot(X-p['x'], Z-p['z']) < p['r']
    return m


def zone():
    "where ground may move, and the distance to where it may not"
    import shapely as sh
    U = sh.unary_union(geojson('GIS/ubcv_landuse.geojson')[1]).buffer(6)
    free = paint([U]) > 0
    kind = load('kind')
    free &= ~np.isin(kind, (19, 255, 254))
    o = np.fromfile(W/'outer.u8', 'u1').reshape(NZ//2, NX//2)
    b = np.zeros_like(o)
    j0, j1, i0, i1 = (int(v) for v in ((-10-Z0), (100-Z0), (-10-X0), (100-X0)))
    o[j0:j1, i0:i1] = 0                          # models of the outer map kept round the origin
    o = nd.binary_dilation((o & 7) > 0, iterations=1)
    free &= ~np.repeat(np.repeat(o, 2, 0), 2, 1)
    free = nd.binary_opening(free, iterations=2)
    return free, dist(~free)


def main():
    mod, st, kind, bd, bid = (load(n) for n in ('mod', 'stand', 'kind', 'bd', 'bid'))
    lift = load('lift')
    T25, T16 = load('g25')+lift, load('g16')+load('lift16')
    o25, o16 = load('s25')-load('g25'), load('s16')-load('g16')
    free_zone, rim = zone()
    has, fin, fin16 = np.isfinite(mod), np.isfinite(T25), np.isfinite(T16)
    r = np.where(np.isfinite(st), st-mod, np.nan).astype('f4')
    paved, lawn, bed = np.isin(kind, ROAD+WALK), np.isin(kind, LAWN), np.isin(kind, BED+WOOD)
    water = np.isin(kind, WATER)
    n0 = np.nan_to_num
    d = par(f_median, n0(T25-T16), n=3)
    say('read')

    # --- ground changed since 2016 (works): told by open paving and lawn
    P = polygons()
    new_ids = {b['id'] for b in json.loads((OUT/'new_buildings.json').read_text(encoding='utf8')) if b['code'] != 'SBUS'}
    new = np.array([False]+[b['id'] in new_ids for b, _ in P])
    newer = new[bid]
    far_new = dist(newer) if newer.any() else np.full(SHAPE, 1e6, 'f4')
    level = par(f_range, n0(T25), n=5) < .4
    trust = fin & fin16 & (paved | lawn) & (o25 < .2) & (bd > 1.5) & level
    g = lambda a, s: nd.gaussian_filter(a[::2, ::2].astype('f4'), s, truncate=3)
    a, b = g(trust & (np.abs(d) > .10), 5), g(trust, 5)
    works = ((a > .45*b) & (b > .06)) | (far_new[::2, ::2] < 12)
    works = nd.binary_opening(nd.binary_closing(works, disk(4, 1)), disk(3, 1))
    lab, n = nd.label(works)
    works &= np.r_[0, nd.sum(works, lab, np.arange(1, n+1))][lab] >= 80
    works = np.repeat(np.repeat(works, 2, 0), 2, 1)
    for p in SET['works']:
        works |= region(p)
    for p in SET['no_works']:
        works &= ~region(p)
    sd = np.where(works, dist(~works), -dist(works))
    wk = smoothstep((sd+3)/6)
    core = sd > 3
    free = ~core
    say('works %.1f ha' % (works[has & free_zone].sum()/4e4))

    why = np.zeros(SHAPE, 'u1')
    f = np.where(fin, T25, T16).astype('f4')
    f0 = n0(f)
    facet = par(f_facet, load('g16')) < .006
    a = nd.uniform_filter((facet & (o16 > 1)).astype('f4'), 13)
    guess16 = a > .4                             # 2016 only interpolated under trees: it corrects nothing there
    # --- 2025 higher than 2016 outside the works: tops of bushes, or structures that 2016 counted as objects
    pos = fin & fin16 & free & (d > .06) & ~guess16
    top16 = (np.abs(T25-T16-o16) < .25) & (o16 > .25)
    high = o25 > .25
    veg = pos & (bed | (high | top16) & ~paved | (paved & high & ~top16))
    veg = nd.binary_closing(veg, disk(1.)) & fin & fin16 & free & ~guess16
    struct = pos & paved & top16 & (d > .12)
    struct = nd.binary_opening(struct, disk(.75)) & ~works
    lab, n = nd.label((pos & ~paved) | veg)
    share = np.r_[0, nd.mean(veg, lab, np.arange(1, n+1))]
    veg |= (lab > 0) & (share[lab] > .3)
    veg |= nd.binary_opening(pos & ~paved & (bd < 4) & (d > .25), disk(.75))
    E = T25-np.minimum(T25, T16+.06)
    E1 = soften(n0(E), veg & fin, paved)*(1-wk)
    T = T25-E1
    why[n0(E1) > .03] = 5
    # --- bushes in beds and woods where only 2025 counts: the level between them
    op25 = par(f_open, f0, r=2.5)
    cover = nd.binary_closing(high, disk(1.))
    cv = (core | guess16 | (sd > -3)) & bed & cover & fin
    wb = (bed | lawn).astype('f4')
    base = nd.gaussian_filter(op25*wb, 5)/np.maximum(nd.gaussian_filter(wb, 5), 1e-6)
    E2 = soften(n0(T25-np.minimum(base, T25+.3)), cv, paved, 2.5, True)
    m2 = np.maximum(wk, guess16)
    E2 = np.where(E2 > 0, E2, E2*.5)*m2
    T = T-E2
    why[np.abs(n0(E2)) > .05] = 5
    # --- single humps less than 4 to 5 m wide on open ground (boulders, planters, spoil), cars on paving
    op2 = par(f_open, f0, r=2.)
    hu = nd.binary_dilation((f0-op2 > .2) & ~paved & (~bed | works), disk(1.)) & ~paved & fin
    T = np.where(hu, np.minimum(T, op25+.05), T)
    why[hu & (T25-T > .03)] = 5
    op16 = par(f_open, n0(T16), r=2.5)
    car = paved & fin & (f0-op25 > .12) & ~(fin16 & (T16-op16 > .08)) & (bd > .5)
    car = nd.binary_dilation(car, disk(.75)) & paved
    why[car] = 5
    say('bushes and humps')

    # --- 2025 lower than 2016 outside the works: small pits, ground torn down by a hole beside a wall
    neg = fin & fin16 & ~works & (d < -.15) & (bd > 0) & ~guess16
    lab, n = nd.label(neg | ((bd <= 1.5) & (d < -.15) & fin16))
    bad = np.zeros(SHAPE, bool)
    pits = []
    for i, s in enumerate(nd.find_objects(lab), 1):
        q = lab[s] == i
        vis = q & (bd[s] > 1.)
        if vis.sum() < 6:
            continue
        deep, wall = np.percentile(d[s][vis], 5), (bd[s][q] <= 1.2).any()
        if (deep < -.4 and vis.sum() < 1600) or (wall and deep < -.22):
            bad[s] |= q
            rr, cc = np.nonzero(vis)
            pits.append([round(float(v), 2) for v in (X0+(s[1].start+cc.mean()+.5)*S, Z0+(s[0].start+rr.mean()+.5)*S, vis.sum()/4, deep, wall)])
    bad = nd.binary_dilation(bad, disk(1.)) & ~works
    # and narrow holes in paving or lawn that 2016 does not have, works or not
    cl25, cl16 = par(f_close, f0, r=2.5), par(f_close, n0(T16), r=2.5)
    hole = fin & (paved | lawn) & (cl25-f0 > .15) & ~(fin16 & (cl16-T16 > .08)) & (bd > .5)
    bad |= nd.binary_dilation(hole, disk(.75))
    why[bad] = 4
    for p in SET['fill']:                        # looked at one by one
        q = region(p) & has
        bad |= q
        why[q] = 5
    hold9 = nd.binary_dilation(struct, disk(1.))
    why[hold9] = 9
    say('pits', len(pits))

    # --- objects of the model that carry the level (landings, steps, decks) or hide the ground (planters, walls)
    big = nd.binary_opening((n0(r) > .12) & (bd > -.5), disk(.5))
    lab, n = nd.label(big)
    plat = np.full(SHAPE, np.nan, 'f4')
    land, hide = np.zeros(SHAPE, bool), np.zeros(SHAPE, bool)
    plates, gap = [], T25-st
    for i, s in enumerate(nd.find_objects(lab), 1):
        q = lab[s] == i
        area = q.sum()/4
        touch = area >= 6 and np.abs(bd[s][q]).min() < .75 and np.mean(works[s][q]) < .5
        u = gap[s][q & fin[s] & ~bad[s] & (bd[s] > .8)]
        u = u[np.isfinite(u)]
        if len(u) < 8:
            if touch:
                plat[s] = np.where(q, 0, plat[s])
                land[s] |= q
            else:
                hide[s] |= q
            continue
        m = float(np.median(u))
        v = 1.4826*float(np.median(np.abs(u-m)))
        if v >= .12:                             # stairs: the level that most cells agree on
            c_ = np.arange(-.3, .301, .02)
            n_ = np.array([np.mean(np.abs(u-c) < .1) for c in c_])
            if n_.max() >= .35:
                m, v = float(c_[n_.argmax()]), .1
        good = area >= 6 and len(u) >= 12 and v < .12 and abs(m) < .3 and np.mean(bd[s][q] > .8) > .5
        door = touch and (not good or m < .05)
        if good or door:
            plat[s] = np.where(q, 0. if door else m, plat[s])
        if door:
            land[s] |= q
        else:
            hide[s] |= q
        if area >= 25:
            rr, cc = np.nonzero(q)
            plates.append([round(X0+(s[1].start+cc.mean()+.5)*S, 1), round(Z0+(s[0].start+rr.mean()+.5)*S, 1), round(area), round(m, 2), 'stays, touches a building' if door else 'follows' if good else 'not seen'])
    near = dist(big) <= 4.
    m0 = np.where(has, mod, n0(T16))
    steep = ((par(f_range, m0, n=7) > 1.3) | (par(f_range, f0, n=7) > 1.3)) & near
    steep = dist(steep) <= 1.25
    raw = np.where(fin & has, T-mod-np.clip(n0(r), 0, .12), np.nan)
    rw = np.where(np.isfinite(raw), raw, 0).astype('f4')
    jump = (par(f_range, par(f_median, rw, n=3), n=7) > .6) & ~works & (bd < 8)
    level = paved & (par(f_range, f0, n=5) < .3) & (par(f_range, rw, n=5) < .15) & (np.abs(rw) < .25)
    steep |= jump & ~level
    why[nd.binary_dilation(big, disk(.5))] = 6
    why[steep] = 7
    why[land] = 8
    invalid = ~fin | (bd < 1.5) | bad | hold9 | hide | car | steep | nd.binary_dilation(hide, disk(.6)) | ~has | water
    # At a kerb the survey (1 m) shows a slope where the page has an edge: one change for both sides keeps the edge
    road = np.isin(kind, ROAD)
    d_, e_ = dist(road), dist(~road & has)
    invalid |= (d_ > 0) & (d_ <= .8) | (e_ > 0) & (e_ <= .8)
    invalid &= ~np.isfinite(plat) | (bd < .5)
    say('objects', n, 'walls and steep edges')

    # --- smoothing inside one kind of surface
    cls = np.select([np.isin(kind, ROAD), np.isin(kind, WALK), lawn, bed], [1, 2, 3, 4], 5).astype('u1')
    val = fin & ~invalid & np.isfinite(T)
    Ts = par(f_smooth, np.where(val, T, 0).astype('f4'), val & (rim > 0), cls, margin=8, band=256)
    Ts = np.where(rim > 0, Ts, T)
    say('smoothed')

    # --- change of the surface people stand on
    rs = np.where((r > -.05) & (r <= .12), r, np.nan)
    m_ = np.isfinite(rs)
    w_ = nd.uniform_filter(m_.astype('f4'), 5)
    rs = np.where(w_ > .1, nd.uniform_filter(np.where(m_, rs, 0), 5)/np.maximum(w_, 1e-9), 0).astype('f4')
    D = (Ts-(mod+rs)).astype('f4')
    D = np.where(np.isfinite(plat), plat, D)
    V = np.isfinite(D) & ~(invalid & ~np.isfinite(plat))
    D0 = fill(np.where(V, D, 0), V)
    # beside a wall: the change goes on, but the level found 1.5 m outside is not left by more than 15 cm
    band = (bd > 0) & (bd < 1.5) & has & ~hide
    y = mod+rs
    far, Tn = nearest(V & (bd >= 1.5), np.where(V, y+D, 0).astype('f4'))
    lim = band & (far < 2.2) & ~np.isfinite(plat) & ~steep
    c = np.where(works, 1., .12)
    D1 = np.where(lim, D0+np.clip(np.clip(y+D0, Tn-.15, Tn+.15)-(y+D0), -c, c), D0)
    known = V | lim
    D1 = fill(np.where(known, D1, 0), known)
    D1 = np.where(V, D1, nd.gaussian_filter(D1, 1.)).astype('f4')
    # in the woods the surveys scatter by decimetres from metre to metre: only the broad shape is taken
    wood = np.isin(kind, WOOD) & has
    m = nd.gaussian_filter(wood.astype('f4'), 5)
    wd = nd.gaussian_filter(np.where(wood, np.clip(D1, -4, 4), 0), 5)/np.maximum(m, 1e-3)
    q = smoothstep(dist(~wood)/4)
    D1 = np.where(wood, D1*(1-q)+wd*q, D1).astype('f4')
    why[(why == 0) & (bd <= 0)] = 1
    why[(why == 0) & band] = 2
    # beside buildings newer than 2016 the level is carried in, not the change: the old ground has another shape there
    if newer.any():
        w = smoothstep((8-far_new)/4)
        q = V & (far_new < 40)
        Lv = fill(np.where(q, y+D1, 0).astype('f4'), q)
        D1 = np.where(has & ~V & (w > 0), D1*(1-w)+(Lv-n0(y))*w, D1)
    D1 = np.where(has, D1, 0)
    save('wanted', D1.astype('f4'))
    save('works', works)
    save('rs', rs)
    save('why0', why)
    save('steep', steep)
    np.savez_compressed(W/'parts.npz', veg=veg, struct=struct, car=car, bad=bad, hide=hide, land=land, hu=hu, guess16=guess16)
    (W/'build.json').write_text(json.dumps(dict(pits=pits, plates=plates)))
    say('wanted change done')


if __name__ == '__main__':
    with ProcessPoolExecutor(2) as POOL:
        main()
