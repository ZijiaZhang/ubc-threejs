"""list.json out of the result of the photo comparison. Needs folders that are not in the repository;
place.py and check.py only read list.json.

    python make_list.py <things folder (result.json, work-join)> <inventory folder> <public folder of the start commit> [names.json]

Only what was measured on the 2025 photo goes in, with ids of its own: A.. new things, M.. things of the model
that move, H.. things of the model that go. Names and positions of other lists stay out. The optional last file
gets own id -> id of the result, for looking things up; do not commit it.

Things of the model are named by their corners: {file: [first corner, number, ..]}, with the number of corners
of the file beside it, which must still be the same when place.py runs.

seen.py holds what a closer look told later; it is applied last."""
import csv
import gzip
import json
import math
import re
import sys
from pathlib import Path
import numpy as np
import shapely as sh
sys.path.insert(1, str(Path(__file__).resolve().parents[1]/'ground25'))
import codec
import seen

HERE = Path(__file__).resolve().parent
THINGS, INV, PUBLIC = map(Path, sys.argv[1:4])
JOIN = THINGS/'work-join'
read = lambda p: json.loads(Path(p).read_text(encoding='utf8'))
R = {r['id']: r for r in read(THINGS/'result.json')['records']}
PAIRED, O = read(JOIN/'paired.json'), read(JOIN/'model.json')
G, NO = PAIRED['G'], len(O)
# The seat rows of the garden theatre, measured along their middle, and the two flights that cut them (1.8 m)
ROWS = {
    (459.5, 1373.2): [[460.07, 1365.31], [459.24, 1366.87], [458.42, 1368.88], [457.83, 1371.08], [457.56, 1373.47], [457.65, 1375.48], [457.87, 1377.13], [458.42, 1378.6], [459.33, 1380.34], [460.34, 1381.81], [461.17, 1382.82], [462.6, 1384.3]],
    (463.0, 1371.9): [[469.11, 1361.7], [467.58, 1362.19], [465.93, 1363.02], [464.28, 1364.03], [462.73, 1365.31], [461.53, 1366.87], [460.52, 1368.7], [459.79, 1370.72], [459.43, 1372.73], [459.37, 1374.57], [459.48, 1376.4], [459.98, 1377.87], [460.8, 1379.52], [461.9, 1380.98], [463.0, 1382.08], [463.92, 1382.91], [464.4, 1383.4]],
    (464.6, 1372.1): [[470.33, 1363.2], [468.5, 1363.47], [466.67, 1364.3], [465.11, 1365.4], [463.73, 1366.59], [462.63, 1368.33], [461.72, 1370.35], [461.26, 1372.37], [461.2, 1374.2], [461.39, 1375.67], [461.72, 1377.13], [462.45, 1378.6], [463.55, 1380.25], [464.83, 1381.44], [466.02, 1382.17]],
    (466.0, 1372.5): [[471.07, 1365.03], [469.6, 1365.25], [467.95, 1365.91], [466.48, 1366.78], [465.11, 1367.78], [464.01, 1369.43], [463.33, 1371.27], [463.06, 1373.1], [463.04, 1374.57], [463.22, 1375.67], [463.73, 1377.13], [464.65, 1378.69], [465.93, 1379.97], [467.4, 1380.95]],
}
FLIGHTS = [(460.2, 1363.7), (467.2, 1369.8)], [(456.5, 1377.5), (466.5, 1374.7)]
PATHS = {(t['cls'], t['x'], t['z']): t for t in PAIRED['T']}
names = read(INV/'names.json')
nature = {r['name']: r['nature'] for r in csv.DictReader(open(INV/'objects.csv', encoding='utf-8-sig'))}
z = np.load(INV/'w'/'pieces.npz')
OB, LO, HI, TOP = (z[k] for k in ('object', 'lo', 'hi', 'top'))
OF = np.load(INV/'w'/'ids.npz')['of']
PA = np.load(JOIN/'piece_asm.npy')
FILES = read(INV/'things.json')['files']
LAMPS = read(INV/'lamps.json')
thing_name = np.array([nature.get(n) == 'thing' for n in names]+[False])
box = {'props/'+'_'.join(map(str, r[:3])): r[3:7] for r in read(PUBLIC/'props/index.json')}
for k, v in read(PUBLIC/'props/cells/index.json').items():
    for n, q in enumerate(v):
        box[f'props/cells/{k}_{n}'] = q[:4]

