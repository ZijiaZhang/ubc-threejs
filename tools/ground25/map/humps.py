"""Narrow humps (less than 8 m wide) that the wanted change would add to unpaved ground: bushes taken for ground or
real mounds? Writes w/humps.json and a sheet to look at, w/humps.png; decisions go to places.json ("fill")."""
import sys
sys.argv = sys.argv[:1]
from see import *
from build import f_open


def main():
    mod, kind, D = load('mod'), load('kind'), load('wanted')
    o, why = load('s25')-load('g25'), np.load(OUT/'reason.npy')
    has = np.isfinite(mod)
    med = float(np.nanmedian(mod))
    T, M = np.where(has, mod+D, med).astype('f4'), np.where(has, mod, med).astype('f4')
    a, b = T-f_open(T, 4.), M-f_open(M, 4.)
    unp = has & ~np.isin(kind, ROAD+WALK+WATER) & ~np.isin(why, (11, 13, 14))
    m = unp & (a > .6) & (a > b+.5) & (D > .4)
    lab, n = nd.label(nd.binary_dilation(m, iterations=2) & unp)
    out = []
    for i, s in enumerate(nd.find_objects(lab), 1):
        q = (lab[s] == i) & m[s]
        if q.sum() < 8:
            continue
        j, k = np.nonzero(q)
        out.append(dict(x=round(float(X0+(s[1].start+k.mean()+.5)*S), 1), z=round(float(Z0+(s[0].start+j.mean()+.5)*S), 1), m2=float(q.sum()/4), trees_over=round(float((o[s][q] > 1).mean()), 2),
                        wood=round(float(np.isin(kind[s][q], WOOD).mean()), 2), change=round(float(D[s][q].max()), 2), hump=round(float(a[s][q].max()), 2)))
    out.sort(key=lambda r: -r['hump']*r['m2'])
    (W/'humps.json').write_text('[\n'+',\n'.join(map(json.dumps, out))+'\n]')
    contact([(n, r['x'], r['z'], f"{r['m2']:.0f} m2 trees {r['trees_over']} hump {r['hump']}") for n, r in enumerate(out, 1)], ('shade25', 'surf25', 'shade16', 'wanted'), half=20, scale=1.7, groups=3).save(W/'humps.png')
    print(len(out))


if __name__ == '__main__':
    main()
