"""Where the ground would look or walk worse than today if it took the 2025 heights as
they are. Works on the grid of bulk.py. Paving counts as worse where it gets clearly
steeper than today and steep in itself, soft ground where it becomes a bank.
Writes w/worse.json (places) and w/worse.npy (mask). python worse.py [tiles]"""
import warnings
from scipy import ndimage as nd
import shapely as sh
from lib import *
from bulk import STEP, TILE, PAD, WIN

warnings.filterwarnings('ignore', category=RuntimeWarning)
HARD = (10, 12, 13, 14, 15, 16, 17)
RULE = dict(hard=(.20, .08), soft=(.55, .20))     # steep in itself, steeper than today
X0, Z0 = WIN[:2]


def whole(name='tiles', keys=('y0', 'y1', 'c', 'm', 'raw', 'kind')):
    """the tiles joined: one array per key for the window"""
    h, w = int((WIN[3]-WIN[1])/STEP), int((WIN[2]-WIN[0])/STEP)
    out = {k: np.full((h, w), 255, 'u1') if k == 'kind' else np.full((h, w), np.nan, 'f4') for k in keys}
    p = int(PAD/STEP)
    n = int(TILE/STEP)
    for f in (W/name).glob('*.npz'):
        i, j = map(int, f.stem.split('_'))
        a, b = int((i*TILE-X0)/STEP), int((j*TILE-Z0)/STEP)
        s = slice(max(b, 0), min(b+n, h)), slice(max(a, 0), min(a+n, w))
        q = slice(p+s[0].start-b, p+s[0].stop-b), slice(p+s[1].start-a, p+s[1].stop-a)
        z = np.load(f)
        for k in keys:
            out[k][s] = z[k][q]
    return out


def steep(y):
    """slope over one metre"""
    o = np.full(y.shape, np.nan, 'f4')
    o[1:-1, 1:-1] = np.hypot(y[1:-1, 2:]-y[1:-1, :-2], y[2:, 1:-1]-y[:-2, 1:-1])
    return o


def flag(s0, s1, kind):
    hard, soft = np.isin(kind, HARD), ~np.isin(kind, HARD+(18, 20, 254, 255))
    a, b = RULE['hard'], RULE['soft']
    return hard & (s1 > a[0]) & (s1 > s0+a[1]) | soft & (s1 > b[0]) & (s1 > s0+b[1])


def main():
    A = whole(*(sys.argv[1:2] or ['tiles']))
    s0, s1 = steep(A['y0']), steep(A['y1'])
    m = flag(s0, s1, A['kind'])
    hard = np.isin(A['kind'], HARD)
    print('paving', hard.sum()/4, 'm2; worse', (m & hard).sum()/4, '; soft', (~np.isin(A['kind'], HARD+(18, 20, 254, 255))).sum()/4, 'worse', (m & ~hard).sum()/4)
    np.save(W/'worse.npy', np.packbits(m))
    lab, n = nd.label(nd.binary_closing(np.pad(m, 3), iterations=2)[3:-3, 3:-3], np.ones((3, 3)))
    idx = np.arange(1, n+1)
    ar, hd = nd.sum(m, lab, idx)/4, nd.sum(m & hard, lab, idx)/4
    d = np.where(m, s1-np.nan_to_num(s0), 0)
    top, was, cen = nd.maximum(np.where(m, s1, 0), lab, idx), nd.mean(np.where(m, np.nan_to_num(s0), 0), lab, idx), nd.center_of_mass(m, lab, idx)
    hi, lo = nd.maximum(np.nan_to_num(A['c']), lab, idx), nd.minimum(np.nan_to_num(A['c']), lab, idx)
    # what stands on the lists close by
    F, R = lines(), rows('flights.csv')
    L = [(r['id'], r['in_model'], sh.LineString(F[r['id']]['line'])) for r in R]
    for r in rows('walls.csv'):
        if r['x0']:
            L.append((r['id'], 'wall '+r['upright_in_model'], sh.LineString([(float(r['x0']), float(r['z0'])), (float(r['x1']), float(r['z1']))])))
        elif r['x']:
            L.append((r['id'], 'wall '+r['upright_in_model'], sh.Point(float(r['x']), float(r['z']))))
    T = sh.STRtree([l[2] for l in L])
    H = footprints()[0]
    HT = sh.STRtree(H)
    out = []
    for k, sl in enumerate(nd.find_objects(lab)):
        if ar[k] < 1:
            continue
        j, i = np.nonzero((lab[sl] == k+1) & m[sl])
        x, z = X0+(i+sl[1].start+.5)*STEP, Z0+(j+sl[0].start+.5)*STEP
        P = sh.multipoints(np.c_[x, z])
        q = T.query(P, 'dwithin', distance=3.)
        q = sorted(((round(float(sh.distance(P, L[t][2])), 1), L[t][0], L[t][1]) for t in q))
        c = float(np.mean(x)), float(np.mean(z))
        out.append(dict(x=round(c[0], 1), z=round(c[1], 1), area=round(float(ar[k]), 2), hard=round(float(hd[k]), 2), steepest=round(float(top[k]), 2), was=round(float(was[k]), 2),
                        change=[round(float(lo[k]), 2), round(float(hi[k]), 2)], near=q[:6], house=round(float(sh.distance(P, H[HT.nearest(P)])), 1), block=area_of(*c),
                        box=[round(float(v), 1) for v in (x.min(), z.min(), x.max(), z.max())]))
    out.sort(key=lambda r: -r['area'])
    (W/'worse.json').write_text(json.dumps(out))
    from collections import Counter
    print(len(out), 'places of 1 m2 and more', round(sum(r['area'] for r in out)), 'm2; paving', round(sum(r['hard'] for r in out)))
    cl = lambda r: 'none' if not r['near'] else r['near'][0][2]
    n, a = Counter(cl(r) for r in out), Counter()
    for r in out:
        a[cl(r)] += r['area']
    print({k: (n[k], round(a[k])) for k in n})
    print('close to a house (2 m)', sum(r['house'] < 2 for r in out), round(sum(r['area'] for r in out if r['house'] < 2)))
    for r in out[:40]:
        print(r['block'], r['x'], r['z'], r['area'], 'paved', r['hard'], r['was'], '->', r['steepest'], r['change'], 'house', r['house'], r['near'][:3])


if __name__ == '__main__':
    main()
