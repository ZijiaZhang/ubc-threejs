"""Step 12: the lists for the models and for the page: <out>/kinds.json, places.json, take.npz, sunk.npz, stay.json.

python write.py <out>

kinds.json   {finishes, kinds: [...], shares: [...]}. The page reads id, paint and walk of a kind; everything else is for the one who models it.
places.json  {tiles: [files], places: [...]}: kind, foot (x, y, z), yaw in degrees counter-clockwise from east, scale along the axes of the
             model, up (the slope, if it leans), paint (colours in the order of the kind's paint), faces {row of tiles: [[from, to), ...]}
take.npz     the same triangles as one table (row = place), as tools/lod-small/pack.mjs reads it
sunk.npz     triangles of old things that tools/things25 has let into the ground: nobody sees them
stay.json    small things that stay in the tiles, with the reason"""
import collections
import struct
import time
from live import *
import numpy as np
import codec
import fit
from gather import names
from merge import Units
from prove import frame
from table import FAMILY, STAY, kinds, share_of

FINISH = {0: 'paint or plastic', 1: 'dark glass', 2: 'metal', 3: 'rubber', 4: 'stone or concrete', 5: 'timber', 6: 'water', 8: 'leaves', 9: 'loose paver', 10: 'terrace seat',
          64: 'lens that glows', 129: 'clear glass'}


def git(path):
    b = subprocess.run(['git', '-C', str(ROOT), 'cat-file', 'blob', 'HEAD:'+path], check=True, capture_output=True).stdout
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


class Barriers:
    """cells of 0.2 m where ground/barriers.bin stops a body (src/covered.js)"""

    def __init__(self):
        b = git('public/ground/barriers.bin')
        n, total = struct.unpack_from('<II', b)
        head = np.frombuffer(b, '<i2', 4*n, 8).reshape(4, n).astype(int)
        by = np.frombuffer(b, 'u1', 2*total, 8+8*n).reshape(2, total).astype(int)
        k = np.repeat(np.arange(n), head[3])
        tag = by[0]
        self.key = self.name(head[0][k]*8+(tag & 7), head[1][k]*8+(tag >> 3 & 7))
        self.y = .1*(head[2][k]+((tag >> 7) << 8)+by[1])
        self.open = tag >> 6 & 1
        o = np.argsort(self.key, kind='stable')
        self.key, self.y, self.open = self.key[o], self.y[o], self.open[o]

    @staticmethod
    def name(i, j):
        return (i+65536)*(1 << 20)+j+65536

    def shut(self, x, z, y):
        """share of the cells below these points that are shut at the height y"""
        q = np.unique(self.name(np.floor(x/.2).astype(int), np.floor(z/.2).astype(int)))
        a, b = np.searchsorted(self.key, q), np.searchsorted(self.key, q, 'right')
        n = 0
        for i, j in zip(a, b):
            d = np.abs(self.y[i:j]-y)+.001*(1-self.open[i:j])
            if len(d) and d.min() < .5:
                n += self.open[i:j][d.argmin()] == 0
        return n/len(q)


def ranges(f):
    f = np.sort(f)
    c = np.flatnonzero(np.diff(f) != 1)
    return [[int(a), int(b)+1] for a, b in zip(f[np.r_[0, c+1]], f[np.r_[c, len(f)-1]])]


