"""Where along a mapped line the single flights stand: a line of ramps and landings,
blurred like the one-metre survey, is fitted to the raw survey heights. Steps and drops
per flight come from flights.csv (steps_each, note)."""
import re
from scipy.ndimage import uniform_filter1d
from scipy.optimize import least_squares
from lib import *
from solid import Path2


def profile(path, side=(-.4, 0, .4)):
    s = np.arange(0, path.length+.01, .1)
    q = path.at(s[:, None], np.array(side)[None])
    return s, (survey(q[..., 0], q[..., 1])+level(q[..., 0], q[..., 1])).mean(1)


def known(row):
    """steps and drops of the flights in the order from foot to top"""
    n = [int(v) for v in row['steps_each'].split('+')] if row['steps_each'] else []
    m = re.search(r'drops ([\d. +]+)', row['note'] or '')
    d = [float(v) for v in m.group(1).rstrip(' .').split('+')] if m else []
    if not n:
        n = [int(float(row['steps_likely']))]
    if len(d) != len(n):
        t = float(row['drop25'])
        d = [t*k/sum(n) for k in n]
    return n, d


def climb(line, row):
    """the mapped line, turned so that it climbs"""
    import shapely as sh
    g = sh.LineString(line)
    a, b = (g.project(sh.Point(float(row[k+'_x']), float(row[k+'_z']))) for k in ('foot', 'top'))
    return (list(line), a, b) if a <= b else (list(line)[::-1], g.length-a, g.length-b)


def fit(s, y, n, d, a, b, most=.75, least=.28):
    """-> rows (first riser, steps, going, bottom, rise), rms to the survey"""
    m, k = len(n), np.isfinite(y) & (s > a-1.6) & (s < b+1.6)
    sk, yk = s[k], y[k]
    y0 = float(np.median(yk[:8]))
    tot = max(sum(d), .01)
    lo, hi = np.interp([a, b], sk, yk)
    cum = np.r_[0, np.cumsum(d)]
    mid = [lo+(hi-lo)*(cum[i]+cum[i+1])/2/tot for i in range(m)]
    up = np.maximum.accumulate(yk)
    c0 = np.array([sk[np.argmax(up >= v)] for v in mid])
    for i in range(1, m):
        c0[i] = max(c0[i], c0[i-1]+.8)
    w0 = np.array([max(.36*v, .5) for v in n])
    fine = np.arange(s[0]-3, s[-1]+3, .05)

    def nodes(p):
        c, w, l = p[:m], p[m:2*m], np.r_[p[2*m:3*m-1], 0]
        x, h, out = [], p[-2], []
        for i in range(m):
            out.append((c[i]-w[i]/2, h))
            h += d[i]*p[-1]
            out.append((c[i]+w[i]/2, h))
            h += l[i]
        return np.array(out)

    def model(p):
        q = nodes(p)
        o = np.argsort(q[:, 0], kind='stable')
        return np.interp(sk, fine, uniform_filter1d(uniform_filter1d(np.interp(fine, q[o, 0], q[:, 1]), 21), 11))
    p0 = np.r_[c0, w0, np.zeros(m-1), y0, 1.]
    lob = np.r_[np.full(m, a-1.2), [least*v for v in n], np.zeros(m-1), y0-.3, .85]
    hib = np.r_[np.full(m, b+1.2), [max(most*v, least*v+.1) for v in n], np.full(m-1, .5), y0+.3, 1.15]
    p0 = np.clip(p0, lob+1e-4, hib-1e-4)
    r = least_squares(lambda p: model(p)-yk, p0, bounds=(lob, hib), diff_step=1e-3)
    q = nodes(r.x)
    out = []
    for i in range(m):
        g = float(r.x[m+i]/n[i])
        out.append([float(r.x[i]-(n[i]-1)/2*g), n[i], g, float(q[2*i, 1]), float(d[i]*r.x[-1]/n[i])])
    out.sort()
    # flights that touch become one behind the other with a landing of at least .9 m, else one flight
    i = 0
    while i+1 < len(out):
        u, v = out[i], out[i+1]
        gap = v[0]-(u[0]+(u[1]-1)*u[2])
        if gap < .9:
            t = u[1]+v[1]
            first, last = u[0], v[0]+(v[1]-1)*v[2]
            out[i] = [first, t, max((last-first)/(t-1), least), u[3], (v[3]+v[1]*v[4]-u[3])/t]
            del out[i+1]
        else:
            i += 1
    return out, float(np.sqrt(np.mean(r.fun**2)))


if __name__ == '__main__':
    F = {r['id']: r for r in rows('flights.csv')}
    L = lines()
    for k in sys.argv[1:]:
        l, a, b = climb(L[k]['line'], F[k])
        p = Path2(l)
        s, y = profile(p)
        n, d = known(F[k])
        f, e = fit(s, y, n, d, a, b)
        print(k, n, d, 'rms', round(e, 3), [[round(v, 2) for v in q] for q in f])