# What the pictures say where a thing of the model and a thing of the photo are not simply the same thing at two places.
# new: put the measured thing as a new one; the old one stays, or goes with gone (all of it) / gone_near (that many next to the place)
SPECIAL = {
    'T0077': dict(turn=0), 'T0084': dict(turn=0),
    'T0078': dict(pair=.5), 'T0080': dict(pair=.5), 'T0081': dict(pair=.5), 'T0083': dict(pair=.5),
    'T0913': dict(pair=.33), 'T0914': dict(pair=.33), 'T0915': dict(pair=.33),
    'T0079': dict(new=True), 'T0082': dict(new=True), 'T1427': dict(new=True), 'T1428': dict(new=True), 'T2450': dict(new=True),
    'T2798': dict(new=True), 'T0483': dict(new=True), 'T0484': dict(new=True),
    'T0085': dict(new=True, gone=True), 'T0086': dict(new=True, gone=True),
    'T0178': dict(new=True, gone_near=4), 'T0716': dict(new=True, gone=True), 'T0482': dict(new=True, gone=True),
    'T0717': dict(turn=0), 'T1425': dict(turn=0), 'T1426': dict(turn=0), 'T2222': dict(turn=0),
    'T1430': dict(back=(-1, 0)), 'T1429': dict(back=(0, -1)),
    'T1431': dict(to=(641.05, 265.15), back=(0, 1)), 'T1432': dict(gone=True, of='T1431'),
    'T0820': dict(stones=[(174.9, -21.7, 174.82, -18.68), (172.3, -21.5, 173.2, -18.08), (177.0, -21.9, 176.2, -19.22)]),
}
for k in ('T0533', 'T0534', 'T0535', 'T0536', 'T0537', 'T0573', 'T0574'):
    SPECIAL[k] = dict(stay='one roof 75 to 105 m long: platform, kerbs, cables and lamps would have to follow')
DONE = {'T0824', 'T0825'}                 # two of the three stones of T0820
# taken out: high sureness or two looks, and these: posts on empty paving or on the roadway
GONE = {f'T{n:04d}' for n in (*range(376, 382), 1077, 1078, 1079, 1080)}
NO_MESH = {'T0540': 'glass roof of 82 m', 'T2555': 'a pond needs ground of its own', 'T2556': 'a splash pad needs ground of its own'}

order = np.argsort(PA, kind='stable')
first = np.searchsorted(PA[order], np.arange(PA.max()+2))
groups = np.argsort(OF, kind='stable')
gfirst = np.searchsorted(OF[groups], np.arange(65537))
_piece = {}


def corner_pieces(f):
    if f['path'] not in _piece:
        with open(INV/'corner-piece.bin.gz', 'rb') as b:
            b.seek(f['piece_at'][0])
            _piece[f['path']] = np.frombuffer(gzip.decompress(b.read(f['piece_at'][1])), '<u4')
    return _piece[f['path']]


def whole(ps):
    """the pieces of the thing: its rigid groups, unless they are a large set, and small parts of other objects inside it"""
    a, b = LO[ps].min(0), HI[ps].max(0)
    out = [ps]
    for g in np.unique(OF[ps]):
        if g > 1:
            q = groups[gfirst[g]:gfirst[g+1]]
            if (HI[q].max(0)-LO[q].min(0)-(b-a) < (1.2, 3., 1.2)).all():
                out.append(q)
    near = np.flatnonzero((LO[:, 0] > a[0]-.2) & (HI[:, 0] < b[0]+.2) & (LO[:, 2] > a[2]-.2) & (HI[:, 2] < b[2]+.2) & (TOP > .03) & thing_name[OB])
    return np.unique(np.concatenate(out+[near]))


