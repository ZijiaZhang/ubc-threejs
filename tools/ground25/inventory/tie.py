"""Step 9: what the small files stand on: plants, beds, trees, lamps, light charts, floors under roofs, barriers.

For every row the nearest level surface at its height decides: the ground, a rigid group of things.json, or a building.
-> rows-carrier.bin.gz + rows.json   one u16 per row: 0 the ground below, a group, 65535 a building (stays)
-> trees.json, lamps.json, receivers.json, and in things.json the fields lamps, receivers, trees of each group"""
import collections
from concurrent.futures import ProcessPoolExecutor
from lib import *
import codec

BLOCK = 96
SMALL = {'covered': .16, 'barriers': .16}                         # heights in these two are rounded to 0.1 m


def rows():
    """All rows: list of (path, kind, xyz)"""
    f = lists()
    out = []
    for q in f['plants']:
        out.append((q['path'], q['kind'], codec.Plants(site(q['path'])).xyz.astype('f8')))
    for q in f['beds']:
        out.append((q['path'], 'bed', codec.Beds(site(q['path']), q['x0'], q['z0']).xyz))
    raw = site('ground/covered.bin')
    k = struct.unpack_from('<I', raw)[0]
    head = np.frombuffer(raw, '<f4', 3*k, 4).reshape(-1, 3).astype('f8')
    cell = np.frombuffer(raw, 'u1', 1024*k, 4+12*k).reshape(-1, 1024)
    b, c = np.nonzero(cell)
    out.append(('ground/covered.bin', 'covered', np.c_[(head[b, 0]*32+c % 32+.5)*.2, head[b, 2]+.1*(cell[b, c].astype('f8')-1), (head[b, 1]*32+c//32+.5)*.2]))
    raw = site('ground/barriers.bin')
    k, n = struct.unpack_from('<II', raw)
    head = np.frombuffer(raw, '<i2', 4*k, 8).reshape(4, k).astype('i8')
    tag, low = np.frombuffer(raw, 'u1', 2*n, 8+8*k).reshape(2, n).astype('i8')
    own = np.repeat(np.arange(k), head[3])
    out.append(('ground/barriers.bin', 'barriers', np.c_[(head[0, own]*8+(tag & 7)+.5)*.2, .1*(head[2, own]+(tag >> 7)*256+low), (head[1, own]*8+(tag >> 3 & 7)+.5)*.2]))
    return out


def start():
    global GR, FILES, SHELLS, TF, TP, OF
    GR = Ground()
    f = lists()
    FILES, SHELLS = f['props'], f['buildings']
    TF, TP = load('tri_first'), load('tri_piece3')
    q = np.load(TMP/'ids.npz')
    OF = np.where(q['of'] > 1, q['of'], q['carrier'])             # earth in a planter counts as the planter


def level(t):
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    return np.abs(n[:, 1]) > .3*np.linalg.norm(n, axis=1)+1e-12


def one(job):
    """Carrier of the points of one block"""
    from contact import scene
    (bi, bj), p, tol = job
    x0, z0 = bi*BLOCK, bj*BLOCK
    g = GR.at(p[:, 0], p[:, 2])
    out = np.zeros(len(p), 'u2')
    off = np.abs(p[:, 1]-g)
    m = np.flatnonzero(~(off < np.minimum(tol, .08)))
    if not len(m):
        return out, g
    a, b = p[m].min(0), p[m].max(0)
    B, o = np.array([a[0]-.1, a[2]-.1, b[0]+.1, b[2]+.1]), np.array([x0, 0., z0])
    T, I = [], []
    for k, f in enumerate(FILES):
        q = f['box']
        if q[0] > B[2] or q[2] < B[0] or q[1] > B[3] or q[3] < B[1]:
            continue
        of = OF[np.asarray(TP[TF[k]:TF[k+1]])]
        if not (of > 1).any():
            continue
        s, _, _, index = tile(site(f['path']))
        t = s[index[of > 1]]/8192
        ok = level(t)
        T.append(t[ok]-o); I.append(of[of > 1][ok])
    for f in SHELLS:
        q = f['box']
        if q[0] > B[2] or q[2] < B[0] or q[1] > B[3] or q[3] < B[1]:
            continue
        s, _, _, index = tile(site(f['path']))
        t = s[index]/8192+np.array(f['origin'])
        ok = level(t)
        T.append(t[ok]-o); I.append(np.full(ok.sum(), 65535, 'u2'))
    if not T or not sum(map(len, T)):
        return out, g
    T, I = np.concatenate(T), np.concatenate(I)
    S = scene(T)
    best, who = off[m].copy(), np.zeros(len(m), 'u2')
    best[~np.isfinite(best)] = 2.
    # The first surface below a point 0.3 m over the row, and the first above a point 0.3 m under it
    for up in (.3, -.3):
        x = (p[m]-o+[0, up, 0]).astype('f4')
        r = np.zeros_like(x)
        r[:, 1] = -np.sign(up)
        hit = S.run(x, r, query='INTERSECT')
        far = np.abs(S.run(x, r, query='DISTANCE')-abs(up))
        ok = (hit >= 0) & (far < best-.02)
        best[ok], who[ok] = far[ok], I[hit[ok]]
    # Nothing near: it stands higher than 0.3 m over the next thing below
    lost = np.flatnonzero((who == 0) & (p[m, 1]-g[m] > .5))
    if len(lost):
        x = (p[m[lost]]-o+[0, .1, 0]).astype('f4')
        r = np.zeros_like(x)
        r[:, 1] = -1
        hit = S.run(x, r, query='INTERSECT')
        far = S.run(x, r, query='DISTANCE')
        ok = (hit >= 0) & (far < p[m[lost], 1]-g[m[lost]])
        who[lost[ok]] = I[hit[ok]]
    who[~np.isfinite(g[m]) & (who == 0)] = 65535                 # no ground below: a roof or a floor
    out[m] = who
    return out, g


def main():
    t0 = time.time()
    R = rows()
    X = np.concatenate([r[2] for r in R])
    first = np.r_[0, np.cumsum([len(r[2]) for r in R])]
    tol = np.concatenate([np.full(len(r[2]), SMALL.get(r[1], .08)) for r in R])
    key = np.floor(X[:, 0]/BLOCK).astype('i8')*100000+np.floor(X[:, 2]/BLOCK).astype('i8')+50000
    o = np.argsort(key, kind='stable')
    cut = np.r_[np.flatnonzero(np.r_[True, np.diff(key[o]) > 0]), len(o)]
    jobs = []
    for a, b in zip(cut[:-1], cut[1:]):
        k = int(key[o[a]])
        i = (k)//100000
        jobs.append(((i, k-i*100000-50000), X[o[a:b]], tol[o[a:b]]))
    print(len(X), 'rows in', len(jobs), 'blocks', round(time.time()-t0), 's', flush=True)
    carrier, ground = np.zeros(len(X), 'u2'), np.zeros(len(X))
    big = sorted(range(len(jobs)), key=lambda k: -len(jobs[k][1]))
    with ProcessPoolExecutor(JOBS, initializer=start) as pool:
        for k, (c, g) in zip(big, pool.map(one, [jobs[k] for k in big])):
            s = o[cut[k]:cut[k+1]]
            carrier[s], ground[s] = c, g
    print('carriers', round(time.time()-t0), 's', flush=True)
    T = json.loads((OUT/'things.json').read_text(encoding='utf8'))
    G = T['groups']
    table, at, stat = [], 0, collections.defaultdict(lambda: np.zeros(4, 'i8'))
    with open(OUT/'rows-carrier.bin.gz', 'wb') as f:
        for k, (path, kind, p) in enumerate(R):
            c = carrier[first[k]:first[k+1]]
            b = gzip.compress(c.astype('<u2').tobytes(), 6, mtime=0)
            f.write(b)
            n = [len(c), int((c == 0).sum()), int(((c > 0) & (c < 65535)).sum()), int((c == 65535).sum())]
            stat[kind] += n
            table.append(dict(path=path, kind=kind, rows=n[0], ground=n[1], groups=n[2], buildings=n[3], at=[at, len(b)]))
            at += len(b)
    (OUT/'rows.json').write_text('[\n'+',\n'.join(json.dumps(r) for r in table)+'\n]')
    for k, n in stat.items():
        d = np.concatenate([X[first[i]:first[i+1], 1]-ground[first[i]:first[i+1]] for i, r in enumerate(R) if r[1] == k])
        print('%-9s rows %7d on the ground %7d on groups %6d on buildings %6d; over the ground' % (k, *n), np.nanpercentile(d, [1, 25, 50, 75, 99]).round(2))

    # ---- Trees: roots in wells go with the well
    k = next(i for i, r in enumerate(R) if r[0].endswith('trunks.bin'))
    p, c, g = X[first[k]:first[k+1]], carrier[first[k]:first[k+1]].astype('i8'), ground[first[k]:first[k+1]]
    q = codec.Plants(site('trees/cells/trunks.bin'))
    mall = {r[0] for r in jsite('trees/mall.json')}
    models = jsite('trees/cells/index.json')['models']
    trees = collections.defaultdict(list)
    for r in G[2:]:
        if r['pieces'] and any(x.startswith('Well ') for x in r['objects']) and r['group'] != 'Sedgewick':
            b = r['box']
            m = np.flatnonzero((p[:, 0] > b[0]) & (p[:, 0] < b[2]) & (p[:, 2] > b[1]) & (p[:, 2] < b[3]) & (np.abs(p[:, 1]-r['y'][1]) < 1.5))
            c[m] = r['id']
    for i in np.flatnonzero((c > 0) & (c < 65535)):
        trees[int(c[i])].append(int(i))
    (OUT/'trees.json').write_text('[\n'+',\n'.join(json.dumps(dict(row=i, id=int(q.id[i]), model=models[q.species[i] & 127]['name'] if (q.species[i] & 127) < len(models) else None, mall=i in mall, xyz=np.round(p[i], 3).tolist(),
                                   over_ground=None if np.isnan(g[i]) else round(float(p[i, 1]-g[i]), 3), carrier=int(c[i]))) for i in range(len(p)))+'\n]')
    print('trees', len(p), 'with a group', sum(map(len, trees.values())), 'on buildings', int((c == 65535).sum()), 'avenue rows', len(mall), 'off the ground by over 12 cm', int((np.abs(p[:, 1]-g) > .12).sum()))

    # ---- Lamps and light charts: the piece whose box is nearest to the light, or at the height of the chart
    import shapely
    z = {k: v for k, v in np.load(TMP/'pieces.npz').items() if k in ('lo', 'hi', 'corners', 'object')}
    of = np.load(TMP/'ids.npz')['of']
    use = np.flatnonzero((z['corners'] > 0) & (of > 0) & (z['hi'][:, 1]-z['lo'][:, 1] < 25))
    lo, hi = z['lo'][use].astype('f8'), z['hi'][use].astype('f8')
    tree = shapely.STRtree(shapely.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2]))
    names = json.loads((OUT/'names.json').read_text(encoding='utf8'))
    def nearest(x, reach, height):
        e = tree.query(shapely.Point(x[0], x[2]), predicate='dwithin', distance=reach)
        d = np.maximum(np.maximum(lo[e]-x, x-hi[e]), 0)
        d[:, 1] *= height
        d = np.hypot(np.hypot(d[:, 0], d[:, 2]), d[:, 1])
        ok = d < reach
        e, d = e[ok], d[ok]
        # Small pieces first: the glass and not the pole of the next lamp
        return e[np.argsort(d+.01*np.linalg.norm(hi[e]-lo[e], axis=1))]
    lamps, table = collections.defaultdict(list), []
    L = jsite('finishes/street-lamps.json')
    gl = Ground().at([r[0] for r in L], [r[2] for r in L])
    for i, r in enumerate(L):
        e = nearest(np.array(r[:3]), .9, 1)
        k = int(of[use[e[0]]]) if len(e) else 0
        # A lamp on a post that bends with the ground is in no group: it takes the change of the ground at its foot
        if k > 1:
            lamps[k].append(i)
        table.append(dict(row=i, xyz=r[:3], h=r[3], type=r[5], over_ground=round(float(r[1]-gl[i]), 3), group=max(k, 1), follow=G[max(k, 1)]['follow'], object=names[z['object'][use[e[0]]]] if len(e) else None))
    (OUT/'lamps.json').write_text('[\n'+',\n'.join(json.dumps(r, ensure_ascii=False) for r in table)+'\n]', encoding='utf8')
    print('lamps', len(L), collections.Counter(r['follow'] for r in table), 'without a post', [r['row'] for r in table if r['object'] is None][:20])
    charts, table = collections.defaultdict(list), []
    for r in json.loads(site('src/receivers.json'))['charts']:
        x = np.array(r['corners'], 'f8').mean(0)
        e = tree.query(shapely.Point(x[0], x[2]), predicate='dwithin', distance=.6)
        far = np.hypot(np.maximum(np.maximum(lo[e, 0]-x[0], x[0]-hi[e, 0]), 0), np.maximum(np.maximum(lo[e, 2]-x[2], x[2]-hi[e, 2]), 0))
        off = np.abs(hi[e, 1]-x[1])+far+np.where(of[use[e]] < 2, .02, 0)
        i = e[off.argmin()] if len(e) else None
        k = int(of[use[i]]) if i is not None and off.min() < .3 else 0
        if k > 1:
            charts[k].append(r['name'])
        table.append(dict(name=r['name'], xyz=x.round(3).tolist(), group=max(k, 1), follow=G[max(k, 1)]['follow'], gap=round(float(off.min()), 3) if i is not None else None, object=names[z['object'][use[i]]] if i is not None else None))
    (OUT/'receivers.json').write_text('[\n'+',\n'.join(json.dumps(r, ensure_ascii=False) for r in table)+'\n]', encoding='utf8')
    print('light charts', len(table), collections.Counter((r['follow'], (r['object'] or '')[:24]) for r in table))
    tied = {}
    for r in G:
        k = r['id']
        r['lamps'], r['receivers'], r['trees'] = lamps.get(k, []), charts.get(k, []), trees.get(k, [])
        if r['lamps'] or r['receivers'] or r['trees']:
            tied[k] = dict(lamps=r['lamps'], receivers=r['receivers'], trees=r['trees'])
    text = json.dumps(T, ensure_ascii=False, separators=(',', ':')).replace('{"id":', '\n{"id":').replace('{"path":', '\n{"path":')
    (OUT/'things.json.new').write_text(text, encoding='utf8')
    put(OUT/'things.json.new', OUT/'things.json')
    print('groups with lamps, charts or trees', len(tied), round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
