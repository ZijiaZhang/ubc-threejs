"""Hold polygons for flights and walls of the lists where the ground would get worse than
today. Each place is tried four ways on the grid: follow the change, present ground (0),
one value for the whole piece, and the broad change (blurred by some metres, so that the
ground keeps the shape it has today). The one with the least worse ground wins, then the
one closest to the survey. Writes w/regions.json.  python hold.py [tiles]"""
import warnings
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from scipy import ndimage as nd
import shapely as sh
from lib import *
from bulk import STEP
from worse import whole, steep, flag, HARD, X0, Z0

warnings.filterwarnings('ignore', category=RuntimeWarning)
FAR = 14.                                  # metres looked at around a region


def shapes():
    """what the lists say, as polygons: id -> (kind, polygon of flight or wall)"""
    out = {}
    F = lines()
    for r in rows('flights.csv'):
        f = F[r['id']]
        half = min(max(float(f.get('old_width') or 2)/2, .8), 5.)
        L = sh.LineString(f['line'])
        if r['foot_x'] and r['top_x'] and (r['foot_x'], r['foot_z']) != (r['top_x'], r['top_z']):
            a, b = sorted(L.project(sh.Point(float(r[k+'_x']), float(r[k+'_z']))) for k in ('foot', 'top'))
            from shapely.ops import substring
            L = substring(L, max(a-.75, 0), min(b+.75, L.length))
        out[r['id']] = (r['in_model'], L.buffer(half, cap_style='flat'))
    for r in rows('walls.csv'):
        if r['x0']:
            out[r['id']] = ('wall '+r['upright_in_model'], sh.LineString([(float(r['x0']), float(r['z0'])), (float(r['x1']), float(r['z1']))]).buffer(1.5))
    return out


def smooth_mix(F, mask, V, reach):
    d = nd.distance_transform_edt(~mask)*STEP
    w = smooth(1-d/reach)
    return F*(1-w)+V*w


def tries(a):
    """a: window arrays around one region"""
    k, y0, F, raw, kind, mask, broad = a
    ok = np.isfinite(y0)
    F = np.nan_to_num(F)
    s0 = steep(y0)
    at = mask & ok
    if not at.any():
        return None
    near = nd.distance_transform_edt(~mask)*STEP < 10
    hard = np.isin(kind, HARD)
    open_ = kind < 250
    val = float(np.median(F[at & open_])) if (at & open_).any() else 0.
    res = {}

    def judge(name, C, extra):
        s1 = steep(y0+C)
        m = flag(s0, s1, kind) & near
        e = np.abs(C-raw)[near & open_ & ok]
        res[name] = dict(worse=round(float((m & hard).sum()/4+.35*(m & ~hard).sum()/4), 2), paved=round(float((m & hard).sum()/4), 2), soft=round(float((m & ~hard).sum()/4), 2),
                         inside=round(float((m & at).sum()/4), 2), steepest=round(float(np.nanmax(np.where(at & open_, s1, 0))), 2), off=round(float(e.mean()), 3), **extra)
    judge('follow', F, {})
    for name, v in (('zero', 0.), ('piece', val)):
        r = float(np.clip(1.2+np.abs(F[at]-v).max()/.075, 1.5, 12.))
        judge(name, smooth_mix(F, mask, v, r), dict(value=round(v, 3), reach=round(r, 2)))
    for q, B in broad.items():
        judge('broad'+q, smooth_mix(F, mask, np.nan_to_num(B), 2.5), dict(value='broad', blur=float(q), reach=2.5))
    judge0 = np.nanmax(np.where(at & open_, s0, 0))
    return k, dict(was=round(float(judge0), 2), tries=res)