def corners(ps):
    """{file: [first, number, ..]}, number of corners of these files, positions"""
    a, b = LO[ps].min(0)-.1, HI[ps].max(0)+.1
    C, N, P = {}, {}, []
    for f in FILES:
        q = box[f['path'][:-4]]
        if q[0] < b[0] and q[2] > a[0] and q[1] < b[2] and q[3] > a[2]:
            on = np.isin(corner_pieces(f), ps)
            if on.any():
                i = np.flatnonzero(on)
                cut = np.flatnonzero(np.diff(i) > 1)
                s, e = i[np.r_[0, cut+1]], i[np.r_[cut, len(i)-1]]
                C[f['path']] = np.c_[s, e-s+1].ravel().tolist()
                N[f['path']] = f['corners']
                P.append(codec.Tile(codec.load(f['path'], PUBLIC).raw).xyz[i])
    return C, N, np.concatenate(P)


def rect(p):
    c = np.array(sh.minimum_rotated_rectangle(sh.MultiPoint(p[:, [0, 2]])).exterior.coords)
    e = c[1]-c[0], c[2]-c[1]
    l = [np.hypot(*v) for v in e]
    k = int(np.argmax(l))
    return c[:4].mean(0), l[k], l[1-k], math.degrees(math.atan2(-e[k][1], e[k][0])) % 180


def behind(p):
    """direction (x, z) in which the back of a bench stands"""
    y = p[:, 1]-p[:, 1].min()
    if y.max() < .75:
        return None
    v = p[y > .75*y.max()][:, [0, 2]].mean(0)-(p[:, [0, 2]].min(0)+p[:, [0, 2]].max(0))/2
    return v/np.hypot(*v) if np.hypot(*v) > .05 else None


def spun(v, turn):
    a = math.radians(turn)
    return np.array([v[0]*math.cos(a)+v[1]*math.sin(a), -v[0]*math.sin(a)+v[1]*math.cos(a)])


def group(x, z_, name):
    q = [g for g in G if abs(g['x']-x) < .006 and abs(g['z']-z_) < .006]
    q = [g for g in q if name in g['n']] or q
    if not q:
        raise SystemExit(f'nothing of the model at {x}, {z_}')
    return [order[first[a]:first[a+1]] for a in (O[k]['a'] for k in q[0]['m'] if k < NO)]


def words(s):
    """the kind without the numbers of lists"""
    s = re.sub(r'\([^()]*\b(?:n\d{2,3}|\d{4})\b[^()]*\)', '', s or '')
    s = ''.join(q for q in re.split(r'(?=[;,])', s) if not re.search(r'\b(?:n\d{2,3}|\d{4})\b', q))
    return re.sub(r'\s*\(goes on[^)]*\)', '', s).replace('  ', ' ').strip(' ;,')


ADD, MOVE, HIDE, STAY, NAMES = [], [], [], [], {}


def own(kind, r):
    L = dict(A=ADD, M=MOVE, H=HIDE)[kind]
    k = f"{kind}{max((int(q['id'][1:]) for q in L), default=0)+1:03d}"
    NAMES[k] = r['id']
    return k


