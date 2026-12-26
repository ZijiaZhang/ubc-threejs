"""The promises of the change map, tested on the published files: nothing moves at the rim, on water, at pits, at any
place that needs steps or a wall; no gaps; files of one size. Ends with an error if one is broken."""
from base import *
import shapely as sh


def main():
    G = json.loads((OUT/'grid.json').read_text(encoding='utf8'))
    C, why, T, want = (np.load(OUT/(n+'.npy')) for n in ('change', 'reason', 'target', 'change_wanted'))
    mod = load('mod')
    bad = []
    def test(name, ok, *more):
        print('ok   ' if ok else 'WRONG', name, *more)
        if not ok:
            bad.append(name)
    print('version', G['version'])
    test('sizes', all(a.shape == tuple(G['shape']) == SHAPE for a in (C, why, T, want)) and G['corner'] == [X0, Z0])
    test('no gaps in the change', bool(np.isfinite(C).all()))
    test('nothing where the page has no ground', not (C[~np.isfinite(mod)] != 0).any())
    test('target = page + wanted', float(np.nanmax(np.abs(T-mod-want)[why < 14])) < .02)
    for c, n in ((14, 'rim'), (12, 'held places'), (13, 'pits, heaps, sites'), (10, 'water')):
        test(n+' stay', not (C[why == c] != 0).any(), int((why == c).sum()/4), 'm2')
    border = np.r_[C[0], C[-1], C[:, 0], C[:, -1]]
    test('border of the grid stays', not (border != 0).any())
    f = OUT.parent/'steps'
    P = [('places.json', h['polygon']) for h in json.loads((HERE/'places.json').read_text(encoding='utf8'))['hold']]
    P += [('holds.json', h['polygon']) for h in json.loads((f/'holds.json').read_text(encoding='utf8')) if h.get('needs')]
    P += [('held-by-map.json', q) for h in json.loads((f/'held-by-map.json').read_text(encoding='utf8')) for q in h['polygons'] if len(q) > 2]
    n, moved = 0, []
    for src, p in P:
        g = sh.make_valid(sh.Polygon(p))
        w = window(*g.bounds)
        X, Z = np.meshgrid(gx[w[1]], gz[w[0]])
        m = sh.contains_xy(g, X, Z)
        n += 1
        if m.any() and (C[w][m] != 0).any():
            moved.append((src, round(g.centroid.x), round(g.centroid.y), round(float(np.abs(C[w][m]).max()), 2)))
    test('places that need steps or a wall stay', not moved, n, 'polygons', moved[:8])
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
