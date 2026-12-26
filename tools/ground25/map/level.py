"""Level of the 2025 survey against the model. Unchanged, open, even paving of the model lies 4 to 14 cm above the
survey, and the difference changes from place to place by more than it scatters within 50 m. So the survey is
lifted by a smooth field: paving that has not changed since 2016 then stays where it is, and with it its doors.

field = (2016 minus 2025, sigma 50 m) + (model minus 2016, sigma 120 m), from medians of 16 m blocks.
Writes w/lift.npy (add to 2025), w/lift16.npy (add to 2016) and level.json (tables, held-out test)."""
from base import *

N = 32                                          # cells of a block, 16 m


def blocks(a, q, least=60):
    h, w = NZ//N, NX//N
    B = np.full((h, w), np.nan)
    A, Q = a[:h*N, :w*N].reshape(h, N, w, N), q[:h*N, :w*N].reshape(h, N, w, N)
    n = Q.sum((1, 3))
    for j, i in np.argwhere(n > least):
        B[j, i] = np.median(A[j, :, i][Q[j, :, i]])
    return B


def field(B, ok, sigma, scale=.02):
    "blurred with sigma metres, single odd blocks count less; far from data wider windows take over"
    f = d = 0
    w = ok.astype('f8')
    v = np.where(ok, B, 0)
    for r in range(4):
        f = d = 0
        for s, k in ((sigma, 1), (3*sigma, 1e-3), (12*sigma, 1e-7), (1500, 1e-12)):
            g = lambda a: nd.gaussian_filter(a, s/(N*S), truncate=4)
            f, d = f+k*g(v*w), d+k*g(w)
        f = f/d
        w = ok/(1+((v-f)/scale)**2)
    return f


def main():
    mod, st, kind, g25, s25, g16, s16, bd = (load(n) for n in ('mod', 'stand', 'kind', 'g25', 's25', 'g16', 's16', 'bd'))
    nan = np.nan_to_num
    rng = lambda a, n=9: nd.maximum_filter(nan(a), n)-nd.minimum_filter(nan(a), n)
    hard, r = np.isin(kind, ROAD+WALK), st-mod
    even = hard & (bd > 2) & (np.abs(r) < .12) & (rng(g25) < .2) & (rng(g16) < .2) & (rng(mod) < .2) & np.isfinite(g25+g16)
    even &= nd.uniform_filter(hard.astype('f4'), 5) > .99
    d, d16 = st-g25, g16-g25
    even &= (np.abs(d16-.095) < .08) & (np.abs(d-.12) < .15)      # the same ground in both surveys
    open_, tree = (s25-g25 < .15) & (s16-g16 < .3), (s25-g25 > 2)
    out = dict(unit='cm', what='model paving minus 2025 survey on even paving that is the same in both surveys', groups={}, blocks=[])
    for name, m in (('open', even & open_), ('under trees', even & tree), ('roads, open', even & open_ & np.isin(kind, ROAD)),
                    ('walks, open', even & open_ & np.isin(kind, WALK) & (kind != 16)), ('plazas, open', even & open_ & (kind == 16))):
        out['groups'][name] = dict(m2=int(m.sum()/4), median=round(100*float(np.median(d[m])), 2), scatter=round(100*nmad(d[m]), 2),
                                   survey_2016_minus_2025=round(100*float(np.median(d16[m])), 2))
    q = even & open_
    B, C = blocks(d, q), blocks(d16, q)
    ok = np.isfinite(B)
    J, I = np.mgrid[:B.shape[0], :B.shape[1]]
    half = (J+I) % 2 == 0
    whole = lambda ok_: field(C, ok_, 50)+field(B-C, ok_, 120)
    for name, f in (('one value', lambda m: np.full(B.shape, np.median(B[m]))), ('the field used', whole)):
        e = np.concatenate([(B-f(ok & a))[ok & ~a] for a in (half, ~half)])
        out['blocks'].append(dict(model=name, blocks=int(ok.sum()), held_out_scatter=round(100*nmad(e), 2), held_out_p95=round(100*float(np.percentile(np.abs(e), 95)), 2)))
    L = whole(ok)
    L16 = field(B-C, ok, 120)
    out['field'] = {f'p{p}': round(100*float(np.percentile(L[ok], p)), 1) for p in (1, 10, 50, 90, 99)}
    out['one_value'] = round(100*float(np.median(B[ok])), 1)
    a = 256
    out['regions'] = dict(corner=[X0, Z0], step=a, median=[[round(100*float(np.median(d[w][q[w]])), 1) if q[w].sum() > 800 else None for w in (window(x+.1, z+.1, x+a-.1, z+a-.1) for x in np.arange(X0, X1, a))] for z in np.arange(Z0, Z1, a)])
    X, Z = (gx-X0)/(N*S)-.5, (gz-Z0)/(N*S)-.5
    for n, f in (('lift', L), ('lift16', L16)):
        g = np.empty(SHAPE, 'f4')
        for s in rows():
            g[s] = nd.map_coordinates(f, np.meshgrid(Z[s], X, indexing='ij'), order=1, mode='nearest')
        save(n, g)
    (OUT/'level.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != 'regions'}, indent=0))


if __name__ == '__main__':
    main()