def add(r, at=None):
    if r['id'] in NO_MESH:
        STAY.append(dict(cls=r['cls'], x=r['x'], z=r['z'], why=NO_MESH[r['id']]))
        return
    t = PATHS.get((r['cls'], r['x'], r['z'])) or {}
    pts, kind = t.get('pts'), words(r['kind'])
    if 'single yellow seats' in kind:                          # their places are in the words
        pts = [[float(a), float(b)] for a, b in re.findall(r'(\d+\.\d)/(-?\d+\.\d)', kind)]
        kind = re.sub(r'\s*\([^)]*\)', '', kind)
    d = dict(cls=r['cls'], kind=kind, x=r['x'], z=r['z'], angle=r['angle'], length=r['length'], width=r['width'], count=r['count'] or 1,
             walk=r['walk'], sure=r['sure'])
    if r['loose']:
        d['loose'] = True
    single = r['cls'] in ('big stones', 'planter', 'seating group') and pts and 'line of the row' not in kind and ('points' in kind or len(pts) > 2 or r['count'] == len(pts))
    if r['cls'] == 'bollards' and r['posts']:
        for p in r['posts']:
            if 'model_x' not in p:
                ADD.append(dict(id=own('A', r), **{**d, 'x': p['x'], 'z': p['z'], 'count': 1, 'length': None}))
    elif single:
        for x, z_ in pts:
            ADD.append(dict(id=own('A', r), **{**d, 'x': x, 'z': z_, 'count': 1}))
    elif r['cls'] == 'big stones' and (r['count'] or 1) > 1 and (r['count'] < 15 or pts):      # a row: stones one by one on the ground
        n, a = r['count'], math.radians(r['angle'] or 0)
        line = sh.LineString(pts) if pts and len(pts) > 1 else sh.LineString([(r['x']-s*math.cos(a)*(r['length']/2-.3), r['z']+s*math.sin(a)*(r['length']/2-.3)) for s in (1, -1)])
        for k in range(n):
            p = line.interpolate(k/(n-1), normalized=True)
            ADD.append(dict(id=own('A', r), **{**d, 'x': round(p.x, 2), 'z': round(p.y, 2), 'count': 1, 'length': None, 'row': True}))
    else:
        if (r['x'], r['z']) in ROWS:
            q = sh.LineString(ROWS[r['x'], r['z']]).difference(sh.union_all([sh.LineString(f).buffer(.9, cap_style='flat') for f in FLIGHTS]))
            d['path'] = [np.round(g.coords, 2).tolist() for g in q.geoms if g.length > 1.]
        elif pts and len(pts) > 2:
            d['path'] = pts
        ADD.append(dict(id=own('A', r), **d))


def gone(r, ps, why, when=None):
    C, N, p = corners(whole(ps))
    HIDE.append(dict(id=own('H', r), cls=r['cls'], x=round(float(p[:, 0].min()+p[:, 0].max())/2, 2), z=round(float(p[:, 2].min()+p[:, 2].max())/2, 2), why=why, **({'when': when} if when else {}), walk=r['walk'], corners=C, of=N))


def move(r, ps, to, s, single=True):
    C, N, p = corners(ps if s.get('exact') else whole(ps))
    c, l, w, angle = rect(p)
    if r['cls'] in ('street lamp', 'emergency phone', 'guide post or board', 'hydrant', 'bollards'):
        q = p[p[:, 1] < p[:, 1].min()+.35]
        c = (q[:, [0, 2]].min(0)+q[:, [0, 2]].max(0))/2
    turn = 0.
    if single and r['angle'] is not None and l > 1.3*w and 'turn' not in s:
        if r['cls'] == 'bike rack':
            m = np.array([[(LO[g].min(0)+HI[g].max(0))[k]/2 for k in (0, 2)] for g in (ps[OF[ps] == g] for g in np.unique(OF[ps]))])
            if len(m) > 1:                     # direction of the row, not of a hoop
                u = np.linalg.svd(m-m.mean(0))[2][0]
                angle = math.degrees(math.atan2(-u[1], u[0])) % 180
        turn = (r['angle']-angle+90) % 180-90
    b = behind(p)
    if s.get('back') is not None and b is not None and spun(b, turn)@np.array(s['back']) < 0:
        turn += 180 if turn < 0 else -180
    d = dict(id=own('M', r), cls=r['cls'], walk=r['walk'], at=np.round(c, 3).tolist(), to=[round(v, 3) for v in to], turn=round(turn, 1), size=[round(l, 2), round(w, 2)], corners=C, of=N)
    if s.get('pair'):                          # two benches back to back, the model has one
        v = spun(b, turn) if b is not None else spun(spun(np.array([1., 0]), angle), turn+90)
        d['to'] = np.round(np.array(to)-v*s['pair'], 3).tolist()
        d['copies'] = [dict(to=np.round(np.array(to)+v*s['pair'], 3).tolist(), turn=round(turn+180, 1))]
    if r['cls'] == 'street lamp':
        d['lamp'] = int(r['model']['name'].split()[-1])
    MOVE.append(d)


