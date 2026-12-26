"""Numbers and pictures of the change map: report.json, pits_and_bumps.csv, largest.json, pics/<area>.jpg.
Accuracy is against the raw 2025 survey (ground25.npy + lift.npy), without any correction of bushes or objects."""
from see import *
import csv
import time

t0 = time.time()
AREAS = json.loads((Path(LOCAL['data'])/'blocks.json').read_text())
FULL = json.loads((OUT/'grid.json').read_text())
WHY = {int(k): v for k, v in FULL['reasons'].items()}


def causes():
    "a likely cause for a place, by rule: the list of the 40 largest changed places, new buildings, what the surveys say"
    big = [(float(r['x']), float(r['z']), np.sqrt(float(r['area_m2']))*.9+8, r['place'], r['likely_cause']) for r in csv.DictReader(open(SURVEY/'places40.csv', encoding='utf-8-sig'))]
    B = json.loads((OUT/'new_buildings.json').read_text(encoding='utf8'))
    import shapely as sh
    B = [(b['name'], sh.union_all([sh.make_valid(sh.Polygon(p)) for p in b['polygons']])) for b in (B if isinstance(B, list) else B['buildings'])]

    def f(r):
        p = sh.Point(r['x'], r['z'])
        near = [(np.hypot(x-r['x'], z-r['z'])/d, a, c) for x, z, d, a, c in big if np.hypot(x-r['x'], z-r['z']) < d]
        if near:
            return min(near)[1]+': '+min(near)[2]
        d, name = min((g.distance(p), n) for n, g in B)
        if d < 30:
            return f'beside {name}, newer than the 2016 survey'
        if abs(r['survey_2025_minus_page']-r['survey_2016_minus_page']) < .15:
            return 'both surveys agree: the page is off here (its heights were read about 1.3 m aside, or shaped by hand)'
        if r['objects_2025'] > 1:
            return 'under trees or bushes: one of the surveys is only interpolated there'
        return 'regraded since 2016' if r['changed_since_2016'] else 'the surveys differ, cause not known'
    return f


def share(d, m, tree=None):
    a = np.abs(d[m])
    a = a[np.isfinite(a)]
    return None if len(a) < 40 else dict(m2=int(len(a)/4), over_10cm=round(100*float((a > .1).mean()), 2), over_25cm=round(100*float((a > .25).mean()), 2), median_cm=round(100*float(np.median(a)), 2))


