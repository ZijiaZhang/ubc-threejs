"""Where would the ground move at the foot of a building? Buildings never move, so a change at the wall line bares or
buries the foot of the wall. For every building: change in the cells up to 1 m outside its outline. Writes walls.json."""
from base import *


def main():
    C, why = np.load(OUT/'change.npy'), np.load(OUT/'reason.npy')
    mod, bd = load('mod'), load('bd')
    out = []
    for b, g in polygons():
        if g.is_empty:
            continue
        w = window(*g.bounds, pad=2)
        import shapely as sh
        X, Z = np.meshgrid(gx[w[1]], gz[w[0]])
        ring = sh.contains_xy(sh.make_valid(g.buffer(1.)), X, Z) & (bd[w] > 0) & np.isfinite(mod[w]) & (why[w] != 14)
        if ring.sum() < 12:
            continue
        v = C[w][ring]
        j = int(np.abs(v).argmax())
        out.append(dict(code=b.get('code'), id=b.get('id'), name=b.get('name'), cells=int(ring.sum()), p5=round(float(np.percentile(v, 5)), 2), median=round(float(np.median(v)), 2), p95=round(float(np.percentile(v, 95)), 2),
                        sinks_over_30cm=round(float((v < -.3).mean()), 3), rises_over_30cm=round(float((v > .3).mean()), 3), largest=round(float(v[j]), 2), x=round(float(X[ring][j]), 1), z=round(float(Z[ring][j]), 1)))
    out.sort(key=lambda r: -max(r['sinks_over_30cm'], r['rises_over_30cm']))
    (OUT/'walls.json').write_text('[\n'+',\n'.join(json.dumps(r, ensure_ascii=False) for r in out)+'\n]', encoding='utf8')
    a = [r for r in out if r['sinks_over_30cm'] > .1]
    c = [r for r in out if r['rises_over_30cm'] > .1]
    print(len(out), 'buildings;', len(a), 'where the ground sinks by over 30 cm along more than a tenth of the outline,', len(c), 'where it rises')
    for r in out[:30]:
        print(r['code'], r['name'][:30] if r['name'] else '', 'median', r['median'], 'p5', r['p5'], 'p95', r['p95'], 'sinks', r['sinks_over_30cm'], 'rises', r['rises_over_30cm'])


if __name__ == '__main__':
    main()
