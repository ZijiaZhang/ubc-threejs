"""Step 8: the files the tool reads (formats in the README of the data folder).

things.json, corner-group.bin.gz, corner-piece.bin.gz, piece-carrier.bin.gz, groups.json, things.csv, objects.csv
The number of a group stays the same from one version to the next: a group takes the number that most of its
pieces had, new groups go to the end of the list."""
import collections
import csv
import re
from lib import *
import rules
from contact import KINDS, VINE

FOLLOW = ['mass', 'drape', 'stand', 'set', 'building']


def members(name, kind, values, first):
    """One gzip member per file of the site, so that one can be read alone; the whole reads like one gzip file"""
    from concurrent.futures import ThreadPoolExecutor
    pack = lambda k: gzip.compress(values[first[k]:first[k+1]].astype(kind).tobytes(), 6, mtime=0)
    at, out = 0, []
    with ThreadPoolExecutor(JOBS) as pool, open(OUT/(name+'.new'), 'wb') as f:
        for b in pool.map(pack, range(len(first)-1)):
            f.write(b)
            out.append([at, len(b)])
            at += len(b)
    return out


def main():
    t0 = time.time()
    names = json.loads((OUT/'names.json').read_text(encoding='utf8'))
    d, q = (dict(np.load(TMP/x)) for x in ('comps.npz', 'decide.npz'))
    z = {k: v for k, v in np.load(TMP/'pieces.npz').items() if k in ('object', 'lo', 'hi', 'foot', 'top', 'area', 'corners', 'up')}
    meta = json.loads((TMP/'decide.json').read_text())
    G = d['G']
    n, K = len(G), int(G.max())+1
    follow, why = q['follow'], q['why']
    gone = follow == 'drape'                                        # these lie in group 1
    rigid = (G >= 0) & ~gone[np.maximum(G, 0)]

    # Numbers: those of the last version
    old = dict(np.load(TMP/'ids.npz').items()) if (TMP/'ids.npz').exists() else None
    number = np.full(K, -1)
    last = 2
    rows_old = []
    if old is not None and len(old['of']) == n:
        rows_old = json.loads((OUT/'things.json').read_text(encoding='utf8'))['groups']
        last = len(rows_old)
        m = rigid & (old['of'] > 1)
        key, c = np.unique(G[m].astype('i8')*65536+old['of'][m], return_counts=True)
        taken = np.zeros(65536, bool)
        for k in np.argsort(-c, kind='stable'):
            a, b = int(key[k] >> 16), int(key[k] & 65535)
            if number[a] < 0 and not taken[b]:
                number[a], taken[b] = b, True
    fresh = np.flatnonzero((number < 0) & ~gone)
    # West to east in rows of 100 m, so that neighbours have near numbers
    fresh = fresh[np.lexsort((q['box'][fresh, 0], np.floor(q['box'][fresh, 2]/100)))]
    number[fresh] = last+np.arange(len(fresh))
    total = max(last+len(fresh), 2)
    assert total < 60000, 'too many groups'
    flat = d['flat'] | d['bend'] | (G >= 0) & gone[np.maximum(G, 0)]
    of = np.where(rigid, number[np.maximum(G, 0)], np.where(flat | d['pebble'], 1, 0)).astype('i4')
    of[z['corners'] == 0] = 0

    # What carries loose pieces
    size = np.hypot(z['hi'][:, 0]-z['lo'][:, 0], z['hi'][:, 2]-z['lo'][:, 2])
    carrier = np.zeros(n, 'i4')
    u, what = np.load(TMP/'contact.npz')['below'].T
    m = (of[u] == 0) | (of[u] == 1) & (z['foot'][u] > .35) & (size[u] < 3)
    u, what = u[m], what[m]
    carrier[u[what < -1]] = 65535
    m = what >= 0
    u, what = u[m], what[m]
    rigid_ = of[what] > 1
    carrier[u[rigid_]] = of[what[rigid_]]
    # Earth in a planter: a loose slab that hangs over the ground beside a structure at its own height
    import shapely
    e = np.flatnonzero((of < 2) & (carrier == 0) & (d['nat'] == 3) & (z['corners'] > 0) & np.isfinite(z['foot']) & (z['foot'] > .12) & (z['foot'] < 3) & (z['up'] > .3*z['area']) & (size < 40))
    w = np.flatnonzero((of > 1) & (d['nat'] == 3) & (z['corners'] > 0) & (z['hi'][:, 1]-z['lo'][:, 1] > .08))
    box = lambda k: shapely.box(z['lo'][k, 0], z['lo'][k, 2], z['hi'][k, 0], z['hi'][k, 2])
    a, b = shapely.STRtree(box(w)).query(box(e), predicate='dwithin', distance=.15)
    a, b = e[a], w[b]
    m = (z['hi'][b, 1] > z['lo'][a, 1]-.05) & (z['lo'][b, 1] < z['hi'][a, 1]+.05)
    key, count = np.unique(a[m].astype('i8')*65536+of[b[m]], return_counts=True)
    o = np.argsort(count, kind='stable')
    carrier[key[o] >> 16] = key[o] & 65535
    print('slabs of earth and the like that a structure carries', int((carrier[e] > 0).sum()), 'of', len(e), 'over the ground')
    # What stands on them goes along
    for _ in range(3):
        m = (carrier[u] == 0) & (of[what] < 2)
        carrier[u[m]] = carrier[what[m]]
    # No ground below: steps and slabs in an opening of the ground, beds on a roof
    carrier[(of < 2) & (carrier == 0) & (z['corners'] > 0) & ~np.isfinite(z['foot'])] = 65535
    carrier[(d['nat'] == VINE) & (of < 2) & (z['corners'] > 0)] = 65535
    print('carried pieces', int(((carrier > 0) & (carrier < 65535)).sum()), 'on buildings', int((carrier == 65535).sum()), round(time.time()-t0), 's', flush=True)

    # Corners
    files = lists()['props']
    first = load('corner_first').astype('i8')
    piece = load('corner_piece')
    group = of.astype('u2')[piece]
    a, b = members('corner-group.bin.gz', '<u2', group, first), members('corner-piece.bin.gz', '<u4', piece, first)
    (OUT/'piece-carrier.bin.gz.new').write_bytes(gzip.compress(carrier.astype('<u2').tobytes(), 6, mtime=0))
    print('corners written', round(time.time()-t0), 's', flush=True)

    # Rows
    tri, tf = load('tri_piece3'), load('tri_first')
    tiers = np.zeros((total, 3), 'i8')
    held = collections.defaultdict(list)
    for k, f in enumerate(files):
        c = np.bincount(of[tri[tf[k]:tf[k+1]]], minlength=total)
        tiers[:, f['tier']] += c
        for g in np.flatnonzero(c[2:])+2:
            held[int(g)].append(f['name'])
    used = np.flatnonzero(z['corners'] > 0)
    o = used[np.argsort(of[used], kind='stable')]
    cut = np.searchsorted(of[o], np.arange(total+1))
    area = json.loads((OUT.parent/'blocks.json').read_text())
    area = area if isinstance(area, list) else area['areas']
    def letter(x, y):
        for r in area:
            b = r['box']
            if b[0] <= x < b[2] and b[1] <= y < b[3]:
                return r['name']
    back = np.full(total, -1)
    back[number[~gone]] = np.flatnonzero(~gone)
    prefix = re.compile(r'^(Well \d+|Seat \d+|Flight \d+)( |$)')
    sets = ['', 'Sedgewick', 'Barber court', 'Pond', 'Buck Fountain', 'Echo tiers']
    r2 = lambda v, k=2: None if not np.isfinite(v) else round(float(v), k)
    rows = []
    for k in range(total):
        i = o[cut[k]:cut[k+1]]
        w = np.bincount(z['object'][i], z['area'][i], len(names)) if len(i) else np.zeros(len(names))
        ob = np.flatnonzero(np.bincount(z['object'][i], minlength=len(names)))
        ob = ob[np.argsort(-w[ob], kind='stable')]
        r = dict(id=k, follow=FOLLOW[k] if k < 2 else None, group=None, objects=len(ob) if k < 2 else [names[x] for x in ob[:60]], pieces=len(i), triangles=int(tiers[k].sum()), tiers=tiers[k].tolist())
        if len(i):
            lo, hi = z['lo'][i].min(0), z['hi'][i].max(0)
            r['box'] = [round(float(v), 2) for v in (lo[0], lo[2], hi[0], hi[2])]
            r['y'] = [round(float(lo[1]), 3), round(float(hi[1]), 3)]
        elif k > 1:
            # A number that is no longer used
            rows.append(rows_old[k] | dict(objects=rows_old[k]['objects'], pieces=0, triangles=0, tiers=[0, 0, 0], files=[], why='no longer a group of its own'))
            continue
        r['files'] = len(files) if k < 2 else held[k]
        if k > 1:
            g = back[k]
            r['follow'] = str(follow[g])
            r['group'] = sets[q['named'][g]] or next((m.group(1) for x in ob if (m := prefix.match(names[x]))), None)
            r['why'] = str(why[g])
            r['area'] = letter((r['box'][0]+r['box'][2])/2, (r['box'][1]+r['box'][3])/2)
            r['over_ground'] = [r2(q['foot'][g]), r2(q['top'][g])]
            r['change'] = [r2(q['c_lo'][g]), r2(q['c_med'][g]), r2(q['c_hi'][g])]
            r['levels'] = int(q['levels'][g])
            if q['house'][g] >= 0 and q['near'][g] < 1.6:
                r['on' if r['follow'] == 'building' else 'beside'] = meta['codes'][q['house'][g]]
            if str(g) in meta['doors']:
                r['doors'] = meta['doors'][str(g)][:20]
        rows.append(r)
    out = dict(files=[dict(path=f['path'], first=int(first[k]), corners=int(first[k+1]-first[k]), group_at=a[k], piece_at=b[k]) for k, f in enumerate(files)], follow=FOLLOW, start=START, change_from=meta['source'], groups=rows)
    text = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    (OUT/'things.json.new').write_text(text.replace('{"id":', '\n{"id":').replace('{"path":', '\n{"path":'), encoding='utf8')
    np.savez_compressed(TMP/'ids.new.npz', of=of.astype('u2'), carrier=carrier.astype('u2'))
    put(TMP/'ids.new.npz', TMP/'ids.npz')
    for name in ('corner-group.bin.gz', 'corner-piece.bin.gz', 'piece-carrier.bin.gz', 'things.json'):
        put(OUT/(name+'.new'), OUT/name)
    with open(OUT/'things.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f)
        w.writerow('id area follow why group first_object objects pieces triangles x0 z0 x1 z1 y0 y1 foot_over_ground top_over_ground change_low change_median change_high levels files on beside doors'.split())
        for r in rows[2:]:
            if r['pieces']:
                w.writerow([r['id'], r['area'], r['follow'], r['why'], r['group'] or '', r['objects'][0], len(r['objects']), r['pieces'], r['triangles'], *r['box'], *r['y'], *r['over_ground'], *r['change'], r['levels'], len(r['files']), r.get('on', ''), r.get('beside', ''), ' '.join(r.get('doors', []))])
    with open(OUT/'objects.csv', 'w', newline='', encoding='utf8') as f:
        # Per object: what it is by name, and in which kinds of group its pieces ended
        kind = np.array([0, 1]+[FOLLOW.index(r['follow']) for r in rows[2:]])[of]
        T = np.zeros((len(names), 5), 'i8')
        np.add.at(T, (z['object'][used], kind[used]), 1)
        nat = np.zeros(len(names), 'i4'); nat[z['object'][used]] = d['nat'][used]
        lo, hi = np.full((len(names), 3), np.inf), np.full((len(names), 3), -np.inf)
        for c in range(3):
            np.minimum.at(lo[:, c], z['object'][used], z['lo'][used, c]); np.maximum.at(hi[:, c], z['object'][used], z['hi'][used, c])
        w = csv.writer(f)
        w.writerow(['name', 'nature', *('pieces_'+x for x in FOLLOW), 'x0', 'z0', 'x1', 'z1', 'y0', 'y1'])
        for k, x in enumerate(names):
            if T[k].any():
                w.writerow([x, KINDS[nat[k]], *T[k], *np.round([lo[k, 0], lo[k, 2], hi[k, 0], hi[k, 2], lo[k, 1], hi[k, 1]], 2)])
    c = collections.Counter(r['follow'] for r in rows[2:] if r['pieces'])
    t = collections.Counter()
    for r in rows:
        t[r['follow']] += r['triangles']
    print(total-2, 'numbers', dict(c), 'triangles', dict(t), 'new numbers', len(fresh), round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
