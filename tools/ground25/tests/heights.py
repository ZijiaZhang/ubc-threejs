"""Number checks of an area, from the files alone: paving under soil, gaps and
steps between pieces, slopes and heights against the raw survey, things that
float or sink, walls, doors.        python heights.py A <run folder>

Every square of 64 m is looked at from above on a raster of 6.25 cm, ground,
objects and buildings of both states. A corner has the same place in plan and the
same triangles in both states, so each point keeps its triangle and only the
height differs."""
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from lib import *

SIDE, N = 64., 1024
ST = SIDE/N
GONE = -3.                    # a corner lowered by more than this belongs to a thing that was taken out
# beds: planted beds and gravel; wild: ground without a surface of its own, woods and slopes
KINDS = dict(roads=ROADS, walks=WALKS, beds=BEDS, green=GREEN, wild=(1,))
EDGES = np.r_[0, np.linspace(.001, .4, 400), .5, .75, 1, 2, 5, 99]


def lift(x, z):
    """What is added to the raw survey: map/lift.npy, a slow field, or one number"""
    M = Path(SET['data'])/'map'
    if (M/'lift.npy').is_file():
        g = json.loads((M/'grid.json').read_text(encoding='utf8'))
        c = g['corner'] if isinstance(g['corner'], list) else (g['corner']['x'], g['corner']['z'])
        a = _lift(str(M/'lift.npy'))
        step = g['step']*round(g['shape'][0]/a.shape[0]) if a.shape[0] < g['shape'][0] else g['step']
        r = bilinear(a, *c, x, z, step)
        return np.where(np.isfinite(r), r, float(np.nanmedian(a[::16, ::16])))
    return np.full(np.shape(x), level_offset())


@lru_cache(1)
def _lift(p):
    return np.load(p)       # not mapped: the map part writes these files again


@lru_cache(40)
def tile_file(name, run):
    """one file of objects or a building: corners before, heights after, triangles, tag, piece"""
    old = Site().raw(name)
    p, ink, ns, F = prop(old)
    y = p[:, 1]
    if run:
        s = site(run)
        if name in s.changed:
            y = column(s.raw(name), 1)
    q = np.rint(p*8192).astype('i8')
    _, u = np.unique((q[:, 0]+(1 << 21))*(1 << 42)+(q[:, 1]+(1 << 20))*(1 << 21)+q[:, 2]+(1 << 20), return_inverse=True)
    u = u.ravel()
    e, m = u[F], u.max()+1
    c = connected_components(coo_matrix((np.ones(2*len(e), 'i1'), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 2]])), (m, m)), False)[1][u]
    t = p[F]
    box = np.stack([t[:, :, 0].min(1), t[:, :, 2].min(1), t[:, :, 0].max(1), t[:, :, 2].max(1)], 1)
    return t.astype('f4'), y[F].astype('f4'), ink[F[:, 0], 3], c[F[:, 0]].astype('i4'), box


@lru_cache(2)
def site(run):
    return Site(run)


def gather(box, run, m=1.):
    T, Y, tag, pc, k = [np.zeros((0, 3, 3), 'f4')], [np.zeros((0, 3), 'f4')], [np.zeros(0, 'u1')], [np.zeros(0, 'i8')], 0
    for f in props_files():
        if meets(f, box, m):
            t, y, g, c, b = tile_file(f[0], run)
            i = np.flatnonzero((b[:, 0] < box[2]+m) & (b[:, 2] > box[0]-m) & (b[:, 1] < box[3]+m) & (b[:, 3] > box[1]-m))
            T.append(t[i]), Y.append(y[i]), tag.append(g[i]), pc.append(c[i].astype('i8')+k)
            k += int(c.max(initial=0))+1
    S = [np.zeros((0, 3, 3), 'f4')]
    for f in shell_files():
        if meets(f, box, m):
            t, *_ = tile_file(f[0], None)
            t = t+np.array(f[5], 'f4')
            S.append(t[cut(t, box, m)])
    return np.concatenate(T), np.concatenate(Y), np.concatenate(tag), np.concatenate(pc), np.concatenate(S)


def built(box, run, m=1.):
    """Triangles of the objects that a run adds, only what one can stand on or see from above"""
    T, g = [np.zeros((0, 3, 3))], [np.zeros(0, 'u1')]
    for f in built_files(run):
        if meets(f, box, m):
            p, ink, _, F = prop(site(run).raw(f[0]))
            t = p[F].astype('f8')
            k = cut(t, box, m)
            T.append(t[k]), g.append(ink[F[:, 0], 3][k])
    return np.concatenate(T), np.concatenate(g)


