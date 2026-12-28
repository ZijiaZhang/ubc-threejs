"""Second pass: surfaces that go through one another. README.md tells how.

    python crossings.py find <site> <list.json>             where surfaces cross, with the two pieces
    python crossings.py build <site> <overlay>              lays them apart
    python crossings.py check <site> <overlay>              numbers before and after
<site>: public folder, or several, best first; only read."""
import argparse
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
import shapely as sh
from apart import *
from files import Out, cell_file, edit, small_at, small_raised, small_read, tile_file

HAND = json.loads((HERE/'crossings.json').read_text(encoding='utf8'))
AREA = sh.Polygon(HAND['area']).buffer(0)
sh.prepare(AREA)


def squares(site, only=None):
    out = set()
    for c in cells(site):
        b = c['box']
        for i in range(int((b[0]-CORNER[0])//64), int((b[2]-CORNER[0])//64)+1):
            for j in range(int((b[1]-CORNER[1])//64), int((b[3]-CORNER[1])//64)+1):
                q = CORNER[0]+64*i, CORNER[1]+64*j, CORNER[0]+64*i+64, CORNER[1]+64*j+64
                if AREA.intersects(sh.box(*q)) and (only is None or meet(q, only)):
                    out.add((i, j))
    return sorted(out)


def begin(site, folder):
    global SITE, KEPT, SHOWN, LAID
    full_speed()
    warnings.filterwarnings('ignore', category=RuntimeWarning)
    SITE, SHOWN = Site(site), Shown(folder)
    KEPT, LAID = Files(SITE), laid_lawn(SITE)


def open_square(q, margin=1.):
    x0, z0 = CORNER[0]+64*q[0], CORNER[1]+64*q[1]
    return Square(SITE, KEPT, SHOWN, LAID, (x0-margin, z0-margin, x0+64+margin, z0+64+margin)), x0, z0


def name(s, p):
    return s.src[s.P['src'][p]]['path'].split('/')[-1][:-4] if p >= THING else 'ground'


def rows(s, R, x0, z0):
    """crossings in words: x, z, gap in mm, height, and of both pieces kind, colour, area, slope, file, box"""
    out = []
    P = s.P
    for i, j, d, a, b, ga, gb, y in R.tolist():
        x, z = x0+(i+.5+.5*(d == 1))*GRID, z0+(j+.5+.5*(d == 2))*GRID
        e = lambda p: [int(P['kind'][p]), int(P['ink'][p]), round(float(P['area'][p]), 2), round(float(P['slope'][p]), 3), name(s, p), *(round(float(v), 2) for v in P['box'][p])]
        out.append([round(x, 2), round(z, 2), max(ga, gb)/10, y/1000, e(a), e(b)])
    return out


def find_one(q):
    s, x0, z0 = open_square(q)
    if s.empty:
        return []
    R = s.crossings(x0, z0, SIDE, SIDE)
    r = rows(s, R, x0, z0)
    if r:
        on = sh.contains_xy(AREA, [k[0] for k in r], [k[1] for k in r])
        r = [k for k, m in zip(r, on) if m]
    return r


def around(L):
    b = np.array(L)
    return CORNER[0]+64*b[:, 0].min()-70, CORNER[1]+64*b[:, 1].min()-70, CORNER[0]+64*b[:, 0].max()+134, CORNER[1]+64*b[:, 1].max()+134


def find(site, jobs, folder, only=None):
    t0 = time.time()
    L = squares(Site(site), only)
    shown_ground(Site(site), around(L), folder)
    print(f'{len(L)} squares, ground {time.time()-t0:.0f} s', flush=True)
    out = []
    with ProcessPoolExecutor(jobs, initializer=begin, initargs=(site, folder)) as pool:
        for k, r in enumerate(pool.map(find_one, L, chunksize=4)):
            out += r
            if k % 100 == 99:
                print(k+1, f'{time.time()-t0:.0f} s', len(out), flush=True)
    return out


def reach(site, found):
    """squares to work on, and the box each has to know: around every piece that crosses another, and along the old road sheet"""
    core, boxes = set(), []
    for k in found:
        for x in (-8, 8):
            for z in (-8, 8):
                core.add((int((k[0]+x-CORNER[0])//64), int((k[1]+z-CORNER[1])//64)))
        for e in k[4:6]:
            if e[0] >= THING and e[2] < 60:                      # a small piece belongs to the square its middle lies in
                b = e[5], e[7], e[8], e[10]
                boxes.append(b)
                core.add((int(((b[0]+b[2])/2-CORNER[0])//64), int(((b[1]+b[3])/2-CORNER[1])//64)))
    for t in site.tiles():
        if t['tier'] == 0 and AREA.intersects(sh.box(*t['box'])):
            q = codec.Tile(site.raw(t['path']))
            m = (q.rgba[:, :3] == SHEET_INK).all(1) & (q.rgba[:, 3] == 0)
            if m.any():
                core |= {(int(a), int(b)) for a, b in np.unique(np.floor((q.xyz[m][:, [0, 2]]-CORNER)/64), axis=0)}
    more = {}
    for b in {tuple(b) for b in boxes}:
        q = int(((b[0]+b[2])/2-CORNER[0])//64), int(((b[1]+b[3])/2-CORNER[1])//64)
        a = more.get(q, (9e9, 9e9, -9e9, -9e9))
        more[q] = min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])
    return [(q, more.get(q)) for q in sorted(core)]


def solve(job):
    """one square: what changes, by file"""
    q, more = job
    x0, z0 = CORNER[0]+64*q[0], CORNER[1]+64*q[1]
    box = [x0-28, z0-28, x0+92, z0+92]
    if more:
        box = [min(box[0], more[0]-14), min(box[1], more[1]-14), max(box[2], more[2]+14), max(box[3], more[3]+14)]
    for turn in range(2):
        s = Square(SITE, KEPT, SHOWN, LAID, box)
        if s.empty:
            return q, {}, {}, None
        A = Apart(s, HAND)
        a, b = (int(np.ceil((v-o+12)/GRID)) for v, o in zip(box[:2], CORNER))
        c, d = (int((v-o-12)/GRID) for v, o in zip(box[2:], CORNER))
        A.run(CORNER[0]+a*GRID, CORNER[1]+b*GRID, c-a, d-b)
        # a long line may reach further than what was read
        mine = np.unique(A.boss[A.boss >= 0])
        mine = mine[(A.mid[mine][:, [0, 2]] >= (x0, z0)).all(1) & (A.mid[mine][:, [0, 2]] < (x0+64, z0+64)).all(1)]
        b = s.P['box'][mine]
        if not len(b) or turn:
            break
        far = [min(box[0], b[:, 0].min()-10), min(box[1], b[:, 2].min()-10), max(box[2], b[:, 3].max()+10), max(box[3], b[:, 5].max()+10)]
        if far == box:
            break
        box = far
    m = np.append(A.mid, [[np.nan]*3], 0)[A.boss]
    x, z = (np.where(A.boss >= 0, m[:, k], s.v[:, k]) for k in (0, 2))
    own = (np.abs(s.dy) > 1e-4) & (x >= x0) & (x < x0+64) & (z >= z0) & (z < z0+64)
    out = {}
    for f in s.src:
        i = np.flatnonzero(own[f['first']:f['first']+f['n']])
        if len(i):
            out[f['path']] = i, s.dy[f['first']+i], np.isin(A.boss[f['first']+i], mine)
    # what stands on the pieces that rose
    small = None
    p = small_read(SITE)
    if p is not None and len(mine):
        i = np.flatnonzero((p[:, 0] > x0-20) & (p[:, 0] < x0+84) & (p[:, 2] > z0-20) & (p[:, 2] < z0+84))
        f = np.concatenate([A.faces(u) for u in mine])
        r = Cast(s.p[f])
        j, h = r.first(p[i, 0], p[i, 2], p[i, 1]+.04)
        ok = (j >= 0) & (np.abs(p[i, 1]-h) < .04)
        d = (np.clip(bary(s.p[f[j[ok]]], p[i[ok], 0], p[i[ok], 2]), 0, 1)*s.lift(f[j[ok]])).sum(1)
        small = i[ok], d
    # the ground every 25 cm, before and after
    field = None
    g = [f for f in s.src if f['what'] == 'cell' and f['path'] in out]
    if g:
        X, Z = np.meshgrid(x0+(np.arange(SIDE)+.5)*GRID, z0+(np.arange(SIDE)+.5)*GRID)
        f = np.arange(s.ng)
        a, b = (Cast(p).first(X.ravel(), Z.ravel(), np.full(X.size, s.high+5))[1].reshape(X.shape) for p in (s.p[f], s.now(f)))
        field = x0, z0, X.shape, None, None, a, b
    log = [(name(s, u), int(s.P['kind'][u]), round(float(s.P['area'][u]), 2), *(round(float(v), 1) for v in A.mid[u]), l) for u, l in A.lips.items()
           if x0 <= A.mid[u][0] < x0+64 and z0 <= A.mid[u][2] < z0+64]
    return q, out, dict(small=small, log=log, notes=A.notes), field


def flights(site):
    """sloped slabs below outdoor steps go down, so that they do not come out at the back of the treads"""
    out, rows_ = {}, {b['uid']: b for b in site.json('buildings/index.json')}
    for h in HAND['flights']:
        b = rows_[h['uid']]
        path = f"buildings/{h['uid']}.bin"
        t = File(site.raw(path), b['origin'], b['origin'][1]+b['bounds'][1]+14)
        dy = np.zeros(len(t.v))
        for p in np.flatnonzero((t.ink == INK(h['ink'])) & (t.slope > .2) & (t.area > 8)):
            f = t.t[t.up[t.piece == p]]
            n = np.cross(t.v[f[:, 1]]-t.v[f[:, 0]], t.v[f[:, 2]]-t.v[f[:, 0]])
            slope = f[np.abs(n[:, 1]) < .985*np.linalg.norm(n, axis=1)]
            level = f[np.abs(n[:, 1]) >= .985*np.linalg.norm(n, axis=1)]
            one = np.unique(together(t.v), return_inverse=True)[1]
            c = np.isin(one, one[np.unique(slope)]) & ~np.isin(one, one[np.unique(level)])
            c[np.unique(slope)] = True
            dy[c] = -h['down']
        out[path] = dy
    return out


def write(job):
    kind, path, dy, w = job
    out = Out(OUT, SITE)
    if kind == 'cell':
        c = next(c for c in cells(SITE) if c['path'] == path)
        y = codec.Cell(SITE.raw(path)).xyz[:, 1].astype('f8')+dy
        return path, (c, *cell_file(SITE, out, c, y, np.zeros(len(dy)), np.zeros(len(dy))))
    return path, tile_file(SITE, out, path, dy, w)


def begin_write(site, folder, out):
    global OUT
    begin(site, folder)
    OUT = out


def build(site, target, jobs, folder, only=None, found=None):
    from level import standin
    t0, target = time.time(), Path(target)
    if target.exists() and any(target.iterdir()):
        if not (target/'crossings-log.json').is_file():
            raise SystemExit(f'{target} holds something else')
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    say = lambda *q: print(f'{time.time()-t0:6.0f} s', *q, flush=True)
    S = Site(site)
    if found is None:
        found = find(site, jobs, folder, only)
    say(len(found), 'crossing cells')
    L = reach(S, found)
    if only:
        L = [q for q in L if meet((CORNER[0]+64*q[0][0], CORNER[1]+64*q[0][1], CORNER[0]+64*q[0][0]+64, CORNER[1]+64*q[0][1]+64), only)]
    sums, small, fields, log, notes = {}, {}, [], [], []
    say(len(L), 'squares')
    with ProcessPoolExecutor(jobs, initializer=begin, initargs=(site, folder)) as pool:
        for k, (q, out, more, field) in enumerate(pool.map(solve, L, chunksize=2)):
            for p, (i, d, w) in out.items():
                sums.setdefault(p, []).append((i, d, w))
            if more:
                log += more['log']; notes += more['notes']
                if more['small']:
                    small.update(zip(more['small'][0].tolist(), more['small'][1].tolist()))
            if field:
                fields.append(field)
            if k % 50 == 49:
                say(k+1, 'done')
    work = []
    for p, q in sums.items():
        n = struct.unpack_from('<I', S.raw(p))[0]
        up, dn, w = np.zeros(n), np.zeros(n), np.zeros(n)
        for i, d, a in q:
            up[i] += d; dn[i] += 1; w[i] = np.maximum(w[i], a)
        work.append(['cell' if p.startswith('ground') else 'tile', p, up/np.maximum(dn, 1), w])
    for p, dy in ({} if only else flights(S)).items():
        old = next((q for q in work if q[1] == p), None)
        if old:
            old[2] = np.where(dy != 0, dy, old[2])
        else:
            work.append(['tile', p, dy, np.zeros(len(dy))])
    out, change = Out(target, S), {}
    span = {t['path']: t for t in S.tiles()}
    house = {f"buildings/{b['uid']}.bin": k for k, b in enumerate(S.json('buildings/index.json'))}
    crc, count = {}, collections.Counter()
    with ProcessPoolExecutor(jobs, initializer=begin_write, initargs=(site, folder, str(target))) as pool:
        for path, r in pool.map(write, work):
            if path.startswith('ground'):
                c, n, k = r
                if n:
                    change.setdefault('ground/cells/index.json', {})[c['at']] = n
                    crc[c['name']] = k; count['ground cells'] += 1
            elif r[0]:
                if path in house:
                    change.setdefault('buildings/index.json', {})[house[path], 'sizes', 0] = r[0]
                    count['buildings'] += 1
                else:
                    f = span[path]
                    p, at = ('props/index.json', (f['row'], 8)) if f['part'] is None else ('props/cells/index.json', (f['key'], f['part'], 4))
                    change.setdefault(p, {})[at] = r[0]
                    if f['span'] >= 0:
                        change.setdefault('props/cells/heights.json', {})[(f['span'],)] = r[1]
                    count['object files'] += 1
    # the beaches keep a checksum of every ground cell they cut
    cut = S.json('shore/ground/faces.json')
    q = {(n, 'crc'): v for n, v in crc.items() if n in cut}
    if q:
        change['shore/ground/faces.json'] = q
    for p, q in change.items():
        out.save(p, edit(S.raw(p).decode('utf8'), q).encode('utf8'))
    if small:
        raw = S.raw('props/small/places.bin')
        dy = np.zeros(small_at(raw)[1])
        dy[list(small)] = list(small.values())
        out.save('props/small/places.bin', small_raised(raw, dy)); count['small things'] = int((np.abs(dy) > 5e-4).sum())
    moved = dict(moved={})
    standin(S, out, fields, moved)
    count.update(moved['moved'])
    shore(S, out)
    far(S, out)
    log = dict(site=[Path(p).name for p in site.split(';')], count=count, notes=notes, pieces=log)
    (target/'crossings-log.json').write_text(json.dumps(log)+'\n', encoding='utf8')
    f = [p for p in target.rglob('*') if p.is_file()]
    say(dict(count), len(f), 'files', round(sum(p.stat().st_size for p in f)/1e6, 1), 'MB in', target)
    why = collections.Counter(q[-1]['why'] for q in log['pieces'])
    print('pieces', dict(why))


def shore(site, out):
    """sizes and hashes of the shore, as level.py does it"""
    import hashlib
    old, text, any_ = site.json('shore/index.json')['files'], site.raw('shore/index.json').decode('utf8'), False
    for n in ('ground/base.bin', 'ground/faces.json'):
        f = out.folder/'public/shore'/n
        if f.is_file():
            data, entry = f.read_bytes(), f'"{n}":[%d,"%s"]'
            assert text.count(entry % tuple(old[n])) == 1, n
            text, any_ = text.replace(entry % tuple(old[n]), entry % (len(data), hashlib.sha1(data).hexdigest()[:8])), True
    if any_:
        out.save('shore/index.json', text.encode('utf8'))


def far(site, out):
    """the far versions of the buildings: corners that are those of a flight go with them"""
    blocks = site.json('buildings/horizon/index.json')
    for h in HAND['flights']:
        uid = h['uid']
        near = out.folder/f'public/buildings/{uid}.bin'
        if not near.is_file():
            continue
        a, b = codec.Tile(site.raw(f'buildings/{uid}.bin')), codec.Tile(out.raw(f'buildings/{uid}.bin'))
        m = np.flatnonzero(np.abs(b.xyz[:, 1]-a.xyz[:, 1]) > .03)
        key, start, end = blocks[uid]
        path = f'buildings/horizon/{key}.bin'
        raw = bytearray(out.raw(path))
        t = codec.Tile(bytes(raw[start:end]))
        d, i = cKDTree(a.xyz[m]).query(t.xyz, distance_upper_bound=.004)
        ok = np.isfinite(d)
        dy = np.zeros(t.n)
        dy[ok] = (b.xyz-a.xyz)[m[i[ok]], 1]
        print('far version of', uid, int(ok.sum()), 'corners')
        if ok.any():
            raw[start:end] = t.raised(dy)
            out.save(path, bytes(raw))


def cause(a, b):
    """why two pieces cross, in one word or two; None: harmless or no floor"""
    a, b = sorted((a, b), key=lambda e: e[0])
    ka, kb = a[0], b[0]
    ring = lambda e: e[1] in [INK(c) for c in RINGS]
    leaf = lambda e: bool(green(np.array(e[1])))
    if kb < THING or 3 in (ka, kb) or ring(a) or ring(b) or leaf(a) or leaf(b):
        return None
    if ka in WATER or POND in (ka, kb):
        return 'two waters' if ka in WATER and kb == POND else None
    if THING in (ka, kb) and INK(SHEET_INK) in (a[1], b[1]):
        return 'road sheet'
    new = lambda e: e[0] >= THING and e[4].split('_')[1:2] and e[4].split('_')[1].isdigit() and 900 <= int(e[4].split('_')[1]) < 950
    if new(a) or new(b):
        return 'beside new flights'
    if ka == HOUSE:
        return 'flight underlay' if max(a[3], b[3]) > .2 and min(a[3], b[3]) < .05 and max(a[2], b[2]) > 3 else None
    if ka in LAWNS and kb == HOUSE and b[2] >= 25:
        return 'building floor in lawn'
    if ka < THING:
        return ('large sheet' if b[2] >= 15 else 'building piece' if kb == HOUSE else 'slab')+(' over lawn or bed' if ka in LAWNS else ' over paving')
    return 'two pieces of paving'


def spots(r):
    """places with crossing cells: middle, cells, gap, the two pieces most often there"""
    from scipy import ndimage as nd
    if not r:
        return []
    x, z = (np.array([k[i] for k in r]) for i in (0, 1))
    i, j = ((x-x.min())//1).astype(int), ((z-z.min())//1).astype(int)
    m = np.zeros((j.max()+1, i.max()+1), bool)
    m[j, i] = True
    lab = nd.label(nd.binary_dilation(m, iterations=2), np.ones((3, 3)))[0][j, i]
    out = []
    for n in np.unique(lab):
        q = np.flatnonzero(lab == n)
        c = collections.Counter(cause(*r[k][4:6]) for k in q).most_common(1)[0][0]
        a = np.array([r[k][2] for k in q])
        k = q[np.hypot(x[q]-np.median(x[q]), z[q]-np.median(z[q])).argmin()]
        out.append((len(q), c, float(x[k]), float(z[k]), round(float(np.percentile(a, 80))), r[k][4][:5], r[k][5][:5]))
    return sorted(out, key=lambda o: -o[0])


def compare(before, after):
    """table of the causes, then the places that are left"""
    f = lambda r: collections.Counter(cause(*k[4:6]) for k in r)
    a, b = f(before), f(after)
    n = lambda r: len(spots([k for k in r if cause(*k[4:6])]))
    print(f'{"cause":32s} cells before   after')
    for k in sorted(set(a) | set(b), key=lambda k: (k is None, -a[k])):
        print(f'{k or "harmless or no floor":32s} {a[k]:12d} {b[k]:7d}')
    print(f'{"without the harmless":32s} {sum(a.values())-a[None]:12d} {sum(b.values())-b[None]:7d}   places {n(before)} -> {n(after)}')
    for q in spots([k for k in after if cause(*k[4:6])])[:40]:
        print('  left', *q, flush=True)


def begin_marks(*sites):
    """sites: (site, folder with its ground as shown), before and after"""
    global BOTH
    BOTH = [(Site(a), Files(Site(a)), Shown(f), laid_lawn(Site(a))) for a, f in sites]


def marks_one(q):
    """marks and lane lines on the roads of one square: for each its height above what lies below it, before and after, and the
    share of it that is hidden"""
    x0, z0 = CORNER[0]+64*q[0], CORNER[1]+64*q[1]
    both = [Square(*k, (x0-6, z0-6, x0+70, z0+70)) for k in BOTH]
    a = both[0]
    if a.empty:
        return []
    A, P = Apart(a, HAND), a.P
    here = lambda m: (m[:, 0] >= x0) & (m[:, 0] < x0+64) & (m[:, 2] >= z0) & (m[:, 2] < z0+64)
    U = np.flatnonzero(np.isin(P['kind'], (100, 101, 102, 103)) & (P['area'] < 40) & (P['area'] > .02) & ~A.sheet & ~A.ring & (A.at[1:] > A.at[:-1]))
    F = [a.c[A.faces(u)] for u in U[here(A.mid[U])]]
    lane = [k['paint'] for k in a.src if k['what'] == 'cell' and len(k['paint'])]
    lane = np.concatenate(lane) if lane else np.zeros((0, 3), 'i8')
    lane = lane[here(a.v[lane].mean(1))]
    if not F and not len(lane):
        return []
    c = np.concatenate(F+[lane])
    O = np.r_[np.repeat(np.arange(len(F)), [len(k) for k in F]), len(F)+np.arange(len(lane))].astype('i8')
    own = np.zeros(len(a.v), bool)
    own[c] = True
    w = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [2, 2, 1], [1, 2, 2], [2, 1, 2]])/np.array([3, 6, 6, 6, 5, 5, 5])[:, None]
    out = []
    for s in both:
        p = np.einsum('kc,ncd->nkd', w, s.v[c]).reshape(-1, 3)
        g = np.flatnonzero(~s.fine & ~((s.c >= 0) & own[s.c]).any(1))
        j, h = Cast(s.p[g]).first(p[:, 0], p[:, 2], p[:, 1]+.06)
        out.append(np.where(np.isnan(h), 9, p[:, 1]-h))
        if s is a:                                              # on a road?
            road = (j >= 0) & (np.isin(s.kind[g[j]], ASPHALT) | A.sheet[s.piece[g[j]]])
    O = np.repeat(O, len(w))
    size = np.bincount(O)
    mean = []
    for k in out:
        o = np.lexsort((k, O))                                  # median of each
        mean.append(k[o][np.r_[0, np.cumsum(size)[:-1]]+size//2])
    hid = [np.bincount(O, k < 0)/size for k in out]
    at = np.r_[0, np.cumsum(size)[:-1]]//len(w)
    m = np.flatnonzero((mean[0] > -.05) & (mean[0] < .03) & (np.bincount(O, road)/size > .6))
    p = a.v[c[at[m]]].mean(1)
    return [('mark' if k < len(F) else 'lane line', round(float(x), 1), round(float(z), 1), *(round(float(q[k])*1000, 1) for q in mean), *(round(float(q[k]), 2) for q in hid))
            for k, x, z in zip(m, p[:, 0], p[:, 2])]


def marks(before, after, jobs, folder, only=None):
    """does paint float or vanish?"""
    L = squares(Site(before), only)
    f = [Path(folder)/k for k in ('a', 'b')]
    for k, q in zip(f, (before, after)):
        k.mkdir()
        shown_ground(Site(q), around(L), k)
    out = []
    with ProcessPoolExecutor(jobs, initializer=begin_marks, initargs=((before, f[0]), (after, f[1]))) as pool:
        for r in pool.map(marks_one, L, chunksize=4):
            out += r
    for name_ in ('mark', 'lane line'):
        r = [k for k in out if k[0] == name_]
        if not r:
            continue
        h, c = (np.array([k[i:i+2] for k in r]) for i in (3, 5))
        moved = np.abs(h[:, 1]-h[:, 0]) > .2
        print(f'{name_}s {len(r)}, other height above the ground {int(moved.sum())}; more than half hidden {int((c[:, 0] > .5).sum())} -> {int((c[:, 1] > .5).sum())}; '
              f'more than 10 mm up {int((h[:, 0] > 10).sum())} -> {int((h[:, 1] > 10).sum())}, more than 20 mm {int((h[:, 0] > 20).sum())} -> {int((h[:, 1] > 20).sum())}')
        bad = [k for k in r if (k[4] > 12 and k[4] > k[3]+3) or (k[6] > .5 and k[6] > k[5]+.2)]
        print('  worse', len(bad), *sorted(bad, key=lambda k: -max(k[4]/100, k[6]))[:12], sep='\n    ')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('do', choices=('find', 'build', 'check'))
    p.add_argument('site')
    p.add_argument('out')
    p.add_argument('--jobs', type=int, default=3)
    p.add_argument('--box', type=float, nargs=4, help='x0 z0 x1 z1: only squares that touch this')
    p.add_argument('--found', help='build, check: the list that find has made of this site')
    p.add_argument('--left', help='check: writes the list of what is left')
    p.add_argument('--work', help='where temporary files go')
    a = p.parse_args()
    with tempfile.TemporaryDirectory(dir=a.work) as work:
        if a.do == 'check':
            now = find(str(Path(a.out)/'public')+';'+a.site, a.jobs, work, a.box)
            compare(json.loads(Path(a.found).read_text()) if a.found else find(a.site, a.jobs, work, a.box), now)
            marks(a.site, str(Path(a.out)/'public')+';'+a.site, a.jobs, work, a.box)
            if a.left:
                Path(a.left).write_text(json.dumps(now))
        elif a.do == 'find':
            r = find(a.site, a.jobs, work, a.box)
            Path(a.out).write_text(json.dumps(r))
            print(len(r), 'crossing cells')
        elif a.do == 'build':
            r = json.loads(Path(a.found).read_text()) if a.found else None
            if r is not None:
                shown_ground(Site(a.site), around(squares(Site(a.site), a.box)), work)
                r = [k for k in r if not a.box or a.box[0] < k[0] < a.box[2] and a.box[1] < k[1] < a.box[3]]
            build(a.site, a.out, a.jobs, work, a.box, r)


if __name__ == '__main__':
    main()
