"""The list "needs steps or wall" and the table of the flights the model already has.
Reads flights.csv, walls.csv, w/judge.json, holds.json; the optional setting "inventory"
in local.json names an earlier list with estimated widths (kind steps, width_m_estimate).
Writes steps/needs.json and steps/existing.json and adds the flights that must
stay to steps/holds.json.  python needs.py"""
from collections import Counter
import shapely as sh
from lib import *

num = lambda v: float(v) if v not in ('', None) else None
r2 = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 2)


def regular(q):
    """longest run of risers with even spacing of .2 to .6 m: (count, first, last)"""
    best, k = (0, 0, 0), 0
    while k < len(q):
        j = k
        while j+1 < len(q) and .19 <= q[j+1]-q[j] <= .62:
            j += 1
        best = max(best, (j-k+1, q[k], q[j]))
        k = j+1
    return best


def main():
    F, L = {r['id']: r for r in rows('flights.csv')}, lines()
    J = {r['id']: r for r in json.loads((W/'judge.json').read_text())}
    H = [h for h in json.loads((OUT/'holds.json').read_text(encoding='utf8')) if not h['name'].startswith('existing flight')]
    held = {}
    for h in H:
        for i in h['ids']:
            held.setdefault(i, []).append(h['name'])
    for q in json.loads((W/'combined.json').read_text()).get('held_by_the_map', []):
        for i in q['ids']:
            held.setdefault(i, []).append('held by the map part')
    I = {}
    if LOCAL.get('inventory') and Path(LOCAL['inventory']).exists():
        I = {f"{'UBC' if str(r['id']).isdigit() and int(r['id']) < 100000 else 'OSM'}-{r['id']}": r for r in json.loads(Path(LOCAL['inventory']).read_text(encoding='utf8'))['rows'] if r['kind'] == 'steps'}
    needs, exist, twice, V = [], [], [], seen()
    for k, f in F.items():
        j, l, drop = J[k], L[k], num(f['drop25'])
        n, a, b = regular(j['riser_s'])
        width = I.get(k, {}).get('width_m_estimate') or num(l.get('old_width'))
        if f['in_model'] != 'modelled':
            has = n >= 3
            if has:
                twice.append(k)
            if drop is None or drop < .25:
                continue
            ev = [f['state'], f"mapped by {'the university' if f['source'] == 'UBC' else 'OpenStreetMap'}"]
            if f['note']:
                ev.append(f['note'])
            if has:
                ev.append(f'{n} risers of an object stand here today between {a:.1f} and {b:.1f} m of the line: look before building')
            if I.get(k, {}).get('street_view'):
                ev.append('seen: '+I[k]['street_view'])
            both, each = f['state'] == 'both surveys agree', f['steps_each']
            conf = 'low' if has or f['build'].startswith('do not') or not f['steps_likely'] else 'high' if both and each and f['build'] == 'script' else 'medium' if f['build'] == 'script' or 'clearly' in f['state'] or both else 'low'
            needs.append(dict(id=k, needs='steps', area=area_of(num(f['x']), num(f['z'])), near=f['near'], foot=[num(f['foot_x']), num(f['foot_z']), num(f['foot25'])], top=[num(f['top_x']), num(f['top_z']), num(f['top25'])],
                              drop=drop, width=width, count=int(float(f['steps_likely'])) if f['steps_likely'] else None, flights=each or None, run=num(f['run_m']), today=f['in_model'], steeper=[j['smax0'], j['smax1'], j['smaxr']],
                              build=f['build'], confidence=conf, evidence='; '.join(ev), holds=held.get(k, [])))
        if f['in_model'] in ('modelled', 'partly') or n >= 3:
            s = j['s'][0]+np.arange(j['s'][2])*j['s'][1]
            P = {q: np.array([np.nan if v is None else v for v in w], float) for q, w in j['prof'].items()}
            p, q = (max(a-.45, s[0]), min(b+.45, s[-1])) if n >= 2 else (0., j['L'])
            T, G0, G1, R = P['top'], P['now'], P['new'], P['raw']
            at = lambda y, t: float(np.interp(t, s[np.isfinite(y)], y[np.isfinite(y)])) if np.isfinite(y).any() else np.nan
            if at(T, p) > at(T, q):
                p, q = q, p
            # where the walk leaves the object: first ground beyond each end, no farther than the profile
            who, meets = np.array(j['who']), []
            for t, way in ((p, np.sign(p-q) or -1), (q, np.sign(q-p) or 1)):
                i = int(np.clip(round((t-s[0])/.1), 0, len(s)-1))
                while 0 <= i < len(s) and who[i] >= 0:
                    i += int(way)
                meets.append(i if 0 <= i < len(s) and np.isfinite(G0[i]) else None)
            p, q = (t if i is None else float(s[i]) for t, i in zip((p, q), meets))
            edge = [None if i is None else r2(float(T[min(max(i-int(w), 0), len(s)-1)]-G0[i])) for i, w in zip(meets, (np.sign(p-q) or -1, np.sign(q-p) or 1))]
            c0, c1 = at(G1, p)-at(G0, p), at(G1, q)-at(G0, q)
            kinds = Counter(j['who'][i] for i in range(len(s)) if min(p, q) <= s[i] <= max(p, q) and j['who'][i] >= 0)
            things = main.t = getattr(main, 't', None) or json.loads((W/'things.json').read_text())
            names = [things[i][1] for i, _ in kinds.most_common(3)]
            fixed = any(things[i][0] == 'building' for i in kinds)
            c0, c1 = (c if i is not None else 0. for c, i in zip((c0, c1), meets))      # that end stands on an object
            d = c1-c0
            act = 'none' if max(abs(c0), abs(c1)) < .03 else 'hold' if fixed or not np.isfinite(d) or abs(d) > .04 else 'move'
            why = {'none': 'ground at foot and top changes under 3 cm', 'move': 'foot and top change alike', 'hold': 'part of a building file' if fixed else 'foot and top change unlike: moving would open a gap, stretching is not allowed'}[act]
            if act == 'hold' and not held.get(k):           # keep the ground at both ends of the flight
                i0, i1 = (int(np.clip(round((t-s[0])/.1), 0, len(s)-1)) for t in (min(p, q)-.4, max(p, q)+.4))
                if i1 > i0:
                    g = sh.LineString(np.array(j['pts'])[i0:i1+1:3]).buffer(min(max(float(width or 2)/2, .8), 4)+.4, cap_style='flat').simplify(.05)
                    if g.geom_type == 'Polygon':
                        H.append(dict(name=f'existing flight {k}', area=area_of(num(f['x']), num(f['z'])), polygon=np.round(sh.get_coordinates(g.exterior)[:-1], 2).tolist(), reach=round(float(np.clip(1.2+max(abs(c0), abs(c1))/.075, 1.5, 12)), 1), why=why, ids=[k]))
                        held[k] = [H[-1]['name']]
            exist.append(dict(id=k, area=area_of(num(f['x']), num(f['z'])), near=f['near'], today=f['in_model'], risers=n, run=[r2(a), r2(b)] if n >= 2 else None, change_foot=r2(c0), change_top=r2(c1), action=act, by=r2((c0+c1)/2) if act == 'move' else 0.,
                              ends_on=['ground' if i is not None else 'object' for i in meets], step_now=edge, ground_minus_survey=[r2(at(G0, p)-at(R, p)), r2(at(G0, q)-at(R, q))], why=why, files=names, holds=held.get(k, [])))
    # flights only the model has (no line on any map): the change must be even over their length
    f = DATA.parent/'b'/'model_only_flights.json'
    for r in json.loads(f.read_text(encoding='utf8')) if f.exists() else []:
        t = np.linspace(0, 2*np.pi, 13)[:-1]
        R = r['run']/2+.8
        q = np.array([[r['x']+k*R*np.cos(a), r['z']+k*R*np.sin(a)] for k in (.5, 1.) for a in t])
        c = field('change', q[:, 0], q[:, 1], 0.)
        d = np.ptp(c) if c is not None else 1.
        k, hold = f"model-{r['id']}", d > .04 or c is None or np.abs(c).max() > .06
        if hold:
            H.append(dict(name=f'existing flight {k}', area=area_of(r['x'], r['z']), polygon=np.round(np.c_[r['x']+R*np.cos(t), r['z']+R*np.sin(t)], 2).tolist(), reach=round(float(np.clip(1.2+(np.abs(c).max() if c is not None else .3)/.075, 1.5, 12)), 1), why='flight of the model without a line on the maps: ground stays as it is', ids=[k]))
        exist.append(dict(id=k, area=area_of(r['x'], r['z']), near=r['near'][0], today='modelled', risers=r['n'], run=None, change_foot=r2(c.min() if c is not None else None), change_top=r2(c.max() if c is not None else None), action='hold' if hold else 'none', by=0.,
                          ends_on=[], step_now=[], ground_minus_survey=[], why='least and largest change of the map part around it', files=[], holds=[H[-1]['name']] if hold else []))
    for r in rows('walls.csv'):
        if r['upright_in_model'] == 'yes' or r['build'].startswith('leave out'):
            continue
        x, z = num(r['x']), num(r['z'])
        ends = [[num(r['x0']), num(r['z0'])], [num(r['x1']), num(r['z1'])]] if r['x0'] else None
        sharp = (num(r['spread_m']) or 9) <= 1.5
        conf = 'high' if r['build'] == 'script' and sharp else 'medium' if r['build'] == 'script' or r['group'].startswith('clear') else 'low'
        needs.append(dict(id=r['id'], needs='wall', area=area_of(x, z), near=None, foot=[x, z, num(r['foot25'])], top=[x, z, num(r['top25'])], drop=num(r['height25']), width=num(r['length']), ends=ends, count=None, today='upright partly' if r['upright_in_model'] == 'partly' else 'missing',
                          build=r['build'], confidence=conf, evidence='; '.join(q for q in (r['source'], r['group'], f"step spread over {r['spread_m']} m of ground" if r['spread_m'] else '', r['note']) if q), holds=held.get(r['id'], [])))
    for r in needs:                            # what the look at the real place says comes first
        v = V.get(r['id'])
        if v:
            r['seen'] = v
            yes, no = str(v['exists']).startswith('yes'), str(v['exists']).startswith('no') or v['ground'] == 'slope is right'
            r['confidence'] = 'no' if no else 'high' if yes and v['sure'] == 'high' and r['confidence'] != 'low' else 'medium' if yes and r['confidence'] == 'low' else r['confidence']
    order = {'high': 0, 'medium': 1, 'low': 2, 'no': 3}
    needs.sort(key=lambda r: (r['area'], r['needs'], order[r['confidence']], -(r['drop'] or 0)))
    dump = lambda R: '[\n'+',\n'.join(json.dumps(r, ensure_ascii=False) for r in R)+'\n]\n'
    (OUT/'needs.json').write_text(dump(needs), encoding='utf8')
    (OUT/'holds.json').write_text(dump(H), encoding='utf8')
    (OUT/'existing.json').write_text(dump(exist), encoding='utf8')
    for n in ('steps', 'wall'):
        R = [r for r in needs if r['needs'] == n]
        print(n, len(R), Counter(r['confidence'] for r in R), 'with a hold', sum(bool(r['holds']) for r in R), Counter(r['area'] for r in R), Counter(r['today'] for r in R))
    print('existing', len(exist), Counter(r['action'] for r in exist), Counter((r['today'], r['action']) for r in exist))
    print('in the lists as missing, but an object with 3 or more even risers stands there:', len(twice), twice)
    e = [(abs(v), r['id']) for r in exist for v in r['step_now'] if v is not None]
    print('step between object and present ground at', len(e), 'ends: median', np.median([v for v, _ in e]), 'over .2 m', sum(v > .2 for v, _ in e))
    c = np.array([[abs(r['change_foot'] or 0), abs(r['change_top'] or 0), abs((r['change_foot'] or 0)-(r['change_top'] or 0))] for r in exist])
    print('change at foot, top, difference: median', np.median(c, 0), '90 %', np.percentile(c, 90, 0))

if __name__ == '__main__':
    main()
