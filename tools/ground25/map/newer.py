"""Buildings that are newer than the ground of the model (survey of 2016): from the surveys and UBC's own register.
Writes new_buildings.json with outlines: beside them the level of 2025 is carried in, not the change."""
from base import *
import csv


def main():
    g25, s25, g16, s16, bid, bd, mod = (load(n) for n in ('g25', 's25', 'g16', 's16', 'bid', 'bd', 'mod'))
    reg = {r['BLDG_CODE']: r for r in csv.DictReader(open(REFS/'Buildings/official.csv', encoding='utf-8-sig'))}
    o25, o16, up = s25-g25, s16-g16, s25-s16
    rows = []
    slices = nd.find_objects(bid.astype('i4'))
    for n, (b, g) in enumerate(polygons(), 1):
        s = slices[n-1] if n <= len(slices) else None
        if s is None:
            continue
        q = (bid[s] == n) & (bd[s] < -1)
        if q.sum() < 20:
            q = bid[s] == n
        f = lambda a: a[s][q][np.isfinite(a[s][q])]
        h25, h16 = f(o25), f(o16)
        if len(h25) < 10 or len(h16) < 10:
            continue
        year = (reg.get(b.get('code'), {}).get('OCCU_DATE') or '')[:4]
        a, c = float((h25 > 2).mean()), float((h16 > 2).mean())
        roof = float(np.nanmedian(up[s][q]))
        recent = not year or (year.isdigit() and int(year) >= 2015)
        why = []
        if c < .4 and a > .5:
            why.append('no building in the 2016 survey')
        elif abs(roof) > 2.5 and a > .5 and recent:
            why.append('roof %.1f m %s than in 2016: site, crane or half built' % (abs(roof), 'higher' if roof > 0 else 'lower'))
        elif year.isdigit() and int(year) > 2016 and (c < .6 or int(year) > 2017):
            why.append('finished later than the survey')
        if why and year:
            why.append('register: '+year)
        rows.append((b, g, year, a, c, roof, why))
    new = [r for r in rows if r[6]]
    keep = new
    for r in sorted(new, key=lambda r: r[2]):
        print('NEW ' if r in keep else '    ', r[0].get('code'), r[0]['name'][:45], r[2], 'roofed 2025 %.2f 2016 %.2f roof %+.1f' % (r[3], r[4], r[5]), r[6], '%.0f %.0f %.0f m2' % (r[1].centroid.x, r[1].centroid.y, r[1].area))
    ring = lambda q: [[round(float(x), 2), round(float(z), 2)] for x, z in q.coords]
    out = [dict(id=b['id'], code=b.get('code'), name=b['name'], year=y, why=w, x=round(g.centroid.x, 1), z=round(g.centroid.y, 1), m2=round(g.area),
                roofed_2025=round(a, 2), roofed_2016=round(c, 2), polygons=b['polygons']) for b, g, y, a, c, h, w in keep]
    (OUT/'new_buildings.json').write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf8')
    print(len(out), 'buildings')


if __name__ == '__main__':
    main()
