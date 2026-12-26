"""The measured flights of steps as place files, one per area: places/<A..H>.json.
    python measured.py            all areas, prints what was joined and left out
Reads result.json of the photo measurement (local.json "measured")
and takes the records with use "build with these values". What the descriptions say about sides,
hand rails and stone is written down once in LOOK below, in short codes, because it is free text.

A flight in a place file: id, ids (all records it stands for), lines (one polyline per riser from
foot to top, points from left to right for one who climbs), parts (risers between landings),
levels (raw 2025 heights of foot and top; part_levels where they are known), sure, spare (by how
many the count may differ), ramp (treads slope), sides [left, right], rails, look, size, error."""
import re
import shapely as sh
from lib import *

SOURCE = Path(LOCAL['measured'])

# id: 'sides ; rails ; look'. Sides: <side>:<what>, side = l r (left, right when climbing) or a compass
# letter. What: p planting or lawn up to the steps, k flush kerb, b building, w wall of the wall list,
# c<thick>h<over the nosing> cheek wall, + at its end: white, n nothing. Rails: l, r = at the edge, a number
# = part of the width from the left. Look: concrete, pale, white, old, aggregate, slabs (natural stone),
# brick; 'stripe' = pale edges, 'dark' = dark rails, 'green', 'white' = colour of rails.
LOOK = {
 'UBC-6007': 'lr:p', 'UBC-3805': 'lr:p;l;slabs', 'UBC-7479': 'lr:p;l;pale', 'UBC-3804': 'lr:p;;pale', 'new-A07-1': 'l:p r:w',
 'UBC-5779': 'l:p r:w;l;concrete green', 'UBC-5822': 'lr:p;r;concrete green', 'UBC-5787': 'lr:p', 'UBC-5307': 'lr:p;;pale',
 'UBC-3801': 'lr:p;l r', 'UBC-5785': 'lr:p;;slabs', 'new-A18-1': 'lr:p;r;pale', 'UBC-835': 'l:k r:c.2h.35;.42 .58',
 'UBC-6871': 'lr:c.12h.2+;l r', 'new-A27-1': 'l:p r:w', 'UBC-5945': 'l:k r:b;l r;old', 'UBC-6844': 'l:p r:w;r;pale',
 'UBC-4074': 'lr:p;.2 .75;pale dark', 'UBC-955': 'lr:p;l;stripe dark', 'UBC-6395': 'lr:b;.35 .8', 'UBC-3799': 'l:p r:c.25h.35;.97;aggregate',
 'new-A45-1': 'lr:p;l;slabs', 'new-A45-2': 'lr:c.35h.5+;.22 .5 .82;pale', 'new-A45-3': 'l:n r:c.3h.3;.12 .41 .7;pale', 'new-A45-4': 'lr:p;;slabs',
 'new-A45-5': 'lr:p;;slabs', 'UBC-3904': 'l:b r:c.15h.9+;l .5 r', 'new-A47-1': 'l:c.5h.8+ r:p;;pale', 'new-A47-2': 'l:p r:n;;pale',
 'UBC-6875': 'l:c.2h.45+ r:p;;brick', 'UBC-5943': 'l:p r:c.25h.15', 'new-A58-1': 'l:k r:p', 'UBC-1077': 'lr:c.2h.5+;;stripe',
 'new-B03-1': 'lr:p;;seat', 'OSM-1380063684': 'lr:n;.5', 'UBC-4180': 'l:k r:c.3h.3;AT -65.45 56.2 -66.29 54.44, -63.96 55.49 -64.8 53.73', 'new-B06-1': 'l:p r:b',
 'UBC-5784': 'lr:p;l r', 'UBC-3809': 'lr:p', 'UBC-7375': 'lr:p;r;pale', 'UBC-5888': 'lr:p;r;pale', 'UBC-4353': 'lr:p;l r;pale',
 'UBC-6435': 'lr:p;;pale', 'UBC-5833': 'l:p r:k;AT -100.66 -13.82 -100.06 -12.67, r;pale dark', 'OSM-1492454658': 'lr:p;r',
 'new-B31-1': 's:c.25h.35+ n:p;AT 66.44 287.17 64.53 288.15',
 'UBC-654': 'n:c.3h.9 s:c.25h.9;', 'UBC-5429': 'lr:c.25h.9', 'UBC-653': 'lr:c.2h.9', 'new-C08-1': 'l:c.2h.9 r:w;.5', 'new-C09-1': 'lr:c.15h.12',
 'UBC-5518': 'lr:c.45h.3;l .23', 'UBC-5953': 'lr:c.7h.3', 'new-C12-1': 'l:k r:c.4h.3', 'UBC-5885': 'lr:p;r', 'UBC-4111': 'l:c.2h.4 r:b+',
 'OSM-1547816351': 'lr:c.4h.45;l r', 'UBC-5823': 's:c.25h.3 n:p;l .5 r', 'UBC-5887': 'lr:p', 'UBC-7438': 'e:c.2h.3 w:p;l',
 'OSM-1561143932': 'lr:c.3h.4;.06 .93 r', 'UBC-319': 'lr:k;l r;concrete dark', 'new-C29-1': 'lr:k', 'UBC-321': 's:k n:p;l r',
 'OSM-1560193468': 'lr:n', 'OSM-1560193462': 'lr:n', 'OSM-1560193445': 'lr:n', 'UBC-5788': 'lr:c.25h.3', 'UBC-5780': 'e:p w:c.2h.4;l r',
 'UBC-5781': 'lr:c.2h.4;r', 'UBC-5782': 'e:c.2h.4 w:p;l', 'UBC-5783': 'lr:c.2h.4;l r', 'UBC-6357': 'n:c.25h.35 s:p;l', 'UBC-5948': 'lr:p',
 'new-C44-1': 'lr:p', 'UBC-4061': 'n:c.3h.35 s:c.3h.35;l .1 r', 'UBC-5433': 'lr:p;l r', 'UBC-6837': 'l:c.3h.4 r:k;l r', 'UBC-7439': 'l:p r:c.2h.35;r',
 'OSM-1560193443': 'l:n r:c.3h.45;.33 .67', 'OSM-1573731288': 'lr:k;l r', 'OSM-1548214733': 'lr:p;l', 'OSM-1560193467': 'lr:c.25h.4',
 'OSM-1561143935': 's:c.2h.2 n:b;l .5 r', 'UBC-5393': 's:b n:c.3h.4;l .5 r', 'new-D12-1': 's:c.3h.4 n:b;l', 'UBC-6748': 'lr:c.2h.35;l',
 'UBC-2385': 'lr:p;l', 'UBC-1031': 'lr:p;r;old', 'UBC-5836': 'lr:p;l r', 'UBC-4283': 'l:c.2h.15 r:p', 'UBC-5460': 'lr:p;r', 'UBC-646': 'lr:c.4h.25;l r',
 'UBC-5944': 'lr:p;l', 'UBC-642': 'lr:k;l', 'new-D30-1': 'e:c.25h.4 w:k',
 'UBC-5786': 'l:p r:c.2h.3;r', 'UBC-3808': 'lr:c.25h.5;;stripe', 'new-E13-1': 'l:b r:c.25h.4;r', 'UBC-6295': 'lr:p;l .45 r', 'UBC-7163': 'lr:p;l .52 r',
 'UBC-6034': 'lr:p;r', 'UBC-6036': 'l:k r:p;l r;pale', 'UBC-6732': 'lr:p;l;concrete red', 'OSM-1567277187': 'l:c.25h.35 r:c.2h.35;r;concrete red',
 'OSM-1548984676': 'lr:p;l r', 'UBC-3802': 'l:w r:c.2h.3', 'UBC-5886': 'lr:p', 'UBC-7223': 'l:c.25h.35 r:p;l r', 'UBC-5892': 'lr:p;l r', 'UBC-6505': 'lr:p;r',
 'OSM-1569619875': 'lr:n;.3 .6;concrete white', 'UBC-5835': 'lr:p;l r;stripe dark', 'UBC-5829': 'lr:n;;pale', 'UBC-5434': 'l:c.2h.3 r:k;l', 'UBC-1126': 'l:k r:p;l',
 'OSM-1575571906': 'lr:p;l r;concrete dark', 'OSM-1575571908': 'lr:p;l r;concrete dark',
 'OSM-448239333': 'lr:p;;slabs', 'UBC-5946': 'l:p r:w;.5', 'OSM-666046491': 'l:k r:w;l', 'UBC-272': 'lr:c.22h.12', 'UBC-273': 'lr:c.22h.12',
 'OSM-1567025487': 'l:c.3h.9+ r:p;r;concrete white', 'UBC-5275': 'l:p r:c.2h.35;l .5 r', 'OSM-666046488': 'l:k r:k;r;slabs', 'OSM-666046489': 'l:w r:p;.5',
 'new-F13-1': 'lr:p;l;slabs', 'new-F16-1': 'lr:k;l r', 'new-F16-2': 'lr:k;l r', 'new-F16-3': 'lr:p;l r;concrete white', 'new-F17-1': 'lr:k;l r;concrete white',
 'new-F17-2': 'lr:k;l r;concrete white', 'UBC-5306': 'lr:p;l r', 'OSM-666222632': 'lr:c.3h.3;l r', 'new-F24-1': 'lr:k;l r;concrete white', 'UBC-5834': 'lr:p;l r;concrete white',
 'OSM-1566371084': 'lr:p;l r', 'OSM-1566371080': 'lr:p;l r', 'OSM-675696805': 'lr:p;l;concrete white', 'new-F28-1': 'lr:k;l r;concrete white', 'UBC-5269': 'lr:p;;pale',
 'UBC-5949': 'lr:p;l r', 'UBC-5662': 'lr:n;;stone', 'OSM-48982190': 'l:b r:w;l r',
 'UBC-5278': 'lr:p;l r', 'UBC-6836': 'lr:c.2h.3;l r', 'UBC-5824': 'lr:p;l r;concrete dark', 'UBC-5267': 'l:k r:p;l .5 r', 'UBC-3803': 'lr:p',
 'UBC-318': 'lr:c.2h.25;l r', 'UBC-512': 'lr:p', 'OSM-107395347': 'l:c.25h.3 r:p', 'OSM-666050938': 'lr:n', 'OSM-666050939': 'lr:c.25h.3;l r',
 'OSM-666050934': 'l:c.2h.3 r:p;l r', 'OSM-666050935': 'lr:p;l r', 'OSM-666050936': 'lr:p;l r', 'OSM-666050937': 'lr:n', 'OSM-1135359598': 'lr:c.25h.25;l r',
 'UBC-5831': 'lr:p;.5;pale', 'new-H74-1': 'lr:p;.5;pale', 'OSM-666050933': 'lr:n', 'OSM-666050932': 'lr:n'}