def main(out):
    t0 = time.time()
    out = Path(out)
    U = Units('units2.npz')
    P = dict(np.load(WORK/'placed.npz', allow_pickle=True))
    R = dict(np.load(WORK/'proof.npz'))
    mats = json.loads((WORK/'materials.json').read_text(encoding='utf8'))
    z2 = np.load(WORK/'kinds2.npz')
    K = kinds(dict(zip(z2['names'].tolist(), z2['firsts'].tolist())))
    s = np.load(WORK/'small.npz')
    tile, tier, face = s['tile'], s['tier'], s['face']
    T = json.loads((WORK/'tiles.json').read_text())
    N = names()+['2025']
    C = np.memmap(WORK/'small.u8', 'u1', 'r').reshape(-1, 4)
    lamps = np.array(json.loads(git('public/finishes/street-lamps.json')), 'f8')
    B = Barriers()
    order = {k[0]: i for i, k in enumerate(K)}
    row = np.array(sorted(range(len(P['kind'])), key=lambda i: (order[P['kind'][i]], P['unit'][i])))
    P, R = {k: v[row] for k, v in P.items()}, {k: v[row] for k, v in R.items()}
    n = len(row)
    units = P['unit']
    assert len(np.unique(units)) == n and (R['unit'] == units).all()

    # which row of the street lamps belongs to which thing (x, height of the light, z, height above the ground, reach, type)
    box = np.array([np.r_[U.box(i)] for i in units])
    hang = [[] for _ in range(n)]
    lit = np.array([k.startswith(('lamp', 'hawthorn', 'flood', 'bollard', 'path', 'light', 'mast', 'phone', 'floor', 'paving', 'help')) for k in P['kind']])
    for l, (x, y, z, h, r, kind) in enumerate(lamps):
        d = np.maximum(np.maximum(box[:, 0]-x, x-box[:, 3]), 0)**2+np.maximum(np.maximum(box[:, 2]-z, z-box[:, 5]), 0)**2
        m = (d < .4**2) & (box[:, 4] > y-.6) & (box[:, 1] < y+.3)
        if m.any():
            q = np.flatnonzero(m)
            hang[min(q, key=lambda i: (not lit[i], np.hypot((box[i, 0]+box[i, 3])/2-x, (box[i, 2]+box[i, 5])/2-z)))].append(l)

    places, used = [], {}
    tk_tile, tk_face, tk_thing = [], [], []
    rows = []
    paints = {}
    for name, *_ in K:
        # colours that differ from place to place, the three that show most
        m, r = mats[name], np.flatnonzero(P['kind'] == name)
        ink = np.array([P['ink'][i] for i in r])
        d = np.where(ink >= 0, np.abs(ink-np.array(m['ink'])[None]), 0).max(2)
        want = [(m['share'][b]*np.minimum(d[:, b], 60).mean(), b) for b in range(d.shape[1]) if m['share'][b] > .015 and (d[:, b].max() > 14 or (d[:, b] > 8).mean() > .2)]
        paints[name] = [b for _, b in sorted(want, reverse=True)[:3]]
    for i in range(n):
        name, u = str(P['kind'][i]), int(units[i])
        t = U.tris(u)
        x, y, z = (round(float(v), 4) for v in P['at'][i])
        p = dict(kind=name, x=x, y=y, z=z, yaw=round(float(P['yaw'][i]) % 360, 2))
        if np.abs(P['scale'][i]-1).max() > .002:
            p['scale'] = [round(float(v), 4) for v in P['scale'][i]]
        if P['up'][i][1] < .99999:
            p['up'] = [round(float(v), 5) for v in P['up'][i]]
        m, b = mats[name], paints[name]
        if b:
            own = [P['ink'][i][q].tolist() if min(P['ink'][i][q]) >= 0 else m['ink'][q] for q in b]
            if max(abs(a-c) for q, o in zip(b, own) for a, c in zip(o, m['ink'][q])) > 4:
                p['paint'] = own
        c = float(R['cover'][i].min())
        if c < .95:
            p['fit'] = [round(c, 2), round(float(R['off'][i].max()), 3)]
        if hang[i]:
            p['lamps'] = hang[i]
        p['faces'] = {}
        for k in np.unique(tile[t]):
            q = used.setdefault(int(k), len(used))
            f = face[t[tile[t] == k]]
            p['faces'][str(q)] = ranges(f)
            tk_tile.append(np.full(len(f), q, 'u2')), tk_face.append(f), tk_thing.append(np.full(len(f), i, 'i4'))
        places.append(p)
        v = np.asarray(U.V[t], 'f8')
        fl = float(P['at'][i][1]) if U.floor[u] < -1e8 else float(U.floor[u])
        low = v[tier[t] < 2]
        q = v.reshape(-1, 3)
        q = np.concatenate([q, v.mean(1)])
        near = q[(q[:, 1] > fl+.12) & (q[:, 1] < fl+1.6)]
        rows.append(dict(tris=np.bincount(tier[t], minlength=3), faces=len(low) > 0 and bool((np.ptp(low[:, :, 1], 1) > .12).any() and low[:, :, 1].max() > fl+.35),
                         shut=B.shut(near[:, 0], near[:, 2], fl) if len(near) else 0.))
    tk = dict(tile=np.concatenate(tk_tile), face=np.concatenate(tk_face).astype('u4'), thing=np.concatenate(tk_thing))
    # no triangle twice, and the files are those of the commit
    assert len(np.unique(tk['tile'].astype('u8') << 32 | tk['face'])) == len(tk['face'])
    files = [T[k]['path'] for k in used]
    corners, wrong = [], 0
    o = np.argsort(tk['tile'], kind='stable')
    ends = np.searchsorted(tk['tile'][o], np.arange(len(files)+1))
    allt = np.concatenate([U.tris(int(u)) for u in units])
    back = {}
    for j, k in enumerate(used):
        t = codec.Tile(read(files[j]))
        corners.append(t.n)
    # the triangles by their numbers, read from the files again
    at = np.empty(len(tk['face']), int)
    c = 0
    for i, u in enumerate(units):
        t = U.tris(int(u))
        for k in np.unique(tile[t]):
            q = t[tile[t] == k]
            at[c:c+len(q)] = q
            c += len(q)
    for j in range(0, len(files)):
        t = codec.Tile(read(files[j]))
        q = o[ends[j]:ends[j+1]]
        wrong += int((np.abs(t.xyz[t.index[tk['face'][q]]]-U.V[at[q]]).reshape(len(q), -1).max(1) > 1e-3).sum())
    assert not wrong, wrong
    np.savez_compressed(out/'take.npz', tiles=np.array(files), corners=np.array(corners, 'u4'), **tk)

    # things let into the ground
    zz = U.z
    q = np.flatnonzero((U.unit < 0) & (zz['sunk'] > 4))
    t = np.concatenate([zz['order'][zz['first'][k]:zz['first'][k]+zz['count'][k]] for k in q])
    k, inv = np.unique(tile[t], return_inverse=True)
    np.savez_compressed(out/'sunk.npz', tiles=np.array([T[i]['path'] for i in k]), corners=np.array([codec.Tile(read(T[i]['path'])).n for i in k], 'u4'), tile=inv.astype('u2'), face=face[t], thing=np.full(len(t), -1, 'i4'))
    print('let into the ground:', len(q), 'pieces', len(t), 'triangles in', len(k), 'tiles')

    # the kinds
    kk = []
    for name, what, heads, opt in K:
        r = np.flatnonzero(P['kind'] == name)
        m = mats[name]
        e = int(r[units[r] == m['example']][0])
        u = int(units[e])
        t = U.tris(u)
        X = (np.asarray(U.V[t], 'f8')-P['at'][e])@frame(P['yaw'][e], P['up'][e])
        lo, hi = X.reshape(-1, 3).min(0), X.reshape(-1, 3).max(0)
        obj = collections.Counter()
        first = collections.Counter()
        for i in r:
            q = U.pieces(int(units[i]))
            for a, b in zip(zz['object'][q], zz['count'][q]):
                obj[int(a)] += int(b)
                first[int(a)] += int(b)*(i == e)
        tr = np.array([rows[i]['tris'] for i in r])
        stops = [float(np.mean([rows[i]['faces'] for i in r])), float(np.mean([rows[i]['shut'] > .3 for i in r]))]
        L = [l for i in r for l in hang[i]]
        d = dict(id=name, what=what, share=share_of(name), count=len(r),
                 triangles=int(len(t)), layers=dict(zip(('far', 'middle', 'fine'), rows[e]['tris'].tolist())), total=int(tr.sum()), totalLayers=tr.sum(0).tolist(),
                 size=[round(float(v), 3) for v in hi-lo], low=round(float(lo[1]), 3), high=round(float(hi[1]), 3),
                 example=dict(place=e, x=places[e]['x'], y=places[e]['y'], z=places[e]['z'], yaw=places[e]['yaw'], **({'up': places[e]['up']} if 'up' in places[e] else {})),
                 objects=[dict(o=a, name=N[a], triangles=b) for a, b in first.most_common() if b], alsoFrom=[dict(o=a, name=N[a]) for a, b in obj.most_common() if not first[a]],
                 materials=[dict(ink=c+[f], finish=FINISH.get(f & 15 if f != 129 else f, str(f)), share=q, **({'lit': True} if f & 64 else {}), **({'paint': paints[name].index(b)+1} if b in paints[name] else {}))
                            for b, (c, f, q) in enumerate(zip(m['ink'], m['finish'], m['share'])) if q >= .004],
                 stops=dict(faces=round(stops[0], 2), barriers=round(stops[1], 2)), walk=1 if stops[0] > .3 or stops[1] > .3 else -1)
        if L:
            q = lamps[L]
            M = [((lamps[l][:3]-P['at'][i])@frame(P['yaw'][i], P['up'][i]))/P['scale'][i] for i in r for l in hang[i]]
            d['lamps'] = dict(at=[[round(float(v), 2) for v in p] for p in np.unique(np.round(M, 1), axis=0)[:6]], rows=len(L), things=sum(bool(hang[i]) for i in r), type=[int(v) for v in np.unique(q[:, 5])], height=[round(float(v), 2) for v in (q[:, 3].min(), q[:, 3].max())], reach=[float(q[:, 4].min()), float(q[:, 4].max())])
        if paints[name]:
            d['paint'] = [m['ink'][b] for b in paints[name]]
            d['colours'] = len({json.dumps(places[i].get('paint')) for i in r})
        if opt.get('lean') or opt.get('flat'):
            d['leans'] = True
        c = R['cover'][r].min(1)
        d['fit'] = dict(least=round(float(c.min()), 2), below95=int((c < .95).sum()), off=round(float(R['off'][r].max()), 3))
        sc = np.abs(P['scale'][r]-1).max(1)
        if sc.max() > .002:
            d['sized'] = int((sc > .002).sum())
        kk.append(d)
    seen = lambda k: -k['count']*max(k['size'][1], .25*max(k['size']))**.5       # frequent and tall ones first
    S = lambda d: dict(name=d, kinds=[k['id'] for k in sorted(kk, key=seen) if k['share'] == d])
    (out/'kinds.json').write_text(json.dumps(dict(
        units='metres; x along the long side, y up, z to the front, foot in the middle at 0; ink = r g b (sRGB) and finish byte of the tiles; o = number of the object in props-cache/site.json (3507 and more: from later lists; -1 or 2025: things of the survey of 2025)',
        kinds=kk, shares=[S(d) for d in sorted({k['share'] for k in kk})]), default=lambda v: v.item(), ensure_ascii=False, separators=(',', ':')).replace('{"id"', '\n{"id"'), encoding='utf8')
    (out/'places.json').write_text(json.dumps(dict(tiles=files, places=places), default=lambda v: v.item(), separators=(',', ':')).replace('{"kind"', '\n{"kind"'), encoding='utf8')

    # what stays
    fam = {int(h): f for f, v in FAMILY.items() for h in v}
    pads = [f for q, f in zip(z2['names'].tolist(), z2['firsts'].tolist()) if q.startswith('pad')]
    fam.update({f: 'pad' for f in pads})
    kd, inside = z2['kind'], set(units.tolist())
    st = collections.defaultdict(list)
    for i in np.flatnonzero(kd >= 0):
        if int(i) not in inside and int(kd[i]) in fam:
            st[int(kd[i])].append(int(i))
    stay = []
    for h, q in sorted(st.items()):
        t = U.tris(q[0])
        x = collections.Counter()
        for i in q:
            for a, b in zip(zz['object'][U.pieces(i)], zz['count'][U.pieces(i)]):
                x[int(a)] += int(b)
        lo, hi = U.box(q[0])
        stay.append(dict(family=fam[h], count=len(q), triangles=int(len(t)), size=[round(float(v), 2) for v in hi-lo], objects=[dict(o=a, name=N[a]) for a, _ in x.most_common(3)],
                         at=[[round(float(v), 2) for v in (np.array(U.box(i)[0])+U.box(i)[1])[[0, 2]]/2] for i in q], why=STAY['pad' if h in pads else h] if h in pads or h in STAY else 'large, stands once and is detailed already' if len(t) >= 3000 else 'stands once' if len(q) == 1 else 'plain, stands in one place only'))
    (out/'stay.json').write_text(json.dumps(stay, default=lambda v: v.item(), ensure_ascii=False, separators=(',', ':')).replace('{"family"', '\n{"family"'), encoding='utf8')
    print(len(kk), 'kinds', n, 'places', len(tk['face']), 'triangles in', len(files), 'tiles; stay', len(stay), 'shapes', sum(len(q) for q in st.values()), 'things', sum(s['triangles']*s['count'] for s in stay), 'triangles;',
          'lamps', sum(map(len, hang)), 'of', len(lamps), round(time.time()-t0), 's')


if __name__ == '__main__':
    main(sys.argv[1])
