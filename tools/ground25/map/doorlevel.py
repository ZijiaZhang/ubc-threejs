"""Does the level of the survey (lift.npy) fit at flat door fronts? Paving 2 to 5 m in front of doors that need no step,
even in both surveys and without anything over it: page minus raw 2025, against one value and against the field.
Reads doors/doors.json; adds "doors" to level.json."""
from base import *


def main():
    mod, kind, bd, st, g25, s25, g16, lift, lift16 = (load(n) for n in ('mod', 'kind', 'bd', 'stand', 'g25', 's25', 'g16', 'lift', 'lift16'))
    # unchanged since 2016 is judged without the page: the two surveys agree after their own levels
    ok = np.isin(kind, ROAD+WALK) & (bd > 1.5) & (np.abs(st-mod) < .12) & (s25-g25 < .2) & np.isfinite(g25) & np.isfinite(g16)
    ok &= nd.maximum_filter(np.nan_to_num(g25, nan=999), 3)-nd.minimum_filter(np.nan_to_num(g25, nan=-999), 3) < .12
    same = np.abs((g25+lift)-(g16+lift16)) < .08
    rows = []
    doors = [d for d in json.loads((Path(LOCAL['data'])/'doors/doors.json').read_text(encoding='utf8')) if d.get('kind') == 'flat' and d.get('out_x') is not None]
    for d in doors:
        nx, nz = float(d['out_x']), float(d['out_z'])
        u, t = np.meshgrid(np.arange(2, 5.01, .5), np.arange(-1.5, 1.51, .5))
        j, i = cell(d['x']+u*nx-t*nz, d['z']+u*nz+t*nx)
        q = (j >= 0) & (j < NZ) & (i >= 0) & (i < NX)
        j, i = j[q], i[q]
        q = ok[j, i]
        if q.sum() < 12:
            continue
        j, i = j[q], i[q]
        rows.append((float(np.median(st[j, i]-g25[j, i])), float(np.median(lift[j, i])), float(same[j, i].mean()) > .8, d['x'], d['z']))
    a = np.array(rows)
    out = dict(flat_doors=len(doors), with_even_paving=len(a))
    for name, m in (('all', np.ones(len(a), bool)), ('unchanged since 2016', a[:, 2] > 0)):
        v = a[m]
        r = dict(doors=int(m.sum()), page_minus_2025_median_cm=round(100*float(np.median(v[:, 0])), 1))
        for lab, e in (('field', v[:, 0]-v[:, 1]), ('one value 9.5', v[:, 0]-.095), ('one value 10.8', v[:, 0]-.108), ('one value 12.5', v[:, 0]-.125)):
            r[lab] = dict(median_cm=round(100*float(np.median(e)), 1), scatter_cm=round(100*nmad(e), 1), over_5cm=round(100*float((np.abs(e) > .05).mean()), 1), over_10cm=round(100*float((np.abs(e) > .10).mean()), 1))
        out[name] = r
    f = json.loads((OUT/'level.json').read_text())
    f['doors'] = out
    (OUT/'level.json').write_text(json.dumps(f, indent=1))
    print(json.dumps(out, indent=0))


if __name__ == '__main__':
    main()