# What the numbers of a record do not say by themselves. landings: [from, to] along the run, m
MORE = {'UBC-5834': dict(landings=[[1.75, 2.75]]), 'UBC-4111': dict(wide=['r', 3.3]),
        # the model has these flights already, with walls and rails: the Nest (C32) and the wide steps at the Bosque (C08)
        **{i: dict(keep=True) for i in ('OSM-1560193445', 'OSM-1560193462', 'OSM-1560193468', 'new-C08-1')}}


def arr(v):
    return np.array(v, 'f8')


def left_of(d):
    return np.stack([d[..., 1], -d[..., 0]], -1)


def turned(line, ahead):
    """points of a riser from left to right for one who climbs towards the point ahead"""
    a = line[len(line)//2-(len(line) == 2)]-line[len(line)//2-(len(line) == 2)-(len(line) > 2)] if len(line) > 2 else line[1]-line[0]
    m = line.mean(0) if len(line) == 2 else (line[len(line)//2]+line[len(line)//2-1])/2
    return line if a@left_of(ahead-m) < 0 else line[::-1]


def mix(a, b, t):
    return a+(b-a)*t


def split_count(runs, n):
    """risers of the parts of a stair, from their lengths"""
    go = sum(runs)/max(n-len(runs), 1)
    k = [max(int(round(r/go))+1, 1) for r in runs]
    while sum(k) != n:
        d = np.sign(n-sum(k))
        e = [abs(r/max(q-1+d, .5)-go) if q+d >= 1 else 1e9 for r, q in zip(runs, k)]
        k[int(np.argmin(e))] += d
    return k


def part_lines(foot, top, n):
    return [mix(foot, top, i/max(n-1, 1)) for i in range(n)] if n > 1 else [foot]


def lines_of(q):
    """riser lines and risers per part of one record"""
    n, foot, top = int(q['count']), arr(q.get('foot_arc') or q['foot']), arr(q.get('top_arc') or q['top'])
    if q.get('riser_lines') or q.get('tiers'):
        L = [arr(l) for l in q.get('riser_lines') or q['tiers']]
        r = [f['count'] for f in q.get('flights', [])]
        return L, r if sum(r) == len(L) else [len(L)]
    run = float(q.get('run') or np.linalg.norm(top.mean(0)-foot.mean(0)))
    land = MORE.get(q['id'], {}).get('landings') or [[l['from'], l['to']] for l in q.get('landings') or [] if isinstance(l.get('from'), (int, float))]
    F = q.get('flights') or []
    if F and all('foot' in f for f in F):
        F = sorted(F, key=lambda f: np.linalg.norm(arr(f['foot']).mean(0)-foot.mean(0)))
        runs = [float(np.linalg.norm(arr(f['top']).mean(0)-arr(f['foot']).mean(0))) for f in F]
        k = [f['count'] for f in F] if all('count' in f for f in F) else split_count(runs, n)
        return [l for f, m in zip(F, k) for l in part_lines(arr(f['foot']), arr(f['top']), m)], k
    if F and all('risers' in f for f in F):
        return [mix(foot, top, r/run) for f in F for r in f['risers']], [len(f['risers']) for f in F]
    if F and all('risers_from' in f for f in F):
        out = []
        for f in F:
            a, b = (mix(foot, top, f[w]/run) for w in ('risers_from', 'to'))
            out += part_lines(a, b, f['count'])
        return out, [f['count'] for f in F]
    if any('at' in l for l in q.get('landings') or []):    # landings by their level: 1.2 m each
        y = [q['foot_y'], *[l['y'] for l in q['landings']], q['top_y']]
        rise = np.diff(y)
        go = (run-1.2*(len(y)-2))/(n-len(rise))
        k = split_count([max(r/(y[-1]-y[0])*n-1, .5)*go for r in rise], n)
        out, s = [], 0.
        for m in k:
            out += [mix(foot, top, (s+i*go)/run) for i in range(m)]
            s += (m-1)*go+1.2
        return out, k
    if land and land[-1][1] < run+.01:
        ends = [0, *[v for l in land for v in l], run]
        runs = [b-a for a, b in zip(ends[::2], ends[1::2])]
        k = split_count(runs, n)
        return [l for a, b, m in zip(ends[::2], ends[1::2], k) for l in part_lines(mix(foot, top, a/run), mix(foot, top, b/run), m)], k
    return part_lines(foot, top, n), [n]


def corner(records, ids, name):
    """several sides of one stepped edge as one line with mitred corners"""
    R = [records[i] for i in ids]
    out = []
    for w in ('foot', 'top'):
        l = [arr(r[w]) for r in R]
        p = [l[0][0]]
        for a, b in zip(l[:-1], l[1:]):
            d, e = a[1]-a[0], b[1]-b[0]
            t = np.linalg.solve(np.c_[d, -e], b[0]-a[0])
            p.append(a[0]+d*t[0])
        out.append(np.array([*p, l[-1][1]]))
    return part_lines(out[0], out[1], int(R[0]['count']))


def fan(q, straight):
    """the rounded steps at a street corner with the straight piece that goes on from them"""
    f, c = q['fan'], arr(q['fan']['centre'])
    a = np.radians(np.linspace(f['from_deg'], f['to_deg'], 13))
    ft, tp = (arr(straight[w])[::-1] for w in ('foot', 'top'))       # from the fan outwards
    n, out = len(f['risers_radii']), []
    d = tp.mean(0)-ft.mean(0)
    for i, r in enumerate(f['risers_radii']):
        arc = np.c_[c[0]+r*np.sin(a), c[1]-r*np.cos(a)]
        out.append(np.r_[arc, [ft[1]+d*(i-(n-5))/4]])
    return out


def side(code, S, climb, look):
    """[left, right] from the short codes"""
    out = [dict(kind='planting'), dict(kind='planting')]
    for s, what in re.findall(r'(\w+):(\S+)', code):
        for k in s:
            if k in 'lr':
                j = 'lr'.index(k)
            else:
                v = arr({'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}[k])
                j = 0 if v@left_of(climb) > 0 else 1
            m = re.fullmatch(r'c([\d.]+)h([\d.]+)(\+?)', what)
            out[j] = dict(kind='cheek', thick=float(m[1]), over=float(m[2]), **({'white': True} if m[3] else {})) if m else dict(kind={'p': 'planting', 'k': 'kerb', 'b': 'building', 'w': 'wall', 'n': 'none'}[what[0]], **({'reach': True} if what.endswith('+') else {}))
    return out


def rails(code, L):
    """places of the hand rails as parts of the width from the left"""
    out, mid = [], L[len(L)//2]
    if code.strip().startswith('AT'):
        g = sh.LineString(mid)
        for t in code.strip()[2:].split(','):
            v = [float(x) for x in t.split() if x not in 'lr']
            if len(v) == 4:
                p = sh.LineString(arr(v).reshape(2, 2)).interpolate(.5, normalized=True)
                out.append(round(float(g.project(p, normalized=True)), 3))
            else:
                out.append(0. if 'l' in t else 1.)
        return out
    return [dict(l=0., r=1.).get(t) if t in 'lr' else float(t) for t in code.split()]


def same(a, b):
    A, B = (sh.make_valid(sh.Polygon(np.r_[f['lines'][0], np.array(f['lines'][-1])[::-1]])).buffer(.1) for f in (a, b))
    return A.intersection(B).area/min(A.area, B.area)


def main():
    Q = {(q['place'], q['id']): q for q in json.loads(SOURCE.read_text(encoding='utf8')) if q['kind'] == 'steps' and q['use'].startswith('build')}
    by = {}
    for (p, i), q in Q.items():
        by.setdefault(i, q)
    done, out, log = set(), [], []
    order = {'high': 0, 'middle': 1, 'low': 2}
    for i, q in by.items():
        if i in done:
            continue
        ids, more = [i], {}
        once = q.get('build_once')
        twins = [j for j, r in by.items() if once and r.get('build_once') == once]
        if once and once.startswith('E47'):
            ids, parts = [j for j in twins], [3]
            L = corner(by, ['UBC-5829', 'OSM-1566371094', 'OSM-1566371075'], once)
            i, more = 'UBC-5829', dict(note='frame of three long steps round the lawn')
        elif i in ('OSM-1561143932', 'OSM-1561143983'):
            ids = ['OSM-1561143932', 'OSM-1561143983']
            L, parts = corner(by, ids, i), [8]
            i = ids[0]
        elif once == 'F12':
            ids = ['UBC-5275', 'OSM-1434713577']
            f = by['UBC-5275']
            L, up = fan(f, by['OSM-1434713577']), f['flights'][1]
            parts = [6, up['count']]
            L += part_lines(arr(up['foot']), arr(up['top']), up['count'])
            more = dict(part_levels=[[f['foot_y'], 84.75], [84.75, f['top_y']]], apart=True)
            i = 'UBC-5275'
        elif i == 'UBC-5662':
            slab = arr(q['slab']['outline'])
            edge = arr(q['foot'])
            u = (edge[1]-edge[0])/np.linalg.norm(edge[1]-edge[0])
            back = edge[0]+np.clip(((slab-edge[0])@u), 0, 7.4)[:, None]*u
            L, parts, more = [slab, back], [2], dict(edge=edge.round(3).tolist())
        else:
            L, parts = lines_of(q)
            if once and all(np.allclose(arr(by[j]['foot']).mean(0), arr(q['foot']).mean(0), atol=.05) for j in twins):
                ids = twins
            elif once == 'A36+A37':
                ids = twins
        done |= set(ids)
        q = by[i]
        ahead = [(L[k+1] if k+1 < len(L) else 2*L[k]-L[k-1]) if len(L) > 1 else arr(q['top']) for k in range(len(L))]
        mid = lambda l: l.mean(0) if len(l) == 2 else l[len(l)//2]
        L = [turned(l, mid(a) if len(l) == len(a) else a.mean(0)) for l, a in zip(L, ahead)]
        climb = mid(L[-1])-mid(L[0]) if len(L) > 1 else arr(q['top']).mean(0)-arr(q['foot']).mean(0)
        wide = MORE.get(i, {}).get('wide')
        if wide:
            for l in L:
                d = (l[1]-l[0])/np.linalg.norm(l[1]-l[0])
                l[1] = l[0]+d*wide[1]
        code = (LOOK.get(i, 'lr:p')+';;').split(';')
        look = code[2].split() or ['concrete']
        F = dict(id=i, ids=sorted(set(ids)), place=q['place'], lines=[l.round(3).tolist() for l in L], parts=[int(k) for k in parts], levels=[q['foot_y'], q['top_y']],
                 sure=q['sure'], spare=dict(high=1, middle=2).get(q['sure'], 3) if q['size'] != 'estimated' else 3, size=q['size'], error=q['error'],
                 sides=side(code[0], None, climb, look), rails=rails(code[1], L), look=look, **more)
        lev = [f.get('levels') for f in sorted(q.get('flights') or [], key=lambda f: np.linalg.norm(arr(f['foot']).mean(0)-arr(q['foot']).mean(0)) if 'foot' in f else 0)]
        if lev and all(lev):
            F['part_levels'] = lev
        if MORE.get(i, {}).get('keep'):
            F['keep'] = True
        if q['is'] == 'stepped ramp':
            F['ramp'] = True
        if len(parts) > 1 and 'apart' not in F:           # a long walk between two groups: two stairs, the ground between stays
            at = np.cumsum(parts)
            gap = [np.linalg.norm(mid(L[k])-mid(L[k-1])) for k in at[:-1]]
            if max(gap) > 4 and F.get('part_levels'):
                F['apart'] = True
        F['area'] = q['area']
        F['rank'] = order.get(q['sure'], 2)+(q['size'] == 'estimated')
        out.append(F)
    # the same flight measured twice under two names
    keep = []
    for f in sorted(out, key=lambda f: (f['rank'], f['id'].startswith('new'))):
        k = next((g for g in keep if abs(g['lines'][0][0][0]-f['lines'][0][0][0]) < 60 and same(f, g) > .5), None)
        if k:
            k['ids'] = sorted({*k['ids'], *f['ids']})
            log.append(f"{f['id']} ({f['place']}) is {k['id']} ({k['place']})")
        else:
            keep.append(f)
    # a wall of the list that runs along a side is built with the walls: no cheek there
    import shapely as sh
    walls = [q for q in json.loads(SOURCE.read_text(encoding='utf8')) if q['is'] == 'wall' and q['use'].startswith('build') and len(q.get('line') or []) > 1]
    band = sh.union_all([sh.LineString(arr([c[:2] for c in q['line']])).buffer(.6) for q in walls])
    for f in keep:
        for s in (0, 1):
            if f['sides'][s]['kind'] == 'cheek':
                e = sh.LineString([l[-s] for l in f['lines']]) if len(f['lines']) > 1 else sh.Point(f['lines'][0][-s])
                if sh.intersection(e, band).length > .5*max(e.length, .1):
                    f['sides'][s] = dict(kind='wall')
                    log.append(f"{f['id']} ({f['place']}): the {'right' if s else 'left'} side is a wall of the walls list")
    (HERE/'places').mkdir(exist_ok=True)
    for a in 'ABCDEFGH':
        rows_ = [{k: v for k, v in f.items() if k not in ('rank', 'area')} for f in sorted(keep, key=lambda f: (f['place'], f['id'])) if f['area'] == a]
        text = ',\n  '.join(json.dumps(f, ensure_ascii=False) for f in rows_)
        (HERE/'places'/f'{a}.json').write_text('{"area": "%s", "source": "made by measured.py from the 2025 air photo (Metro Vancouver, open licence) and the 2025 survey",\n "flights": [\n  %s\n]}\n' % (a, text), encoding='utf8')
        print(a, len(rows_), 'stairs for', sum(len(f['ids']) for f in rows_), 'records')
    print(len(by), 'records,', len(keep), 'stairs')
    print('\n'.join(log))
    missing = [i for i in by if not any(i in f['ids'] for f in keep)]
    print('without a stair:', missing, '; without a look:', [f['id'] for f in keep if f['id'] not in LOOK])
    return keep


if __name__ == '__main__':
    main()