def take(r):
    s, m = SPECIAL.get(r['id'], {}), r['model']
    if r['id'] in DONE:
        return
    if r['state'] == 'add':
        return add(r)
    if r['state'] == 'take out':
        if r['id'] in GONE or r['sure'] == 'high' or r['looks'] > 1:
            gone(r, np.concatenate(group(m['x'], m['z'], m['name'])), 'clear ground on the photo')
        else:
            STAY.append(dict(cls=r['cls'], x=r['x'], z=r['z'], why='not on the photo, seen once with middle sureness: stays'))
        return
    if 'stay' in s:
        STAY.append(dict(cls=r['cls'], x=r['x'], z=r['z'], why=s['stay']))
        return
    if r['cls'] == 'street lamp':
        l = LAMPS[int(m['name'].split()[-1])]
        if l['group'] < 2:
            raise SystemExit('lamp without a post of its own')
        return move(r, groups[gfirst[l['group']]:gfirst[l['group']+1]], (r['x'], r['z']), s)
    if r['posts']:
        for p in r['posts']:
            if 'model_x' in p:
                move(r, np.concatenate(group(p['model_x'], p['model_z'], m['name'])), (p['x'], p['z']), s, single=False)
        return
    parts = group(m['x'], m['z'], m['name'])
    if 'stones' in s:
        for x, z_, a, b in s['stones']:
            q = min(np.unique(np.concatenate(parts+[np.flatnonzero((np.abs(LO[:, 0]+HI[:, 0]-2*a) < .6) & (np.abs(LO[:, 2]+HI[:, 2]-2*b) < .6) & np.isin(OB, OB[parts[0]]))])),
                    key=lambda i: math.hypot((LO[i, 0]+HI[i, 0])/2-a, (LO[i, 2]+HI[i, 2])/2-b))
            move(r, np.array([q]), (x, z_), dict(turn=0))
        return
    if s.get('new'):
        add(r)
    if s.get('gone') or s.get('gone_near'):
        far = lambda q: math.hypot((LO[q, 0].min()+HI[q, 0].max())/2-r['x'], (LO[q, 2].min()+HI[q, 2].max())/2-r['z'])
        gone(r, np.concatenate(sorted(parts, key=far)[:s.get('gone_near')]), 'stands at the measured place now, in its real shape',
             next(k for k, v in reversed(NAMES.items()) if v == s.get('of', r['id'])))
    elif not s.get('new'):
        move(r, np.concatenate(parts), s.get('to') or (r['x'], r['z']), s)


for r in sorted(R.values(), key=lambda r: (r['walk'] is None, r['id'])):
    if r['state'] in ('add', 'move', 'take out') and (r['state'] == 'take out' or r['source'] == 'photo 2025'):
        take(r)