def main():
    mod, kind, bd, rs, st, works = (load(n) for n in ('mod', 'kind', 'bd', 'rs', 'stand', 'works'))
    C, why, lift = (np.load(OUT/(n+'.npy')) for n in ('change', 'reason', 'lift'))
    wanted = np.load(OUT/'change_wanted.npy')
    raw = load('g25')+lift
    o25 = load('s25')-load('g25')
    now, new, want = mod+rs-raw, mod+rs+C-raw, mod+rs+wanted-raw
    zone = np.isfinite(mod) & (why != 14) & (why != 11) & ~np.isin(kind, WATER)
    out = zone & (bd > 0)
    area = np.zeros(SHAPE, 'u1')
    for i, a in enumerate(AREAS, 1):
        area[window(*[v+e for v, e in zip(a['box'], (.01, .01, -.01, -.01))])] = i
    res = dict(against='raw 2025 survey + smooth level field (median %.1f cm)' % (100*FULL['level_offset_2025']), measured='on the map (0.5 m cells), not on the built mesh; outside buildings and water, inside the rim', campus={}, areas={})
    clean = (r_ := st-mod) < .12
    for name, ks in {**KINDS, 'all ground': list(range(18))}.items():
        m = out & np.isin(kind, ks)
        res['campus'][name] = dict(before=share(now, m), after=share(new, m), after_without_holds=share(want, m),
                                   open_before=share(now, m & (o25 < .25) & (bd > 1.5) & clean & (why != 13)), open_after=share(new, m & (o25 < .25) & (bd > 1.5) & clean & (why != 13)))
    k = np.isin(kind, ROAD+WALK)
    for lab, off in (('12.5 cm', .125), ('9.5 cm', .095)):
        res['campus']['roads and walks with one offset of '+lab] = dict(before=share(now+lift-off, out & k), after=share(new+lift-off, out & k))
    res['worse_by_more_than_5cm_m2'] = int((out & (np.abs(new) > np.abs(now)+.05)).sum()/4)
    res['reasons_m2'] = {WHY[int(a)]: int(b/4) for a, b in zip(*np.unique(why[np.isfinite(mod)], return_counts=True))}
    q = out
    res['change'] = dict(over_3cm=round(100*float((np.abs(C[q]) > .03).mean()), 1), over_10cm=round(100*float((np.abs(C[q]) > .1).mean()), 1), over_25cm=round(100*float((np.abs(C[q]) > .25).mean()), 1),
                         lowest=round(float(C.min()), 2), highest=round(float(C.max()), 2))
    # largest changes per area, 10 each, at least 4 m2, 25 m apart
    cause = causes()
    big, d16 = {}, load('g16')+load('lift16')-mod-rs
    c1 = np.where(out, C, 0)
    core = nd.minimum_filter(np.abs(c1), 5)
    for i, a in enumerate(AREAS, 1):
        m = out & (area == i)
        res['areas'][a['name']] = {n: dict(before=share(now, m & np.isin(kind, ks)), after=share(new, m & np.isin(kind, ks))) for n, ks in KINDS.items()}
        v = np.where(m, core, 0)
        rows = []
        for _ in range(10):
            j, k_ = np.unravel_index(int(v.argmax()), v.shape)
            if v[j, k_] < .1:
                break
            x, z = float(gx[k_]), float(gz[j])
            w = window(x-6, z-6, x+6, z+6)
            t = np.abs(C[w]) > .5*abs(C[j, k_])
            rows.append(dict(x=x, z=z, change=round(float(C[j, k_]), 2), survey_2025_minus_page=round(float(-now[j, k_]), 2), survey_2016_minus_page=round(float(d16[j, k_]), 2),
                             kind=next((n for n, ks in KINDS.items() if kind[j, k_] in ks), 'other'), changed_since_2016=bool(works[j, k_]), objects_2025=round(float(np.nanmedian(o25[w])), 1), to_building=round(float(bd[j, k_]), 1), m2=round(float(t.sum()/4), 1), reason=int(why[j, k_])))
            v[window(x-25, z-25, x+25, z+25)] = 0
        for r in rows:
            r['cause'] = cause(r)
        big[a['name']] = rows
    (OUT/'largest.json').write_text('{\n'+',\n'.join(json.dumps(k)+': [\n'+',\n'.join(json.dumps(r, ensure_ascii=False) for r in v)+'\n]' for k, v in big.items())+'\n}', encoding='utf8')
    # the list of pits and bumps
    rows, count = [], {}
    dec = {0: 'taken as measured', 1: 'under a building: filled', 2: 'at a wall: filled', 3: 'open place: present ground kept', 4: 'false: filled', 5: 'false: bush, hump or car taken off', 6: 'object of the model: follows its surroundings',
           7: 'wall or steep edge: follows its surroundings', 8: 'landing at a building: stays', 9: 'object: follows its surroundings', 10: 'water', 11: 'no ground', 12: 'held until steps or a wall exist', 13: 'pit, heap or site of 2025: kept as now', 14: 'outside the campus ground that may move'}
    for r in csv.DictReader(open(LISTS/'small-pits-bumps-2025.csv')):
        x, z, a = float(r['x']), float(r['z']), float(r['area_m2'])
        rad = max(1.5, np.sqrt(a/np.pi))
        w = window(x-rad, z-rad, x+rad, z+rad)
        X, Z = np.meshgrid(gx[w[1]], gz[w[0]])
        m = (np.hypot(X-x, Z-z) <= rad) & np.isfinite(mod[w])
        if not m.any():
            rows.append(dict(type=r['type'], x=x, z=z, m2=a, height_in_list=r['depth_or_height_m'], survey_minus_page='', change='', wanted='', reason=11, decision='no ground of the page'))
            count[rows[-1]['decision']] = count.get(rows[-1]['decision'], 0)+1
            continue
        u, n = np.unique(why[w][m], return_counts=True)
        c = int(u[n.argmax()])
        f = lambda q: round(float(np.nanmedian(q[w][m])), 2)
        rows.append(dict(type=r['type'], x=x, z=z, m2=a, height_in_list=r['depth_or_height_m'], survey_minus_page=f(-now), change=f(C), wanted=f(wanted), reason=c, decision=dec[c]))
        k_ = r['type']+': '+dec[c]
        count[k_] = count.get(k_, 0)+1
    with open(OUT/'pits_and_bumps.csv', 'w', newline='', encoding='utf8') as h:
        q = csv.DictWriter(h, rows[0].keys())
        q.writeheader()
        q.writerows(rows)
    res['listed_pits_and_bumps'] = dict(sorted(count.items(), key=lambda a: -a[1]))
    (OUT/'report.json').write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != 'areas'}, indent=0))
    if '-nopics' not in sys.argv:
        (OUT/'pics').mkdir(exist_ok=True)
        for i, a in enumerate(AREAS, 1):
            j, k_ = np.nonzero((area == i) & (why != 14) & np.isfinite(mod))
            box = [float(v) for v in (gx[k_.min()]-5, gz[j.min()]-5, gx[k_.max()]+5, gz[j.max()]+5)]
            picture('change', box, .5 if (box[2]-box[0])*(box[3]-box[1]) > 1.2e6 else 1, [(r['x'], r['z'], str(n)) for n, r in enumerate(big[a['name']], 1)]).convert('RGB').save(OUT/'pics'/(a['name']+'.jpg'), quality=88)
    print(f'{time.time()-t0:.0f} s')


if __name__ == '__main__':
    main()