def tile(job):
    warnings.filterwarnings('ignore')
    x0, z0, run, work, area = job
    box = (x0, z0, x0+SIDE, z0+SIDE)
    G = {k: np.load(Path(work)/f'g_{k}.npy', mmap_mode='r') for k in ('a', 'b', 'kind', 'box')}
    m = np.flatnonzero((G['box'][:, 0] < box[2]+1) & (G['box'][:, 2] > box[0]-1) & (G['box'][:, 1] < box[3]+1) & (G['box'][:, 3] > box[1]-1))
    ga, gb, kind = G['a'][m].astype('f8'), G['b'][m].astype('f8'), G['kind'][m]
    P, Y, tag, pc, S = gather(box, run)
    # Hedges and climbers are nothing to stand on and hide what lies below
    solid = ~np.isin(tag >> 4 & 3, (1, 2))
    P, Y, tag, pc = P[solid], Y[solid], tag[solid], pc[solid]
    out = dict(count={}, places={}, hist={}, feet=[], still=False)
    if not len(ga):
        return out
    E, etag = built(box, run)
    if np.array_equal(ga, gb) and np.array_equal(P[:, :, 1], Y) and not len(E):
        out['still'] = True
    P, S = P.astype('f8'), S.astype('f8')
    Q = P.copy()
    Q[:, :, 1] = Y
    P0 = P, Q, S, pc, tag
    D = Down(ga)
    C = out['count']

    def places(name, mask, value, least=0., join=3):
        j, i = np.nonzero(mask)
        q = [p for p in patches(mask, ST, x0, z0, value, join) if p[0] >= least] if len(j) else []
        out['places'][name] = q[:60]

    # heights and slopes on a grid of 0.25 m with a margin for the slope over 1 m
    s = .25
    X, Z = np.meshgrid(np.arange(x0-.5+s/2, x0+SIDE+.5, s), np.arange(z0-.5+s/2, z0+SIDE+.5, s))
    x, z = X.ravel(), Z.ravel()
    a, h = D.at(x, z, ga[:, :, 1])
    b = np.full(len(a), np.nan)
    ok = h >= 0
    b[ok] = (gb[h[ok]][:, :, 1]*D.weights(h[ok], x[ok], z[ok])).sum(1)
    raw = survey(x, z)
    ref = raw+lift(x, z)
    a, b, ref, raw = (v.reshape(X.shape) for v in (a, b, ref, raw))
    k = np.where(h >= 0, kind[np.maximum(h, 0)], 255).reshape(X.shape)
    X1, Z1 = X[2:-2, 2:-2], Z[2:-2, 2:-2]
    c = np.s_[2:-2, 2:-2]
    w = np.load(Path(work)/'mask.npy', mmap_mode='r')       # 1: building or its rim, 2: pit or heap of 2025, 4: outside the area
    w0 = json.loads((Path(work)/'mask.json').read_text())
    M = w[np.floor((Z1-w0[1])/.5).astype(int), np.floor((X1-w0[0])/.5).astype(int)]
    free = (M == 0) & np.isfinite(a[c]+b[c]+ref[c])
    if len(E):                                              # steps and walls that were built, with the slope over 1 m around them
        SE = Down(E)
        h = SE.hit(x, z, np.nan_to_num(b.ravel())+6)
        y = np.full(len(x), -1e9)
        y[h >= 0] = (E[h[h >= 0]][:, :, 1]*SE.weights(h[h >= 0], x[h >= 0], z[h >= 0])).sum(1)
        free &= ~nd.binary_dilation((y > np.nan_to_num(b.ravel())-.02).reshape(X.shape), iterations=2)[c]
    for n, ks in KINDS.items():
        q = free & np.isin(k[c], ks)
        out['hist'][n] = np.stack([np.histogram(np.abs(v[c]-ref[c])[q], EDGES)[0] for v in (a, b)])
    # The offset seen here, on open paving that is flat in the survey
    flat = free & np.isin(k[c], ROADS+WALKS) & (np.abs(raw-nd.uniform_filter(np.nan_to_num(raw), 9))[c] < .03)
    out['offset'] = np.histogram((a-raw)[c][flat], np.arange(-.5, .5, .005))[0]
    worse = free & (np.abs(b-ref)[c] > np.abs(a-ref)[c]+.05) & (np.abs(b-ref)[c] > .08)
    C['farther from the survey than before by over 5 cm, m2'] = worse.sum()*s*s
    out['places']['farther from the survey than before'] = [(p[0], p[1], p[2], p[3], p[4]) for p in patches(worse, s, x0, z0, (b-ref)[c]) if p[0] > 2][:20]
    d = lambda v: np.hypot((v[2:-2, 4:]-v[2:-2, :-4]), (v[4:, 2:-2]-v[:-4, 2:-2]))
    sa, sb, sr = d(a), d(b), d(ref)
    for n, ks in KINDS.items():
        q = free & np.isin(k[c], ks) & np.isfinite(sa+sb+sr)
        C[f'{n}, m2'] = q.sum()*s*s
        for t in (.08, .2, .3):
            C[f'{n} steeper than {t:.0%}: before, m2'] = C.get(f'{n} steeper than {t:.0%}: before, m2', 0)+(q & (sa > t)).sum()*s*s
            C[f'{n} steeper than {t:.0%}: after, m2'] = (q & (sb > t)).sum()*s*s
            C[f'{n} steeper than {t:.0%}: survey, m2'] = (q & (sr > t)).sum()*s*s
        e = q & (sb > np.maximum(sa, sr)+.10) & (sb > .12)
        # As steep as the survey, but no longer the way one walked: in truth there may be steps or a wall
        e2 = q & ~e & (sb > sa+.10) & (sb > .20)
        for name, e in ((f'{n} steeper than before and than the survey by 10 points', e), (f'{n} newly steep like the survey', e2)):
            C[name+', m2'] = e.sum()*s*s
            out['places'][name] = [(p[0], p[1], p[2], p[3], p[4], float(np.nanmedian(sa[r])), float(np.nanmedian(sr[r]))) for p in patches(e, s, x0, z0, sb) for r in [(np.hypot(X1-p[1], Z1-p[2]) < max(.5, np.sqrt(p[0]))) & e] if r.any()][:40]
    # bumps of paving over 0.5 m
    hump = lambda v: np.abs(v-(np.roll(v, 2, 0)+np.roll(v, -2, 0)+np.roll(v, 2, 1)+np.roll(v, -2, 1))/4)[c]
    hard = nd.binary_erosion(np.isin(k, ROADS+WALKS), iterations=2)[c] & free
    ha, hb = hump(a), hump(b)
    C['paving bumps over 2 cm: before, m2'], C['paving bumps over 2 cm: after, m2'] = (hard & (ha > .02)).sum()*s*s, (hard & (hb > .02)).sum()*s*s
    out['places']['new bump in paving'] = [p for p in patches(hard & (hb > ha+.025), s, x0, z0, hb) if p[0] >= .25][:20]
    if out['still']:
        return out

    # The raster, only where there are objects or buildings near the ground and something moves (squares of 0.5 m)
    f = lambda v: np.nan_to_num(v)
    top = max(ga[:, :, 1].max(), gb[:, :, 1].max())+.7
    i, j, l = P[:, :, 1].min(1) < top, S[:, :, 1].min(1) < top, np.zeros((130, 130))
    P, Q, S, pc, tag = P[i], Q[i], S[j], pc[i], tag[i]
    def cover(t, l):
        x_, z_ = (np.clip(np.stack([v.min(1), v.max(1)]), o-.5, o+SIDE)-o for v, o in ((t[:, :, 0], x0), (t[:, :, 2], z0)))
        (i0, i1), (j0, j1) = np.floor(x_*2).astype(int)+1, np.floor(z_*2).astype(int)+1
        for j, i, v in ((j0, i0, 1), (j1+1, i0, -1), (j0, i1+1, -1), (j1+1, i1+1, 1)):
            np.add.at(l, (np.minimum(j, 129), np.minimum(i, 129)), v)
        return l.cumsum(0).cumsum(1)[1:129, 1:129] > .5
    things = cover(np.concatenate([P, S, E]), l)
    d = np.abs(f(b-a))[2:-2, 2:-2]
    move = nd.maximum_filter(np.maximum.reduce([d[::2, ::2], d[1::2, ::2], d[::2, 1::2], d[1::2, 1::2]]), 3) > 5e-4
    move |= cover(P[np.abs(Q-P)[:, :, 1].max(1) > 5e-4], np.zeros((130, 130)))
    move |= cover(E, np.zeros((130, 130)))
    act = np.repeat(np.repeat(things & move, N//128, 0), N//128, 1).ravel()
    out['looked'] = float(act.mean())
    X, Z = np.meshgrid(x0+(np.arange(N)+.5)*ST, z0+(np.arange(N)+.5)*ST)
    act = np.flatnonzero(act)
    if not len(act):
        act = np.arange(4)
    x, z = X.ravel()[act], Z.ravel()[act]
    def full(v, none=np.nan):
        r = np.full(N*N, none, v.dtype)
        r[act] = v
        return r.reshape(N, N)
    A, B = np.concatenate([P, S, ga]), np.concatenate([Q, S, gb, E])
    typ = np.r_[np.full(len(P), 1, 'u1'), np.full(len(S), 2, 'u1'), np.zeros(len(ga), 'u1'), np.full(len(E), 1, 'u1')]
    tg, piece = np.r_[tag, np.zeros(len(S)+len(ga), 'u1'), etag], np.r_[pc, np.full(len(S)+len(ga)+len(E), -1)]
    g0, h = D.at(x, z, ga[:, :, 1])
    ok = h >= 0
    wt = D.weights(h[ok], x[ok], z[ok])
    g1 = np.full(len(x), np.nan)
    g1[ok] = (gb[h[ok]][:, :, 1]*wt).sum(1)
    SA, SB = Down(A), Down(B)
    ha = SA.hit(x, z, f(g0)+.6)
    ha[~ok] = -1
    o = ha >= 0
    wt = SA.weights(ha[o], x[o], z[o])
    ya, mv, yb = (np.full(len(x), np.nan) for _ in range(3))
    ya[o], mv[o] = (A[ha[o]][:, :, 1]*wt).sum(1), (B[ha[o]][:, :, 1]*wt).sum(1)
    hb = SB.hit(x, z, f(g1)+.6)
    hb[~ok] = -1
    o = hb >= 0
    wt, y0 = SB.weights(hb[o], x[o], z[o]), np.full(len(x), np.nan)
    yb[o], y0[o] = (B[hb[o]][:, :, 1]*wt).sum(1), (np.concatenate([A, np.full(E.shape, np.nan)])[hb[o]][:, :, 1]*wt).sum(1)
    n = np.cross(A[:, 1]-A[:, 0], A[:, 2]-A[:, 0])
    up = np.abs(n[:, 1])/np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    ta, tb = full(np.where(ha >= 0, typ[ha], 9), 9), full(np.where(hb >= 0, typ[hb], 9), 9)
    pa, na, tt = full(piece[ha], -5), full(up[ha], 0), full(tg[ha], 6) & 15
    kd = full(np.where(h >= 0, kind[np.maximum(h, 0)], 255), 255)
    fresh = full(hb >= len(A), False)                       # something built lies on top
    g0, g1, ya, mv, yb, y0 = map(full, (g0, g1, ya, mv, yb, y0))
    box_a = AREAS[area]
    ins = (X >= box_a[0]) & (X < box_a[2]) & (Z >= box_a[1]) & (Z < box_a[3])
    a2 = ST*ST
    on = ins & (ta == 1) & (na > .9) & (tt != 6)
    # A run takes a thing out by sinking it several metres
    gone = (ta == 1) & (mv-ya < GONE)
    C['objects taken out, m2'] = (gone & ins).sum()*a2
    places('object taken out', gone & ins, ya-g0, .05)
    on &= ~gone
    thin = on & (ya-g0 > -.001) & (ya-g0 < .08) & ~fresh
    C['thin paving, m2'] = thin.sum()*a2
    bury = thin & (tb == 0) & (g1 > mv+5e-4)
    C['thin paving newly under soil, m2'], C['thin paving newly under soil by over 5 mm, m2'] = bury.sum()*a2, (bury & (g1 > mv+.005)).sum()*a2
    places('thin paving newly under soil by over 5 mm', bury & (g1 > mv+.005), g1-mv)
    low = thin & ((mv-g1)-(ya-g0) > .01)
    C['thin paving over 1 cm higher above the soil than before, m2'], C['... over 3 cm, m2'] = low.sum()*a2, (thin & ((mv-g1)-(ya-g0) > .03)).sum()*a2
    # That gap shows only where the soil beside it is open
    side = low & nd.binary_dilation((tb == 0) & np.isfinite(g1), np.ones((3, 3)))
    C['open edge of paving over 1 cm higher than before, m'] = side.sum()*ST
    places('open edge of paving over 1 cm higher above the soil', side, (mv-g1)-(ya-g0), .02)
    fl = ins & (ta == 2) & (na > .9)
    C['building floors and steps near the ground, m2'] = fl.sum()*a2
    e = fl & (tb == 0) & (g1 > mv+.005)
    C['building floors and steps newly under soil by over 5 mm, m2'] = e.sum()*a2
    places('building floor or step newly under soil by over 5 mm', e, g1-mv)
    e = ins & on & ~thin & (tb == 0) & (g1 > mv+.005)
    C['other objects newly under soil, m2'] = e.sum()*a2
    places('other object newly under soil', e, g1-mv, .02)
    e = ins & np.isin(tb, (1, 2)) & (yb-g1 > .02) & (y0 < g0+.002)
    C['came out of the soil by over 2 cm, m2'] = e.sum()*a2
    places('came out of the soil', e, yb-g1, .05)
    # joints between two level pieces at one height before; the change itself may slope, so its slope on both sides is taken off
    level = (on | ins & (ta == 0) & np.isin(kd, ROADS+WALKS+(10,))) & ~fresh & ~gone
    dy, J, V = mv-ya, np.zeros(X.shape, bool), np.zeros(X.shape)
    total = 0
    for ax in (0, 1):
        t = lambda v, i: np.take(v, range(i, N-3+i), ax)
        q = t(level, 0) & t(level, 1) & t(level, 2) & t(level, 3) & (t(pa, 1) != t(pa, 2)) & (np.abs(t(ya, 1)-t(ya, 2)) < .012)
        j = np.abs(t(dy, 2)-t(dy, 1)-(t(dy, 1)-t(dy, 0)+t(dy, 3)-t(dy, 2))/2)
        total += q.sum()*ST
        i = [slice(None)]*2
        i[ax] = slice(1, N-2)
        i = tuple(i)
        J[i] |= q & (j > .01)
        V[i] = np.maximum(V[i], np.where(q, j, 0))
    C['joints between pieces, m'], C['joints that opened by over 1 cm, m'], C['joints that opened by over 2 cm, m'] = total, J.sum()*ST, (J & (V > .02)).sum()*ST
    places('joint that opened by over 1 cm', J, V, join=4)

    # things and what they stand on: the lowest corner of every piece in each square of 0.25 m
    P, Q, S, pc, tag = P0
    if len(P):
        c, q = P.reshape(-1, 3), np.repeat(pc, 3)
        dd = (Q-P)[:, :, 1].ravel()
        # Only finishes one can walk on: the thin cover of others (tags 7 and up but 11) would count twice
        m = np.flatnonzero(np.repeat(((tag & 15) < 7) | ((tag & 15) == 11), 3) & (c[:, 0] >= x0) & (c[:, 0] < x0+SIDE) & (c[:, 2] >= z0) & (c[:, 2] < z0+SIDE))
        near = move[np.floor((c[m, 2]-z0)*2).astype(int), np.floor((c[m, 0]-x0)*2).astype(int)]
        m = m[near & (c[m, 1] < top) | (np.abs(dd[m]) > 5e-4)]
        # What stands on roofs and upper floors only if it moves itself
        full = np.concatenate([P, S, ga])
        if len(full) > len(A) and (c[m, 1] > top-.6).any():
            own = np.r_[pc, np.full(len(S), -1), np.full(len(ga), -2)]
            moves, A = np.concatenate([(Q-P)[:, :, 1], np.zeros((len(S), 3)), gb[:, :, 1]-ga[:, :, 1]]), full
            SA = Down(A)
        else:
            own, moves = np.where(typ == 1, piece, np.where(typ == 2, -1, -2))[:len(A)], (B[:len(A)]-A)[:, :, 1]
        c, q, dd = c[m], q[m], dd[m]
        key = (q << 20)+(np.floor((c[:, 0]-x0)*4).astype('i8') << 10)+np.floor((c[:, 2]-z0)*4).astype('i8')
        o = np.lexsort((c[:, 1], key))
        o = o[np.r_[True, key[o][1:] != key[o][:-1]]] if len(o) else o
        c, q, dd = c[o], q[o], dd[o]
        high = np.full(int(pc.max())+1, -1e9)
        np.maximum.at(high, pc, P[:, :, 1].max(1))
        y, best, bd, bo = c[:, 1]+.03, np.full(len(c), np.inf), np.zeros(len(c)), np.full(len(c), -9)
        live = np.arange(len(c))
        for _ in range(6):
            h = SA.hit(c[live, 0], c[live, 2], y[live])
            live, h = live[h >= 0], h[h >= 0]
            if not len(live):
                break
            wt = SA.weights(h, c[live, 0], c[live, 2])
            hy, hd = (A[h][:, :, 1]*wt).sum(1), (moves[h]*wt).sum(1)
            g = c[live, 1]-hy
            use = (own[h] != q[live]) & (np.abs(g) < np.abs(best[live]))
            best[live[use]], bd[live[use]], bo[live[use]] = g[use], hd[use], own[h[use]]
            go = hy > c[live, 1]-.06
            y[live] = np.minimum(hy, y[live])-2e-4
            live = live[go]
        gy, h = D.at(c[:, 0], c[:, 2], ga[:, :, 1])
        gd, _ = D.at(c[:, 0], c[:, 2], gb[:, :, 1]-ga[:, :, 1])
        rest = np.abs(best) < .03
        sunk = ~rest & (c[:, 1]-gy < -.03) & (c[:, 1]-gy > -1) & (high[q] > gy+.02)
        rel = np.where(rest, dd-bd, np.where(sunk, dd-gd, 0))
        inside = (c[:, 0] >= box_a[0]) & (c[:, 0] < box_a[2]) & (c[:, 2] >= box_a[1]) & (c[:, 2] < box_a[3])
        rel[~inside | ~np.isfinite(rel) | (dd < GONE)] = 0
        # What it stood on was taken out, or something was built within 1 m: does it stand on something now?
        lost = rest & (bd < GONE) | sunk & (gd < GONE)
        by = nd.binary_dilation(cover(E, np.zeros((130, 130))), iterations=2) if len(E) else np.zeros((128, 128), bool)
        by = by[np.floor((c[:, 2]-z0)*2).astype(int), np.floor((c[:, 0]-x0)*2).astype(int)]
        k = np.flatnonzero((lost | by & (np.abs(rel) > .01)) & inside & (dd >= GONE))
        if len(k):
            now = Down(np.concatenate([Q, S, gb, E]))
            y1 = c[k, 1]+dd[k]
            y, _ = now.at(c[k, 0], c[k, 2], now.t[:, :, 1], y1+.03)
            rel[k] = np.where(y1-y < .012, 0, np.where(lost[k], np.minimum(np.nan_to_num(y1-y, nan=9.99), 9.99), rel[k]))
        if len(E):                                          # what a new object covers or carries
            h = SE.hit(c[:, 0], c[:, 2], c[:, 1]+4)
            y = np.full(len(c), -1e9)
            y[h >= 0] = (E[h[h >= 0]][:, :, 1]*SE.weights(h[h >= 0], c[h >= 0, 0], c[h >= 0, 2])).sum(1)
            rel[(y > c[:, 1]-.05) | (y > c[:, 1]+dd-.02)] = 0
        C['feet of things looked at'] = int(((rest | sunk) & inside).sum())
        C['feet that left what they stand on by over 1 cm'] = int((rest & (np.abs(rel) > .01)).sum())
        C['feet in the soil that moved against it by over 2 cm'] = int((sunk & (np.abs(rel) > .02)).sum())
        e = np.where(rest, np.abs(rel) > .01, np.abs(rel) > .02)
        # x, z, height, moved against what is below (positive: up), kind of support, piece, kind of case
        out['feet'] = np.c_[c[e], rel[e], np.where(rest, np.where(bo == -2, 0, np.where(bo == -1, 2, 1)), 3)[e], q[e]].tolist()

    # walls of buildings: where does the lower edge now show, how much wall came out of the soil
    n = np.cross(S[:, 1]-S[:, 0], S[:, 2]-S[:, 0])
    l = np.linalg.norm(n, axis=1)
    T = S[(np.abs(n[:, 1]) < .3*l) & (l > 1e-6)] if len(S) else S
    if len(T):
        W = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = T[:, i], T[:, j]
            r = np.clip(np.ceil(np.hypot(b[:, 0]-a[:, 0], b[:, 2]-a[:, 2])/.08), 1, 400).astype(int)
            for v in np.unique(r):
                u = np.linspace(0, 1, v+1)[None, :, None]
                W.append((a[r == v][:, None]*(1-u)+b[r == v][:, None]*u).reshape(-1, 3))
        W = np.concatenate(W)
        W = W[(W[:, 0] >= x0) & (W[:, 0] < x0+SIDE) & (W[:, 2] >= z0) & (W[:, 2] < z0+SIDE)]
        i, j = ((W[:, 0]-x0)/.125).astype(int), ((W[:, 2]-z0)/.125).astype(int)
        lo, hi = np.full((512, 512), np.inf), np.full((512, 512), -np.inf)
        np.minimum.at(lo, (j, i), W[:, 1])
        np.maximum.at(hi, (j, i), W[:, 1])
        m0, m1 = f(g0)[1::2, 1::2], f(np.where(fresh, yb, g1))[1::2, 1::2]
        e0 = ins[::2, ::2] & np.isfinite(g0[1::2, 1::2]) & (hi > m0+.4) & (hi > m1+.4) & (lo < m0+3)
        e = e0 & (lo-m0 <= .02) & (lo-m1 > .02)
        C['wall whose lower edge newly stands over 2 cm above the soil, m'] = e.sum()*.125
        out['places']['wall edge newly above the soil'] = [p for p in patches(e, .125, x0, z0, np.where(e, lo-m1, 0)) if p[0] > .06][:30]
        e = e0 & (lo < m0-.05) & (m0-m1 > .1)
        C['wall newly free of soil by over 10 cm, m'], C['... by over 50 cm, m'] = e.sum()*.125, (e & (m0-m1 > .5)).sum()*.125
        out['places']['wall newly free of soil by over 10 cm'] = [p for p in patches(e, .125, x0, z0, m0-m1) if p[0] > .25][:30]
    return out


def door_tile(job):
    """Levels in front of the doors of one square, before and after"""
    warnings.filterwarnings('ignore')
    rows, run, work = job
    x, z = np.array([r['x'] for r in rows]), np.array([r['z'] for r in rows])
    box = (x.min()-7, z.min()-7, x.max()+7, z.max()+7)
    G = {k: np.load(Path(work)/f'g_{k}.npy', mmap_mode='r') for k in ('a', 'b', 'box')}
    m = np.flatnonzero((G['box'][:, 0] < box[2]) & (G['box'][:, 2] > box[0]) & (G['box'][:, 1] < box[3]) & (G['box'][:, 3] > box[1]))
    ga, gb = G['a'][m].astype('f8'), G['b'][m].astype('f8')
    P, Y, tag, pc, S = gather(box, run, 0)
    keep = ((tag & 15) < 7) | ((tag & 15) == 11)
    P, Q = P[keep].astype('f8'), P[keep].astype('f8')
    Q[:, :, 1] = Y[keep]
    D, SA, SB = Down(ga), Down(np.concatenate([P, S, ga])), Down(np.concatenate([Q, S, gb, built(box, run, 0)[0]]))
    t = np.arange(.1, 6.01, .1)
    out = []
    for r in rows:
        prof = []
        for off in (-.35, 0, .35):
            px, pz = r['x']+t*r['out'][0]-off*r['out'][1], r['z']+t*r['out'][1]+off*r['out'][0]
            g0, h = D.at(px, pz, ga[:, :, 1])
            g1 = np.full(len(px), np.nan)
            ok = h >= 0
            g1[ok] = (gb[h[ok]][:, :, 1]*D.weights(h[ok], px[ok], pz[ok])).sum(1)
            # Decks and landings may lie higher than the ground: look from 0.5 m above the sill where one is known
            top = max(r['threshold']+.5, -1e9) if r['threshold'] is not None else -1e9
            v = []
            for s, g in ((SA, g0), (SB, g1)):
                h = s.hit(px, pz, np.maximum(np.nan_to_num(g)+.6, np.where(t < 1.5, top, -1e9)))
                y = np.full(len(px), np.nan)
                o = h >= 0
                y[o] = (s.t[h[o]][:, :, 1]*s.weights(h[o], px[o], pz[o])).sum(1)
                v.append(np.maximum(y, np.where(np.isfinite(g), g, -1e9)))
            prof.append(v)
        a, b = (np.nanmedian([p[i] for p in prof], 0) for i in (0, 1))
        near, sill = (t > .25) & (t < 1.05), r['threshold']
        la, lb = float(np.nanmedian(a[near])), float(np.nanmedian(b[near]))
        up = lambda v: float(np.nanmax(-np.diff(v)[t[1:] < 5], initial=0))
        dn = lambda v: float(np.nanmax(np.diff(v)[t[1:] < 5], initial=0))
        out.append(dict(door=r['door'], building=r['building'], type=r['type'], x=round(float(r['x']), 1), z=round(float(r['z']), 1), sill=sill, front=[round(la, 3), round(lb, 3)],
                        change=round(float(np.nanmax(np.abs(b-a)[near], initial=0)), 3), change_3m=round(float(np.nanmax(np.abs(b-a)[t < 3], initial=0)), 3),
                        step_up=[round(up(a), 3), round(up(b), 3)], step_down=[round(dn(a), 3), round(dn(b), 3)], action=r.get('action')))
    return out


def prepare(area, run, work):
    """Ground of both states and the mask of what is not compared with the survey"""
    import shapely
    box = AREAS[area]
    t = time.time()
    g = Ground((box[0]-10, box[1]-10, box[2]+10, box[3]+10), run, work, normals=True)
    np.save(work/'g_a.npy', g.a)
    np.save(work/'g_b.npy', g.b)
    np.save(work/'g_kind.npy', g.kind)
    np.save(work/'g_box.npy', np.stack([g.a[:, :, 0].min(1), g.a[:, :, 2].min(1), g.a[:, :, 0].max(1), g.a[:, :, 2].max(1)], 1))
    # 0.5 m mask
    x0, z0 = max(box[0], g.a[:, :, 0].min())//64*64-64, max(box[1], g.a[:, :, 2].min())//64*64-64
    w, d = int((min(box[2], g.a[:, :, 0].max())+128-x0)//.5), int((min(box[3], g.a[:, :, 2].max())+128-z0)//.5)
    x, z = x0+(np.arange(w)+.5)*.5, z0+(np.arange(d)+.5)*.5
    M = np.zeros((d, w), 'u1')
    M[(z < box[1]) | (z >= box[3])] |= 4
    M[:, (x < box[0]) | (x >= box[2])] |= 4
    for _, _, s in outlines():
        if s.is_empty or s.bounds[2] < x0 or s.bounds[0] > x[-1] or s.bounds[3] < z0 or s.bounds[1] > z[-1]:
            continue
        i, j = (slice(max(0, int((a-1-o)/.5)), max(0, int((b+1-o)/.5)+1)) for a, b, o in ((s.bounds[0], s.bounds[2], x0), (s.bounds[1], s.bounds[3], z0)))
        X, Z = np.meshgrid(x[i], z[j])
        M[j, i] |= shapely.contains_xy(s.buffer(.5), X.ravel(), Z.ravel()).reshape(X.shape)
    import csv
    for r in csv.DictReader(open(Path(SET['lists'])/'small-pits-bumps-2025.csv', encoding='utf-8-sig')):
        a, b, s = float(r['x']), float(r['z']), np.sqrt(float(r['area_m2'])/np.pi)+1.5
        if x0-s < a < x[-1]+s and z0-s < b < z[-1]+s:
            i, j = (slice(max(0, int((p-s-o)/.5)), int((p+s-o)/.5)+1) for p, o in ((a, x0), (b, z0)))
            X, Z = np.meshgrid(x[i], z[j])
            M[j, i] |= np.where(np.hypot(X-a, Z-b) < s, 2, 0).astype('u1')
    keep = Path(SET['data'])/'map'/'keep.json'
    if keep.is_file():
        try:
            for r in (lambda k: k if isinstance(k, list) else next(v for v in k.values() if isinstance(v, list)))(json.loads(keep.read_text(encoding='utf8'))):
                if r.get('polygon'):
                    s = shapely.Polygon(r['polygon']).buffer(1)
                    if s.intersects(shapely.box(x0, z0, x[-1], z[-1])):
                        i, j = (slice(max(0, int((a-o)/.5)), max(0, int((b-o)/.5)+1)) for a, b, o in ((s.bounds[0], s.bounds[2], x0), (s.bounds[1], s.bounds[3], z0)))
                        X, Z = np.meshgrid(x[i], z[j])
                        M[j, i] |= np.where(shapely.contains_xy(s, X.ravel(), Z.ravel()).reshape(X.shape), 2, 0).astype('u1')
        except Exception as e:
            print('keep.json not read:', repr(e)[:90])
    np.save(work/'mask.npy', M)
    (work/'mask.json').write_text(json.dumps([x0, z0]))
    r = dict(cracks=cracks(g, built((box[0]-10, box[1]-10, box[2]+10, box[3]+10), str(run))[0]), normals=normals(g), rim=rim(g, box), moved_corners=int((g.a[:, :, 1] != g.b[:, :, 1]).sum()))
    b = np.load(TESTS/'present'/'blocks.npz')['near']
    tiles = {(int((q[0]*12.8+d)//64), int((q[1]*12.8+e)//64)) for q in b for d in (0, 12.7) for e in (0, 12.7)}
    # and every square where the ground moves
    c = g.a[(g.a[:, :, 1] != g.b[:, :, 1]).any(1)].mean(1)
    tiles |= {tuple(q) for q in np.unique(np.floor(c[:, ::2]/64).astype(int), axis=0).tolist()}
    tiles = [(i*64., j*64.) for i, j in sorted(tiles, key=lambda q: (q[0], q[1]*(1 if q[0] % 2 else -1))) if i*64 < box[2] and i*64+64 > box[0] and j*64 < box[3] and j*64+64 > box[1]]
    return tiles, r, time.time()-t


def cracks(g, E=()):
    """Corners at one place must stay at one place, within a cell and between cells. E: built objects, what they cover does not show"""
    u = g.a.reshape(-1, 3).view('u4')
    k = (u[:, 0].astype('u8')*np.uint64(0x9E3779B97F4A7C15) ^ u[:, 2].astype('u8')*np.uint64(0xC2B2AE3D27D4EB4F))+u[:, 1].astype('u8')*np.uint64(0x165667B19E3779F9)
    o = np.argsort(k, kind='stable')
    s = np.flatnonzero(np.r_[True, k[o][1:] != k[o][:-1]])
    d = (g.b.reshape(-1, 3)[:, 1].astype('f8')-g.a.reshape(-1, 3)[:, 1])[o]
    c = np.repeat(g.cell, 3)[o]
    gap = np.maximum.reduceat(d, s)-np.minimum.reduceat(d, s)
    two = np.minimum.reduceat(c, s) != np.maximum.reduceat(c, s)
    p = g.a.reshape(-1, 3)
    hidden = 0
    if len(E):
        k = np.flatnonzero(gap > 1e-3)
        q, new = p[o[s[k]]].astype('f8'), Down(E)
        top = q[:, 1]+np.maximum.reduceat(d, s)[k]
        under = np.zeros(len(k), bool)                      # beside or on it a built thing as high as the higher corner
        for a, b in ((0, 0), (.04, 0), (-.04, 0), (0, .04), (0, -.04)):
            y, _ = new.at(q[:, 0]+a, q[:, 2]+b, E[:, :, 1], top+4)
            under |= np.nan_to_num(y, nan=-1e9) > top-.02
        gap[k[under]] = 0
        hidden = int(under.sum())
    i = np.argsort(-gap)[:12]
    return dict(places=len(s), hidden_by_built=hidden, between_cells=int(two.sum()), apart_over_1mm=int((gap > 1e-3).sum()), apart_between_cells=int((gap[two] > 1e-3).sum()), most_mm=round(float(gap.max())*1000, 1),
                worst=[dict(x=round(float(p[o[s[q]], 0]), 1), z=round(float(p[o[s[q]], 2]), 1), mm=round(float(gap[q])*1000, 1)) for q in i if gap[q] > 1e-3])


def rim(g, box):
    """Corners on the outer rim of the campus ground (rim.py) have to stay"""
    R = np.load(TESTS/'present'/'rim.npy')
    R = R[(R[:, 0] >= box[0]-1) & (R[:, 0] < box[2]+1) & (R[:, 2] >= box[1]-1) & (R[:, 2] < box[3]+1)]
    a, dy = g.a.reshape(-1, 3), (g.b[:, :, 1]-g.a[:, :, 1]).ravel()
    row = lambda v: np.ascontiguousarray(v+0.).view([('', v.dtype)]*3).ravel()
    i = np.flatnonzero(dy != 0)
    i = i[np.isin(row(a[i]), row(R))] if len(R) and len(i) else i[:0]
    p, k = np.unique(a[i], axis=0, return_index=True)
    d = dy[i][k]
    o = np.argsort(-np.abs(d))[:20]
    return dict(corners=len(R), moved=len(p), most_cm=round(100*float(np.abs(d).max(initial=0)), 1), worst=[dict(x=round(float(p[j, 0]), 1), z=round(float(p[j, 2]), 1), cm=round(100*float(d[j]), 1)) for j in o])


def normals(g):
    """Angle between the stored normals and the true faces, weighted by area"""
    out = []
    n = [np.cross(v[:, 1].astype('f8')-v[:, 0], v[:, 2].astype('f8')-v[:, 0]) for v in (g.a, g.b)]
    w = np.abs(n[0][:, 1])/2
    m = (w > 1e-5) & (np.abs(n[0][:, 1]) > .5*np.linalg.norm(n[0], axis=1))
    for q, s in zip(n, (g.na, g.nb)):
        v = s[m].astype('f8').sum(1)
        v /= np.maximum(np.linalg.norm(v, axis=1), 1e-9)[:, None]
        u = q[m]/np.linalg.norm(q[m], axis=1)[:, None]
        u *= np.where((u*v).sum(1) < 0, -1, 1)[:, None]
        a = np.degrees(np.arccos(np.clip((u*v).sum(1), -1, 1)))
        out.append(round(100*float(w[m][a > 10].sum()/w[m].sum()), 2))
    return dict(area_over_10_degrees_pct=out)


def share(h, t):
    n = h.sum()
    return round(100*float(h[np.searchsorted(EDGES, t-1e-9):].sum()/n), 2) if n else None


def clusters(rows, reach=1.5):
    """Feet that lost their support, as places"""
    from scipy.spatial import cKDTree
    if not len(rows):
        return []
    q = np.array(rows)
    n = connected_components(cKDTree(q[:, [0, 2]]).sparse_distance_matrix(cKDTree(q[:, [0, 2]]), reach), False)[1]
    out = []
    for i in range(n.max()+1):
        e = q[n == i]
        v = e[np.argmax(np.abs(e[:, 3]))]
        out.append(dict(x=round(float(e[:, 0].mean()), 1), z=round(float(e[:, 2].mean()), 1), y=round(float(e[:, 1].mean()), 2), feet=len(e), pieces=len(np.unique(e[:, 5])),
                        moved_cm=[round(100*float(e[:, 3].min()), 1), round(100*float(e[:, 3].max()), 1)], on=['the ground', 'another object', 'a building', 'set into the soil'][int(v[4])]))
    return sorted(out, key=lambda r: -max(map(abs, r['moved_cm']))*np.sqrt(r['feet']))




def rooted(area, run, work):
    a, b, box = Site(), site(str(run)), AREAS[area]
    ga, gb = np.load(work/'g_a.npy', mmap_mode='r'), np.load(work/'g_b.npy', mmap_mode='r')
    D = Down(np.asarray(ga).astype('f8'))
    out = {}

    def drift(name, x, z, dy):
        g, h = D.at(x, z, (gb[:, :, 1]-ga[:, :, 1]).astype('f8'))
        e = dy-g
        ok = np.isfinite(e) & (dy > GONE)
        q = out.setdefault(name, dict(count=0, off_over_2cm=0, most_cm=0, worst=[]))
        q['count'] += int(ok.sum())
        q['taken_out'] = q.get('taken_out', 0)+int((dy <= GONE).sum())
        q['off_over_2cm'] += int((np.abs(e[ok]) > .02).sum())
        q['most_cm'] = max(q['most_cm'], round(100*float(np.abs(e[ok]).max(initial=0)), 1))
        q['worst'] += [dict(x=round(float(x[i]), 1), z=round(float(z[i]), 1), cm=round(100*float(e[i]), 1)) for i in np.argsort(-np.where(ok, np.abs(e), 0))[:6] if ok[i] and abs(e[i]) > .02]

    for c in a.json('trees/cells/index.json')['cells']+[dict(name='trunks', kind='tree', x0=-9e9, z0=-9e9, x1=9e9, z1=9e9)]:
        if c['x0'] > box[2] or c['x1'] < box[0] or c['z0'] > box[3] or c['z1'] < box[1]:
            continue
        n = f"trees/cells/{c['name']}.bin"
        p = a.raw(n)
        q = b.raw(n) if n in b.changed else p
        N_ = len(p)//35
        X = lambda r, k: np.stack([np.frombuffer(r, 'u1', N_, (5+4*k+i)*N_) for i in range(4)], 1).copy().view('<f4').ravel().astype('f8')
        x, z = X(p, 0), X(p, 2)
        m = (x >= box[0]) & (x < box[2]) & (z >= box[1]) & (z < box[3])
        if m.any():
            drift(c['kind'], x[m], z[m], (X(q, 1)-X(p, 1))[m])
    p, q = (s.json('finishes/street-lamps.json') for s in (a, b))
    p, q = (v if isinstance(v, list) else v['lamps'] for v in (p, q))
    v = np.array([(i[0], i[2], j[1]-i[1]) for i, j in zip(p, q) if box[0] <= i[0] < box[2] and box[1] <= i[2] < box[3]] or np.zeros((0, 3)))
    if len(v):
        drift('lamp', v[:, 0], v[:, 1], v[:, 2])
    for r in out.values():
        r['worst'] = sorted(r['worst'], key=lambda e: -abs(e['cm']))[:6]
    return out


def check(area, run, work):
    import ways
    t0 = time.time()
    work = Path(work)
    tiles, out, sec = prepare(area, run, work)
    rows = ways.doors(area)
    groups = {}
    for r in rows:
        groups.setdefault((int(r['x']//40), int(r['z']//40)), []).append(r)
    with ProcessPoolExecutor(JOBS) as ex:
        R = list(ex.map(tile, [(x, z, str(run), str(work), area) for x, z in tiles], chunksize=3))
        out['doors'] = [d for q in ex.map(door_tile, [(v, str(run), str(work)) for v in groups.values()], chunksize=4) for d in q]
    C = {}
    for r in R:
        for k, v in r['count'].items():
            C[k] = C.get(k, 0)+float(v)
    out['counts'] = {k: round(v, 2) for k, v in C.items()}
    out['squares'], out['squares_unchanged'] = len(tiles), sum(r['still'] for r in R)
    H = {n: sum(r['hist'][n] for r in R if r['hist']) for n in KINDS}
    out['survey'] = {n: dict(m2=round(float(h[0].sum())/16), over_5cm=[share(q, .05) for q in h], over_10cm=[share(q, .1) for q in h], over_25cm=[share(q, .25) for q in h],
                             median_cm=[round(100*float(np.interp(.5, np.cumsum(q)/max(1, q.sum()), EDGES[1:])), 1) for q in h]) for n, h in H.items()}
    o = sum(r['offset'] for r in R if r['hist'])
    out['offset'] = dict(used='map/lift.npy' if (Path(SET['data'])/'map'/'lift.npy').is_file() else level_offset(), median_here_cm=round(100*float(np.interp(.5, np.cumsum(o)/max(1, o.sum()), np.arange(-.495, .5, .005)[:len(o)])), 1), samples=int(o.sum()))
    b = AREAS[area]
    X, Z = np.meshgrid(np.linspace(b[0]+1, b[2]-1, 40), np.linspace(b[1]+1, b[3]-1, 40))
    out['offset']['added_cm'] = [round(100*float(v), 1) for v in np.nanpercentile(lift(X.ravel(), Z.ravel()), (0, 50, 100))]
    names = {n for r in R for n in r['places']}
    out['places'] = {n: [[round(v, 3) for v in q] for q in sorted((q for r in R for q in r['places'].get(n, [])), key=lambda q: -q[0])] for n in sorted(names)}
    out['feet'] = clusters([f for r in R for f in r['feet']])
    out['rooted'] = rooted(area, run, work)
    for f in ('g_a.npy', 'g_b.npy', 'g_kind.npy', 'g_box.npy', 'mask.npy', 'mask.json'):
        try:
            (work/f).unlink()
        except OSError:
            pass
    out['seconds'] = round(time.time()-t0)
    return out


if __name__ == '__main__':
    w = TESTS/'w'/f'n{sys.argv[1]}'
    w.mkdir(parents=True, exist_ok=True)
    r = check(sys.argv[1], sys.argv[2], w)
    (w/'numbers.json').write_text(json.dumps(r, indent=1))
    print(json.dumps({k: v for k, v in r.items() if k not in ('places', 'doors', 'feet')}, indent=1))