def main():
    A = whole(*(sys.argv[1:2] or ['tiles']))
    y0, F, kind = A['y0'], np.nan_to_num(A['c']), A['kind']
    raw = nd.gaussian_filter(np.nan_to_num(A['raw']), .5)
    m = flag(steep(y0), steep(A['y1']), kind)
    m[kind == 254] = False
    broad = {str(s): nd.gaussian_filter(F, s/STEP, truncate=2.5).astype('f4') for s in (2., 3.5)}
    lab, n = nd.label(nd.binary_dilation(m, iterations=1), np.ones((3, 3)))
    size = np.r_[0, nd.sum(m, lab, np.arange(1, n+1))/4]
    SH = shapes()
    h, w = y0.shape
    mask = np.zeros(m.shape, bool)
    used = {}
    for k, (what, g) in SH.items():
        b = g.buffer(.75).bounds
        i0, j0, i1, j1 = int((b[0]-X0)/STEP), int((b[1]-Z0)/STEP), int((b[2]-X0)/STEP)+2, int((b[3]-Z0)/STEP)+2
        if i0 < 0 or j0 < 0 or i1 > w or j1 > h:
            continue
        s = slice(j0, j1), slice(i0, i1)
        X, Z = np.meshgrid(X0+(np.arange(i0, i1)+.5)*STEP, Z0+(np.arange(j0, j1)+.5)*STEP)
        on = sh.intersects_xy(g.buffer(.75), X, Z)
        hit = np.unique(lab[s][on & (lab[s] > 0)])
        hit = hit[size[hit] >= .75]
        if not len(hit):
            continue
        used[k] = hit
        core = on & sh.intersects_xy(g, X, Z)
        mask[s] |= core
        # the worse ground of the place itself, not a whole hillside
        far = slice(max(j0-16, 0), j1+16), slice(max(i0-16, 0), i1+16)
        X, Z = np.meshgrid(X0+(np.arange(far[1].start, far[1].start+lab[far].shape[1])+.5)*STEP, Z0+(np.arange(far[0].start, far[0].start+lab[far].shape[0])+.5)*STEP)
        mask[far] |= np.isin(lab[far], hit) & sh.intersects_xy(g.buffer(4), X, Z)
    mask = nd.binary_closing(np.pad(mask, 4), iterations=2)[4:-4, 4:-4]
    mask = nd.binary_dilation(mask, iterations=1) & (kind != 254)
    reg, n = nd.label(mask, np.ones((3, 3)))
    box = nd.find_objects(reg)
    who = {}
    for k, (what, g) in SH.items():
        if k not in used:
            continue
        b = g.bounds
        i0, j0, i1, j1 = int((b[0]-X0)/STEP), int((b[1]-Z0)/STEP), int((b[2]-X0)/STEP)+2, int((b[3]-Z0)/STEP)+2
        X, Z = np.meshgrid(X0+(np.arange(i0, i1)+.5)*STEP, Z0+(np.arange(j0, j1)+.5)*STEP)
        for r in np.unique(reg[j0:j1, i0:i1][sh.intersects_xy(g, X, Z)]):
            if r:
                who.setdefault(int(r), []).append(k)
    p = int(FAR/STEP)
    jobs = []
    for k in who:
        b = box[k-1]
        s = tuple(slice(max(q.start-p, 0), min(q.stop+p, t)) for q, t in zip(b, (h, w)))
        jobs.append((k, y0[s], F[s], raw[s], kind[s], reg[s] == k, {q: v[s] for q, v in broad.items()}))
    with ProcessPoolExecutor(2) as ex:
        R = [r for r in ex.map(tries, jobs, chunksize=8) if r]
    out = []
    for k, r in R:
        T = r['tries']
        best = min(T, key=lambda q: (round(T[q]['worse']/.75), {'follow': 0, 'broad2.0': 1, 'broad3.5': 2, 'piece': 3, 'zero': 4}[q]))
        j, i = np.nonzero(reg[box[k-1]] == k)
        x, z = X0+(i+box[k-1][1].start+.5)*STEP, Z0+(j+box[k-1][0].start+.5)*STEP
        out.append(dict(region=k, ids=who[k], x=round(float(x.mean()), 1), z=round(float(z.mean()), 1), cells=len(x), best=best, **r))
    np.savez_compressed(W/'regions.npz', reg=reg.astype('i4'))
    (W/'regions.json').write_text(json.dumps(out))
    print(len(used), 'flights and walls with worse ground,', len(out), 'regions,', sum(r['cells'] for r in out)/4, 'm2')
    for q in ('follow', 'zero', 'piece', 'broad2.0', 'broad3.5'):
        print(q.ljust(9), 'best at', sum(r['best'] == q for r in out), '; worse paving', round(sum(r['tries'][q]['paved'] for r in out)), 'soft', round(sum(r['tries'][q]['soft'] for r in out)),
              '; mean distance from the survey', round(float(np.average([r['tries'][q]['off'] for r in out], weights=[r['cells'] for r in out])), 3), '; regions with no worse ground left', sum(r['tries'][q]['worse'] < .75 for r in out))
    b = [r['tries'][r['best']] for r in out]
    print('best of each: worse paving', round(sum(t['paved'] for t in b)), 'soft', round(sum(t['soft'] for t in b)), 'off', round(float(np.average([t['off'] for t in b], weights=[r['cells'] for r in out])), 3))


if __name__ == '__main__':
    main()
