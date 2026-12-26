"""Looks at what place.py wrote, in the files as the page gets them.

    python check.py <public in> <overlay out> [--base <complete public>] [--work <folder>] [--walk]

Every thing: feet at most 1 cm in the air and at most 3 cm in the ground, within 0.3 m of its measured
place, clear of buildings, trees, doors, lanes, other things; what went away is wholly below the ground. --walk: the page's walker goes along the
mapped ways that pass within 4 m, before and after, and only the differences are told; `beside` is
how far to the side it gets past (two processes). The report goes to <overlay out>/../things25-check.json."""
import argparse
import collections

from place import *


def ground_of(W, p, base, single):
    c = p[:, [0, 2]].mean(0)
    return Floor(W, *c, min(np.ptp(p[:, [0, 2]], axis=0).max()/2, 1.5), single)


def feet(p, i):
    """corners that end a part towards the ground: nothing of the same part is lower within 4 cm"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    same = np.unique(np.rint(p*4096).astype('i8'), axis=0, return_inverse=True)[1].ravel()
    m = same.max()+1
    k = connected_components(coo_matrix((np.ones(2*len(i)), (same[i[:, [0, 1]]].ravel(), same[i[:, [1, 2]]].ravel())), (m, m)), False)[1][same]
    t = sh.STRtree(sh.points(p[:, 0], p[:, 2]))
    a, b = t.query(sh.points(p[:, 0], p[:, 2]), 'dwithin', .04)
    lower = (k[a] == k[b]) & (p[b, 1] < p[a, 1]-.004)
    end = np.ones(len(p), bool)
    end[a[lower]] = False
    return end


def main():
    a = argparse.ArgumentParser()
    a.add_argument('public'), a.add_argument('out'), a.add_argument('--base'), a.add_argument('--work'), a.add_argument('--walk', action='store_true')
    a = a.parse_args()
    base = a.base or json.loads((TOOL/'local.json').read_text(encoding='utf8'))['present']
    log_ = json.loads((Path(a.out).parent/'things25.json').read_text(encoding='utf8'))
    out = {}
    if a.walk:
        out['walk'] = walks(a.public, a.out, base, log_, Path(a.out).parent/'walk')
    else:
        out = things(Site(a.out, a.public, base), log_, a.work)
    f = Path(a.out).parent/'things25-check.json'
    old = json.loads(f.read_text(encoding='utf8')) if f.is_file() else {}
    f.write_text(json.dumps({**old, **out}, indent=0, ensure_ascii=False), encoding='utf8')


def things(S, log_, work):
    L = {r['id']: r for k in ('move', 'hide') for r in json.loads((HERE/'list.json').read_text(encoding='utf8'))[k]}
    N = [n for n in log_['placed'] if n['what'] != 'hide']
    upper = {r['id'] for r in json.loads((HERE/'list.json').read_text(encoding='utf8'))['add'] if 'note' in r}
    tile, skip = {}, {}

    def get(path):
        if path not in tile:
            tile[path] = codec.Tile(S.load(path).raw)
            skip[path] = np.zeros(tile[path].n, bool)
        return tile[path]
    A = Area()
    for n in log_['placed']:
        r = L.get(n['id'])
        if r is not None:
            n['files'] = r['corners']
        for path, q in n['files'].items():
            t = get(path)
            for s, m in zip(q[::2], q[1::2]):
                skip[path][s:s+m] = True
                for x, z in t.xyz[s:s+m][::max(m//6, 1), [0, 2]]:
                    A.add(x, z, 4.)
    for path in skip:
        if COLUMN <= int(Path(path).name.split('_')[1].split('.')[0]) < COLUMN+30 and not skip[path].all():
            raise SystemExit(f'{path} has corners that belong to nothing')
    W = World(S, A, skip, work, log)
    P = Places(W)
    rows, bad = [], collections.defaultdict(list)
    for n in log_['placed']:
        if n['what'] == 'hide':                                 # but the street names that went along to a new post
            r, h = L[n['id']], -99.
            for path, q in r['corners'].items():
                gone, on = np.zeros(tile[path].n, bool), r.get('carry', {}).get(path, [])
                for v, l in ((True, q), (False, on)):
                    for s, k in zip(l[::2], l[1::2]):
                        gone[s:s+k] = v
                p = tile[path].xyz[gone]
                if len(p):
                    h = max(h, float(np.nanmax(p[:, 1]-W.surface(p[:, 0], p[:, 2])[0])))
            if h > -.2:
                bad['shows'].append(dict(id=n['id'], cls=n['cls'], x=n['x'], z=n['z'], above=round(h, 2)))
    for n in N:
        p, tri, m = [], [], 0
        for path, q in n['files'].items():
            t, no = tile[path], np.full(tile[path].n, -1)
            i = np.concatenate([np.arange(s, s+k) for s, k in zip(q[::2], q[1::2])])
            no[i] = np.arange(len(i))+m
            f = no[t.index]
            tri.append(f[(f >= 0).all(1)]), p.append(t.xyz[i])
            m += len(i)
        p, tri = np.concatenate(p), np.concatenate(tri)
        W.upper = n['id'] in upper
        size, one = np.ptp(p[:, [0, 2]], axis=0).max(), n['base'][0] == n['base'][1]
        G = ground_of(W, p, n['base'], one)
        g = G(p[:, 0], p[:, 2])
        h = p[:, 1]-g
        part = clusters(p, tri)
        end = (h < .12) & feet(p, tri)                        # higher up are rails
        # a foot plate or a collar next to a corner that stands is not in the air
        air, on = np.flatnonzero(end & (h > .0105)), np.flatnonzero(h <= .0105)
        if len(air) and len(on):
            a, b = sh.STRtree(sh.points(p[on][:, [0, 2]])).query(sh.points(p[air][:, [0, 2]]), 'dwithin', .12)
            air = np.delete(air, np.unique(a[part[air[a]] == part[on[b]]]))
        if n['cls'] == 'big stones':                            # round bodies: only `float` counts
            air = air[:0]
        n['gap'] = round(float(h[air].max(initial=0)), 3) if end.any() else 9.
        n['float'] = round(max(float(h[part == j].min()) for j in range(part.max()+1) if h[part == j].min() < .5 or part.max() == 0), 3)
        low = end & (h < .05) & (h > -.35)
        n['deep'] = round(float((g[low]-n['base'][0]).max(initial=0)), 3) if one else None
        d = math.hypot(n['x']-n['want'][0], n['z']-n['want'][1])
        o = outline(p, tri, n['base'][1]+2., size > 3.2 or n['what'] == 'move' and size > 1.6)
        y0, y1 = n['base'][0], min(float(p[:, 1].max()), n['base'][1]+2.2)
        near = np.where(h < .3, g, -99.)
        up = np.full(part.max()+1, -99.)
        np.maximum.at(up, part, near)
        c = P.clash(n['cls'], o.buffer(-.03), y0, y1, P.local(o), split(p, tri, part, np.where(up > -99, up, y0)[part]) if part.max() else None, 'tree' in (n.get('kind') or ''), n.get('road'))
        P.add(n['id'], o, y0, y1)
        if n['cls'] == 'big stones':
            P.stones.add(n['id'])
        far = o.distance(sh.Point(n['want'])) if size < 3.2 else 0.
        for key, v in dict(gap=n['gap'] > .0105, floats=n['float'] > .0105, buried=n['deep'] is not None and n['deep'] > .0305, away=d > .3 or far > .3, overlap=c is not None).items():
            if v:
                bad[key].append(dict(id=n['id'], cls=n['cls'], x=n['x'], z=n['z'], gap=n['gap'], float=n['float'], deep=n['deep'], off=round(d, 2), why=c))
        rows.append((n['gap'], n['float'], n['deep'] or 0, d))
    r = np.array(rows)
    out = dict(things=len(N), faults={k: len(v) for k, v in bad.items()}, worst=dict(zip(('gap', 'float', 'deep', 'off'), np.round(r.max(0), 3).tolist())), list=bad)
    print(json.dumps({k: v for k, v in out.items() if k != 'list'}))
    for k, v in bad.items():
        print(k, *[json.dumps(q) for q in v[:12]], sep='\n  ')
    return out


def walks(public, over, base, log_, w):
    w.mkdir(parents=True, exist_ok=True)
    present = Path(json.loads((TOOL/'local.json').read_text(encoding='utf8'))['data'])/'tests/present'
    at = np.array([(n['x'], n['z']) for n in log_['placed']]+[n['was'] for n in log_['placed'] if n['what'] == 'move'])
    tree, jobs = sh.STRtree(sh.points(at)), []
    for f in sorted(present.glob('ways.[A-H].json')):
        for j in json.loads(f.read_text(encoding='utf8')):
            p = np.array(j['pts'])
            if len(p) < 2:
                continue
            on = np.zeros(len(p), bool)
            on[np.unique(tree.query(sh.points(p), 'dwithin', 4.)[0])] = True
            for d in range(3):                              # and 5 m on
                on = on | np.r_[on[1:], False] | np.r_[False, on[:-1]]
            c = np.flatnonzero(np.diff(np.r_[False, on, False].astype(int)))
            jobs += [dict(name=f'{f.stem[-1]} {j["name"]}', pts=p[s:e].tolist()) for s, e in zip(c[::2], c[1::2]) if e-s > 1]
    (w/'jobs.json').write_text(json.dumps(jobs))
    log(len(jobs), 'ways', round(sum(np.hypot(*np.diff(np.array(j['pts']), axis=0).T).sum() for j in jobs)/1000, 1), 'km')
    R = {}
    for name, layers in (('before', [*public.split(';'), base]), ('after', [over, *public.split(';'), base])):
        run = [subprocess.Popen(['node', '--max-old-space-size=3000', str(HERE/'walk.mjs'), str(w/'jobs.json'), str(w/f'{name}.{k}.json'), str(k), '2', *map(str, layers)], stdin=subprocess.DEVNULL) for k in range(2)]
        if any([r.wait() for r in run]):
            raise SystemExit('walk.mjs failed')
        R[name] = {(r['i'], r['way']): r for k in range(2) for r in json.loads((w/f'{name}.{k}.json').read_text())}
    new, gone = [], []
    for key, b in R['after'].items():
        o = R['before'][key]
        for x, y, out_ in ((b, o, new), (o, b, gone)):
            for s in x['stops']:
                if not any(math.hypot(s[0]-q[0], s[1]-q[1]) < 2.5 for q in y['stops']):
                    k = int(tree.nearest(sh.Point(s[0], s[1])))
                    n = (log_['placed']+[n for n in log_['placed'] if n['what'] == 'move'])[k]
                    out_.append(dict(way=jobs[key[0]]['name'], direction=key[1], x=s[0], z=s[1], held=bool(s[2]), beside=s[3], next=n['id'], cls=n['cls'], what=n['what'], distance=round(float(np.hypot(*(at[k]-s[:2]))), 2)))
    out = dict(ways=len(jobs), stops_before=sum(len(r['stops']) for r in R['before'].values()), stops_after=sum(len(r['stops']) for r in R['after'].values()), new=new, gone=gone)
    shut = [q for q in new if q['held'] and q['beside'] is None]
    print(json.dumps({k: v if isinstance(v, int) else len(v) for k, v in out.items()}), 'held up', sum(q['held'] for q in new), 'of them no way past within 3 m', len(shut))
    for q in shut:
        print(' ', json.dumps(q))
    return out


if __name__ == '__main__':
    main()