def twice():
    """new posts that are there already: measured twice, or in a row that the model has with another spacing"""
    size, mid = HI-LO, (HI+LO)/2
    post = np.flatnonzero((size[:, 0] < .4) & (size[:, 2] < .4) & (size[:, 1] > .55) & (size[:, 1] < 1.4) & thing_name[np.minimum(OB, len(names))])
    away = np.array([m['at'] for m in MOVE if m['cls'] == 'bollards']+[(h['x'], h['z']) for h in HIDE])
    p = mid[post][:, [0, 2]]
    p = p[np.hypot(*(p[:, None]-away).transpose(2, 0, 1)).min(1) > .25]
    kept = [m['to'] for m in MOVE if m['cls'] == 'bollards']
    for r in [r for r in ADD if r['cls'] == 'bollards' and r['count'] == 1]:
        a, b = (np.hypot(*(np.array(q)-[r['x'], r['z']]).T).min() for q in (p, kept or [(1e9, 1e9)]))
        if a < (1.1 if 'row' in r['kind'] else .8) or b < .5:
            ADD.remove(r)
            STAY.append(dict(cls=r['cls'], x=r['x'], z=r['z'], why='the same post is in the list twice' if b < .5 else f'the model has this post {a:.1f} m beside'))
        else:
            kept.append((r['x'], r['z']))


def looked():
    """what the pictures at eye height said (look.py)"""
    # one post of this row was measured against a hydrant of the model: that one stays, the post is new
    old, r = next(m for m in MOVE if NAMES[m['id']] == 'T1076' and m['size'][0] > .4), R['T1076']
    ADD.append(dict(id=own('A', r), cls=r['cls'], kind=words(r['kind']), x=old['to'][0], z=old['to'][1], angle=r['angle'], length=None, width=None, count=1, walk=r['walk'], sure=r['sure']))
    # the bowls of flowers of the model stand where the photo has five: on the turning circle of University Boulevard
    five = [r for r in ADD if NAMES[r['id']] in ('T0651', 'T0652', 'T0653', 'T0654', 'T0655')]
    for n in ('', '.001', '.002'):
        ps = np.flatnonzero(OB == names.index('Walk | Planted bowl'+n))
        at = (LO[ps].min(0)+HI[ps].max(0))[[0, 2]]/2
        to = min(five, key=lambda r: math.hypot(r['x']-at[0], r['z']-at[1]))
        five.remove(to), ADD.remove(to)
        move(R[NAMES[to['id']]], ps, (to['x'], to['z']), dict(turn=0, exact=True))       # the flowers of the next bowl hang over
        MOVE[-1]['road'] = True
    for r in five:                             # the other two are new ones: a copy of a bowl has 20000 triangles
        r['road'] = True
    MOVE.remove(old)


def lamp(n):
    """corners of a lamp of the model with a post of its own, where it stands, and the corners of the street names on it"""
    k = LAMPS[n]['group']
    if k < 2:
        raise SystemExit('lamp without a post of its own')
    ps = groups[gfirst[k]:gfirst[k+1]]
    C, N, p = corners(ps)
    y = LO[ps, 1].min()
    blades = ps[(LO[ps, 1] > y+2.45) & (HI[ps, 1] < y+3.2)] if any(re.search('Street (?:names|lettering)', names[o]) for o in np.unique(OB[ps])) else ps[:0]
    q = p[p[:, 1] < p[:, 1].min()+.35][:, [0, 2]]
    return C, N, *np.round((q.min(0)+q.max(0))/2, 2).tolist(), corners(blades)[0] if len(blades) else None


twice()
looked()
seen.apply(ADD, MOVE, HIDE, STAY, lamp)
out = dict(credit='Contains information licensed under the Open Government Licence - Metro Vancouver (ortho photo 2025).',
           units='metres, x east, z south; angle, facing and turn in degrees counter-clockwise from east, seen from above',
           add=ADD, move=MOVE, hide=HIDE, stay=STAY)
line = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))
(HERE/'list.json').write_text('{\n'+',\n'.join(f'{line(k)}:'+('[\n'+',\n'.join(map(line, v))+'\n]' if isinstance(v, list) else line(v)) for k, v in out.items())+'\n}\n', encoding='utf8', newline='\n')
if len(sys.argv) > 4:
    Path(sys.argv[4]).write_text(json.dumps(NAMES))
print({k: len(v) for k, v in out.items() if isinstance(v, list)})
