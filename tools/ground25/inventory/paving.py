"""Step 13: what lies flat on the ground: paving, slabs, kerbs, paint, by object of the source, thin or thick.

-> paving.csv   per object: pieces, area, height of its surface over the shown ground, own thickness, class
      thin     the surface lies less than 3 cm over the ground: every corner has to follow the ground triangle below it
      slab     3 to 12 cm: has an edge of its own, bends with the ground
      kerb     12 to 45 cm: kerbs, copings, low walls and hedges that bend with the ground
-> paving.npz   the same per piece: piece, object, class (0, 1, 2), surface over the ground, thickness"""
import csv
from lib import *


def main():
    names = json.loads((OUT/'names.json').read_text(encoding='utf8'))
    z = {k: v for k, v in np.load(TMP/'pieces.npz').items() if k in ('object', 'lo', 'hi', 'foot', 'top', 'area', 'up', 'corners')}
    d = np.load(TMP/'comps.npz')
    of = np.load(TMP/'ids.npz')
    carrier, of = of['carrier'], of['of']
    m = (of == 1) & (z['corners'] > 0) & (d['nat'] == 3) & (z['up'] > .15*z['area']) & np.isfinite(z['top']) & (np.abs(z['top']) < .45) & (carrier == 0)
    i = np.flatnonzero(m)
    top, thick, up, ob = z['top'][i], (z['hi']-z['lo'])[i, 1], z['up'][i], z['object'][i]
    kind = np.digitize(top, [.03, .12])
    np.savez_compressed(OUT/'paving.npz', piece=i.astype('u4'), object=ob.astype('u2'), kind=kind.astype('u1'), over_ground=top.astype('f2'), thickness=thick.astype('f2'))
    rows = []
    o = np.argsort(ob, kind='stable')
    cut = np.r_[np.flatnonzero(np.r_[True, np.diff(ob[o]) > 0]), len(o)]
    def quant(v, w, q):
        s = np.argsort(v); c = np.cumsum(w[s])
        return [round(float(v[s[min(np.searchsorted(c, x*c[-1]), len(s)-1)]]), 3) for x in q]
    for a, b in zip(cut[:-1], cut[1:]):
        k = o[a:b]
        w = up[k]+1e-6
        share = [float(w[kind[k] == c].sum()/w.sum()) for c in range(3)]
        rows.append([names[ob[k[0]]], len(k), round(float(up[k].sum()), 1), ['thin', 'slab', 'kerb'][int(np.argmax(share))], *[round(s, 2) for s in share], *quant(top[k], w, (.05, .5, .95)), quant(thick[k], w, (.5,))[0]])
    rows.sort(key=lambda r: -r[2])
    with open(OUT/'paving.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f)
        w.writerow('object pieces area_m2 class share_thin share_slab share_kerb over_ground_5 over_ground_50 over_ground_95 thickness_50'.split())
        w.writerows(rows)
    print(len(rows), 'objects', len(i), 'pieces', round(float(up.sum())), 'm2;', *[f'{c} {round(float(up[kind == k].sum()))} m2' for k, c in enumerate(('thin', 'slab', 'kerb'))])


if __name__ == '__main__':
    main()
