"""Is the new surface smooth and are kerbs kept? On the map (0.5 m), page now / 2025 raw / new. Writes check.json."""
from base import *
from hold import f_slope


def rough(h, n=7):
    "scatter about the best plane in a window of n x n cells"
    y, x = np.mgrid[:n, :n]-(n-1)/2
    X = np.stack([np.ones(n*n), x.ravel(), y.ravel()], 1)
    Q = np.linalg.pinv(X)
    h = np.nan_to_num(h).astype('f8')-60
    a = [nd.correlate(h, q.reshape(n, n)) for q in Q]
    m = nd.uniform_filter(h*h, n)*n*n
    s = m-(a[0]**2*n*n+a[1]**2*(x**2).sum()+a[2]**2*(y**2).sum())
    return np.sqrt(np.maximum(s, 0)/(n*n-3))


def main():
    out = {}
    mod, kind, bd, rs, st = (load(n) for n in ('mod', 'kind', 'bd', 'rs', 'stand'))
    C, why = np.load(OUT/'change.npy'), np.load(OUT/'reason.npy')
    raw = load('g25')+load('lift')
    o25 = load('s25')-load('g25')
    now, new = mod+rs, mod+rs+C
    zone = np.isfinite(mod) & ~np.isin(why, (11, 14)) & (bd > 2)
    pct = lambda v: dict(zip(('median', 'p90', 'p95', 'p99'), (round(100*float(q), 2) for q in np.percentile(v, (50, 90, 95, 99)))))
    for name, ks in (('roads', ROAD), ('walks and plazas', WALK)):
        m = np.isin(kind, ks)
        q = zone & (nd.uniform_filter(m.astype('f4'), 7) > .999) & (np.abs(st-mod) < .12) & (o25 < .2) & np.isfinite(raw)
        out['scatter about a plane over 3.5 m, cm, '+name] = {n: pct(rough(h)[q]) for n, h in (('page now', now), ('2025 raw', raw), ('new', new))}
        s = {n: f_slope(np.nan_to_num(h).astype('f4'), 1.) for n, h in (('page now', now), ('2025 raw', raw), ('new', new))}
        out['share steeper than 15 %, '+name] = {n: round(100*float((v[q] > .15).mean()), 3) for n, v in s.items()}
        out['steeper than now by more than 5 points and over 15 %, m2, '+name] = int((q & (s['new'] > .15) & (s['new'] > s['page now']+.05)).sum()/4)
    # kerbs: mean height of the strip beside the road minus the strip of the road along it
    road = np.isin(kind, ROAD) & zone
    side = np.isfinite(mod) & ~np.isin(kind, ROAD+WATER) & zone
    edge = nd.binary_dilation(road) & side & (nd.uniform_filter(road.astype('f4'), 5) > .25)
    for s_, lab in ((1, '0.5 m'), (3, '1.5 m')):
        g = lambda a: nd.gaussian_filter(a.astype('f4'), s_, truncate=3)
        ok = np.isfinite(raw)
        w0, w1 = np.maximum(g(road & ok), 1e-6), np.maximum(g(side & ok), 1e-6)
        k = {}
        for n, h in (('page now', now), ('2025 raw', raw), ('new', new)):
            v = np.where(ok, np.nan_to_num(h), 0)
            k[n] = (g(v*(side & ok))/w1-g(v*(road & ok))/w0)[edge & (w0 > .1) & (w1 > .1)]
        out['kerb height within '+lab+', cm'] = {n: pct(v) for n, v in k.items()}
        out['kerb '+lab+': new differs from now by, cm'] = pct(np.abs(k['new']-k['page now']))
    # the edge itself: how much the change differs between the two cells on both sides of it (0 = kerb exactly kept)
    v = []
    for ax in (0, 1):
        a_, b_ = (np.s_[:-1], np.s_[1:]) if ax == 0 else (np.s_[:, :-1], np.s_[:, 1:])
        q = (road[a_] & side[b_]) | (side[a_] & road[b_])
        v.append(np.abs(C[a_]-C[b_])[q])
    out['kerb edge: change differs across it by, cm'] = pct(np.concatenate(v))
    a, b = np.abs(now-raw), np.abs(new-raw)
    w = zone & (b > a+.05)
    out['further from the raw survey than now by 5 cm, m2 by reason'] = {int(c): int(n/4) for c, n in zip(*np.unique(why[w], return_counts=True))}
    (OUT/'check.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=0))


if __name__ == '__main__':
    main()
