"""Flat ground where it is flat in reality. README.md tells how.

    python level.py preview <site> <name> [--places FOLDER] [--out FOLDER]        one place: numbers and pictures, no files
    python level.py build <site> <overlay> [--places FOLDER] [--only NAME ..] [--jobs 4]     all places into an overlay
    python level.py check <site> <overlay> [--only NAME ..]                       numbers and pictures of a finished overlay
<site>: public folder, or several, best first ("a;b"); only read. FOLDER with the entries: places/ beside this file."""
import argparse
import pickle
import shutil
import tempfile
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from files import *

warnings.filterwarnings('ignore', category=RuntimeWarning)


# ---- entries
KEYS = {'name', 'polygon', 'mode', 'stiff', 'kerb', 'levels', 'cut', 'keep', 'stay', 'lay', 'open', 'reason', 'off', 'look', 'zone'}


def entries(folder):
    out, seen = [], set()
    for f in sorted(Path(folder).glob('*.json')):
        d = json.loads(f.read_text(encoding='utf8'))
        for e in d if isinstance(d, list) else d.get('places', [d]):
            bad = set(e)-KEYS
            if bad or 'name' not in e or 'polygon' not in e:
                raise SystemExit(f'{f.name}: {e.get("name")}: unknown or missing keys {bad or "name, polygon"}')
            if e['name'] in seen:
                raise SystemExit(f'two places with the name {e["name"]}')
            seen.add(e['name'])
            if e.get('off'):
                continue
            if e.get('mode', 'slope') not in STIFF:
                raise SystemExit(f'{e["name"]}: mode is one of {", ".join(STIFF)}')
            q = polygon(e['polygon'])
            out.append(dict(e, file=f.name, poly=q, stiff=float(e.get('stiff') or STIFF[e.get('mode', 'slope')])))
    return sorted(out, key=lambda e: e['name'])


def around(e, reach=CONTEXT):
    b = e['poly'].bounds
    return b[0]-reach, b[1]-reach, b[2]+reach, b[3]+reach


def with_it(e, all_):
    box = around(e)
    return [o for o in all_ if meet(box, around(o, FADE))]


def doors(box):
    return [r for r in json.loads((HERE/'doors.json').read_text()) if box[0] < r[0] < box[2] and box[1] < r[1] < box[3]]


def now_of(site, e, near):
    f = lambda k: [polygon(q) for o in near for q in o.get(k, [])]
    return Now(site, around(e), f('stay'), f('lay'), f('open'))


# ---- phases, each for one place in one process
def begin(site, folder, all_):
    global SITE, WORK, ALL
    full_speed()
    warnings.filterwarnings('ignore', category=RuntimeWarning)
    SITE, WORK, ALL = Site(site), Path(folder) if folder else None, all_


def phase1(k):
    e = ALL[k]
    near = with_it(e, ALL)
    n = now_of(SITE, e, near)
    r = Relief(n, e, near, doors(n.box))
    out = {}
    for c in n.G.cells:
        i = np.flatnonzero(r.w[c['first']:c['first']+c['n']] > 0)
        if len(i):
            j = i+c['first']
            out[c['path']] = i, r.y[j], r.w[j], r.area[j] >= 0
    if WORK:
        with open(WORK/f'n{k}.pkl', 'wb') as f:
            pickle.dump((r.N, r.skin, r.seat), f)
    return k, out, r.notes


class Ground1:
    """new heights of the ground, from all places"""

    def __init__(self):
        self.s = {}

    def add(self, part):
        for p, (i, y, w, h) in part.items():
            self.s.setdefault(p, []).append((i, y, w, h))

    def of(self, path, old):
        """height, weight and whether the corner belongs to hard ground"""
        up, dn, most, hard = np.zeros(len(old)), np.zeros(len(old)), np.zeros(len(old)), np.zeros(len(old))
        for i, y, w, h in self.s.get(path, []):
            up[i] += w**2*(y-old[i]); dn[i] += w**2
            most[i] = np.maximum(most[i], w); hard[i] += w**2*h
        on = dn > 0
        d = np.where(on, up/np.where(on, dn, 1), 0)*most
        return old+d, most, np.where(on, hard/np.where(on, dn, 1), 0)


class Kept:
    """what phase 2 needs of phase 1"""

    def __init__(self, N, skin, seat):
        self.N, self.skin, self.seat = N, skin, seat


def new_heights(n, ground):
    y = n.G.v[:, 1].copy()
    for c in n.G.cells:
        s = np.s_[c['first']:c['first']+c['n']]
        y[s] = ground.of(c['path'], n.G.v[s, 1])[0]
    return y


def phase2(k):
    e = ALL[k]
    near = with_it(e, ALL)
    n = now_of(SITE, e, near)
    with open(WORK/f'n{k}.pkl', 'rb') as f:
        kept = Kept(*pickle.load(f))
    with open(WORK/'ground.pkl', 'rb') as f:
        ground = pickle.load(f)
    a = Along(n, kept, new_heights(n, ground), e)
    out = dict(tiles={}, plants={}, beds={}, notes=a.notes, paint={})
    changed = np.zeros(len(n.G.v), bool)
    changed[a.paint] = np.abs(a.v[a.paint, 1]-n.G.v[a.paint, 1]) > 1e-4
    for c in n.G.cells:
        i = np.flatnonzero(changed[c['first']:c['first']+c['n']])
        if len(i):
            out['paint'][c['path']] = i, a.v[i+c['first'], 1], np.ones(len(i)), np.zeros(len(i), bool)
    for f in n.T.files:
        s = np.s_[f['first']:f['first']+f['n']]
        i = np.flatnonzero((a.w[s] > 0))
        if len(i) and np.abs(a.dy[s]).max() > 1e-4:
            out['tiles'][f['path']] = i, a.dy[s][i].astype('f4'), a.w[s][i].astype('f4')
    b = n.box
    inner = lambda x, z: np.flatnonzero((x > b[0]+1) & (x < b[2]-1) & (z > b[1]+1) & (z < b[3]-1))

    def ask(x, y, z, ring=0.):
        i = inner(x, z)
        return i, a.points(x[i], y[i], z[i], ring), .001+weight(e, x[i], z[i])
    for c in SITE.json('trees/cells/index.json')['cells']+[dict(name='trunks', x0=-1e5, z0=-1e5, x1=1e5, z1=1e5)]:
        if meet(b, (c['x0'], c['z0'], c['x1'], c['z1'])):
            q = codec.Plants(SITE.raw(f"trees/cells/{c['name']}.bin")).xyz.astype('f8')
            out['plants'][f"trees/cells/{c['name']}.bin"] = ask(*q.T)
    for name, x, z in SITE.json('beds/index.json')['cells']:
        if meet(b, (x, z, x+64, z+64)):
            q = codec.Beds(SITE.raw(f'beds/{name}.bin'), x, z).xyz
            out['beds'][f'beds/{name}.bin', x, z] = ask(*q.T)
    q = small_read(SITE)
    if q is not None:
        out['small'] = ask(*q.T, .12)
    lamps = np.array([r[:3] for r in SITE.json('finishes/street-lamps.json')], 'f8')
    i = inner(lamps[:, 0], lamps[:, 2])
    out['lamps'] = i, on_things(a, lamps[i]), .001+weight(e, lamps[i, 0], lamps[i, 2])
    # the ground itself every 0.25 m for the stand-in, the floor for what is known only roughly
    g = a.all.down(n.X.ravel(), n.Z.ravel())[1].reshape(n.X.shape)
    m = np.abs(g-n.g) > 1e-4
    out['field'] = (n.R.x0, n.R.z0, n.R.shape, a.soft.astype('f4'), (.001+weight(e, n.X.ravel(), n.Z.ravel()).reshape(n.X.shape)).astype('f4'), n.g.astype('f4'), g.astype('f4')) if m.any() else None
    return k, out


def on_things(a, p):
    """change of points on a post or a seat: that of the thing around them, else of the floor below"""
    d = a.now.R.at(a.soft, p[:, 0], p[:, 2])
    boxes = getattr(a, 'moved', [])
    if len(p) and boxes:
        lo, hi, v = (np.array(q) for q in zip(*boxes))
        for k, (x, y, z) in enumerate(p):
            m = np.flatnonzero((lo[:, 0] < x+.3) & (hi[:, 0] > x-.3) & (lo[:, 2] < z+.3) & (hi[:, 2] > z-.3) & (hi[:, 1] > y-.8) & (lo[:, 1] < y+.3))
            if len(m):
                d[k] = v[m[np.argmin(np.prod((hi-lo)[m][:, [0, 2]]+.1, 1))]]
    return d


class Sum:
    """changes of the rows of one file, from all places"""

    def __init__(self, n):
        self.up, self.dn, self.most = np.zeros(n), np.zeros(n), np.zeros(n)

    def add(self, i, d, w):
        ok = np.isfinite(d)
        i, d, w = i[ok], np.asarray(d, 'f8')[ok], np.asarray(w, 'f8')[ok]
        self.up[i] += w*w*d; self.dn[i] += w*w
        self.most[i] = np.maximum(self.most[i], w)
        return self

    def dy(self):
        return np.where(self.dn > 0, self.up/np.where(self.dn > 0, self.dn, 1), 0)


class Field:
    """change of the floor anywhere, from the grids of all places"""

    def __init__(self, parts):
        self.parts = [(Raster((x0, z0), STEP, tuple(s)), d, w) for x0, z0, s, d, w, *_ in parts]

    def at(self, x, z):
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        up, dn = np.zeros(x.shape), np.zeros(x.shape)
        for R, d, w in self.parts:
            m = (x > R.x0+.5) & (x < R.x0+R.w*STEP-.5) & (z > R.z0+.5) & (z < R.z0+R.h*STEP-.5)
            if m.any():
                q = R.at(w, x[m], z[m])**2
                up[m] += q*R.at(d, x[m], z[m]); dn[m] += q
        return np.where(dn > 0, up/np.where(dn > 0, dn, 1), 0)


def write_ground(job):
    c, y, w, h = job
    return c, cell_file(SITE, Out(OUT, SITE), c, y, w, h)


def write_tile(job):
    path, dy, w = job
    return path, tile_file(SITE, Out(OUT, SITE), path, dy, w)


def begin_write(site, out):
    global OUT
    begin(site, None, [])
    OUT = out


NEEDS = ('ground/cells/index.json', 'ground/cells/base.bin', 'ground/covered.bin', 'ground/barriers.bin', 'props/index.json', 'buildings/index.json',
         'beds/index.json', 'trees/cells/index.json', 'trees/cells/trunks.bin', 'finishes/street-lamps.json', 'places.json', 'shore/index.json', 'shore/ground/base.bin')


def build(a):
    t0, all_ = time.time(), entries(a.places)
    if a.only:
        miss = set(a.only)-{e['name'] for e in all_}
        if miss:
            raise SystemExit(f'no place with the name {", ".join(miss)}')
        all_ = [e for e in all_ if e['name'] in a.only]
    site, target = Site(a.site), Path(a.overlay)
    miss = [p for p in NEEDS if not any((q/p).is_file() for q in site.layers)]
    if miss:
        raise SystemExit(f'the site has no {", ".join(miss)}: name a second folder that has them, "a;b"')
    if target.exists() and any(target.iterdir()):
        if not (target/'level.json').is_file():
            raise SystemExit(f'{target} holds something else')
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    say = lambda *q: print(f'{time.time()-t0:6.1f} s', *q, flush=True)
    log = dict(site=a.site, places=[e['name'] for e in all_], notes={})
    with tempfile.TemporaryDirectory(dir=target) as work:
        ground, G = Path(work), Ground1()
        with ProcessPoolExecutor(min(a.jobs, len(all_)), initializer=begin, initargs=(a.site, work, all_)) as pool:
            for k, part, notes in sorted(pool.map(phase1, range(len(all_))), key=lambda r: r[0]):
                G.add(part)
                log['notes'][all_[k]['name']] = notes
            with open(ground/'ground.pkl', 'wb') as f:
                pickle.dump(G, f)
            say('ground of', len(all_), 'places')
            got = [r for _, r in sorted(pool.map(phase2, range(len(all_))), key=lambda r: r[0])]
            for r in got:
                G.add(r['paint'])
        say('things')
    for e, r in zip(all_, got):
        log['notes'][e['name']] += r['notes']
    out = Out(target, site)
    size, crc, spans = {}, {}, {}
    jobs = []
    for c in cells(site):
        if c['path'] in G.s:
            old = codec.Cell(site.raw(c['path'])).xyz[:, 1].astype('f8')
            jobs.append((c, *G.of(c['path'], old)))
    tiles = {}
    for r in got:
        for p, q in r['tiles'].items():
            if p not in tiles:
                tiles[p] = Sum(struct.unpack_from('<I', site.raw(p))[0])
            tiles[p].add(*q)
    with ProcessPoolExecutor(a.jobs, initializer=begin_write, initargs=(a.site, str(target))) as pool:
        for c, (n, k) in pool.map(write_ground, jobs):
            if n:
                size[c['path']], crc[c['name']] = n, k
        for p, (n, k) in pool.map(write_tile, [(p, s.dy(), np.minimum(s.most, 1)) for p, s in tiles.items()], chunksize=2):
            if n:
                size[p], spans[p] = n, k
    say(len(crc), 'ground cells,', len(spans), 'object files')
    points(site, out, got, log)
    single(site, out, got, size, crc, spans, log, G)
    say('all other files')
    log['files'] = sorted(p.relative_to(target).as_posix() for p in target.rglob('*') if p.is_file())
    (target/'level.json').write_text(json.dumps(log, indent=1, ensure_ascii=False)+'\n', encoding='utf8')
    say(len(log['files']), 'files,', round(sum((target/p).stat().st_size for p in log['files'])/1e6, 1), 'MB in', target)
    return all_


def points(site, out, got, log):
    """plants, beds, small things"""
    count = {}
    for kind in ('plants', 'beds'):
        rows = {}
        for r in got:
            for p, q in r[kind].items():
                rows.setdefault(p, []).append(q)
        for p, qs in rows.items():
            path, *corner = p if isinstance(p, tuple) else (p,)
            t = codec.Beds(site.raw(path), *corner) if corner else codec.Plants(site.raw(path))
            s = Sum(len(t.xyz))
            for q in qs:
                s.add(*q)
            dy = s.dy()
            dy[np.abs(dy) < (1/1024 if corner else 2e-4)] = 0
            if dy.any():
                out.save(path, t.raised(dy))
                count[kind] = count.get(kind, 0)+int((dy != 0).sum())
    if any('small' in r for r in got):
        raw = site.raw('props/small/places.bin')
        s = Sum(small_at(raw)[1])
        for r in got:
            s.add(*r['small'])
        dy = s.dy(); dy[np.abs(dy) < 5e-4] = 0
        if dy.any():
            out.save('props/small/places.bin', small_raised(raw, dy))
            count['small things'] = int((dy != 0).sum())
    log['moved'] = count


def single(site, out, got, size, crc, spans, log, ground=None):
    """files of which there is one for the whole campus"""
    fields = [r['field'] for r in got if r['field']]
    F = Field(fields)
    # sizes and heights in the lists
    change = {}
    for c in cells(site):
        if c['path'] in size:
            change.setdefault('ground/cells/index.json', {})[c['at']] = size[c['path']]
    for f in site.tiles():
        if f['path'] in size:
            p, at = ('props/index.json', (f['row'], 8)) if f['part'] is None else ('props/cells/index.json', (f['key'], f['part'], 4))
            change.setdefault(p, {})[at] = size[f['path']]
            if f['span'] >= 0:
                change.setdefault('props/cells/heights.json', {})[(f['span'],)] = spans[f['path']]
    # lamps
    lamps = site.json('finishes/street-lamps.json')
    s = Sum(len(lamps))
    for r in got:
        s.add(*r['lamps'])
    for k in np.flatnonzero(np.abs(s.dy()) > 1e-3):
        change.setdefault('finishes/street-lamps.json', {})[int(k), 1] = round(lamps[k][1]+float(s.dy()[k]), 3)
    # heights at which one arrives
    P = site.json('places.json')
    for i, p in enumerate(P['places']):
        if 'landing' in p:
            d = float(F.at([p['x']], [p['z']])[0])
            if abs(d) > .02:
                change.setdefault('places.json', {})['places', i, 'landing'] = round(p['landing']+d, 2)
    log['lists'] = {p: len(q) for p, q in change.items()}
    # the beaches keep a checksum of every ground cell they cut
    cut = site.json('shore/ground/faces.json')
    q = {(n, 'crc'): v for n, v in crc.items() if n in cut}
    if q:
        change['shore/ground/faces.json'] = q
    for p, q in change.items():
        out.save(p, edit(site.raw(p).decode('utf8'), q).encode('utf8'))
    # lawn and earth laid beside steps
    raw = bytearray(site.raw('ground/cells/laid.bin')) if (lambda: any((p/'ground/cells/laid.bin').is_file() for p in site.layers))() else b''
    hard = laid_hard(site)                                   # hard pieces have their own new heights
    given = laid_rows(site)[2][hard][..., 1].ravel()
    given = ground.of(LAID_GROUND, given)[0]-given if ground and hard.any() else None
    below = np.repeat(laid_below(site), 3)
    i = n = done = at_hard = 0
    while i < len(raw):
        rows, m = struct.unpack_from('<II', raw, i+4)
        at = i+12+20*rows
        v = np.frombuffer(raw, '<f4', 9*m, at).reshape(-1, 3).copy()
        d = F.at(v[:, 0], v[:, 2])
        if given is not None:
            q = np.repeat(hard[done:done+m], 3)
            d[q] = given[at_hard:at_hard+q.sum()]
            at_hard += int(q.sum())
        d[below[3*done:3*(done+m)]] = 0
        done += m
        k = np.abs(d) > 5e-4
        if k.any():
            v[k, 1] += d[k].astype('f4')
            raw[at:at+36*m] = v.astype('<f4').tobytes()
            n += int(k.sum())
        i = at+36*m
    if n:
        out.save('ground/cells/laid.bin', bytes(raw)); log['moved']['corners of laid lawn'] = n
    rough(site, out, F, log)
    standin(site, out, fields, log)
    # the light charts of seats lie in src
    p = next((q/'../src/receivers.json' for q in site.layers if (q/'../src/receivers.json').is_file()), TOOLS.parent/'src/receivers.json')
    text = p.read_text(encoding='utf8')
    q = {}
    for c, chart in enumerate(json.loads(text)['charts']):
        a = np.array(chart['corners'])
        d = float(np.median(F.at(a[:, 0], a[:, 2])))
        if abs(d) > 1e-3:
            for k, v in enumerate(a):
                q['charts', c, 'corners', k, 1] = round(float(v[1]+d), 5)
    if q:
        out.save('receivers.json', edit(text, q).encode('utf8'), False, 'src'); log['moved']['light charts'] = len(q)//4
    # sizes and hashes of the shore
    old, text, any_ = site.json('shore/index.json')['files'], site.raw('shore/index.json').decode('utf8'), False
    for name in ('ground/base.bin', 'ground/faces.json'):
        f = out.folder/'public/shore'/name
        if f.is_file():
            data, entry = f.read_bytes(), f'"{name}":[%d,"%s"]'
            assert text.count(entry % tuple(old[name])) == 1, name
            text, any_ = text.replace(entry % tuple(old[name]), entry % (len(data), hashlib.sha1(data).hexdigest()[:8])), True
    if any_:
        out.save('shore/index.json', text.encode('utf8'))


def rough(site, out, F, log):
    """floors under roofs and barriers, in steps of 0.1 m (as rest.py does it)"""
    raw = site.raw('ground/covered.bin')
    k = struct.unpack_from('<I', raw)[0]
    head = np.frombuffer(raw, '<f4', 3*k, 4).reshape(-1, 3).copy()
    cell = np.frombuffer(raw, 'u1', 1024*k, 4+12*k).reshape(-1, 1024).copy()
    b, c = np.nonzero(cell)
    d = F.at((head[b, 0].astype('f8')*32+c % 32+.5)*.2, (head[b, 1].astype('f8')*32+c//32+.5)*.2)
    y = head[b, 2]+.1*(cell[b, c].astype('f8')-1)
    big = np.isin(b, np.unique(b[np.abs(d) > .1]))
    o = np.flatnonzero(big)
    for s in np.split(o, np.flatnonzero(np.diff(b[o]))+1) if len(o) else []:
        q, h = b[s[0]], y[s]+d[s]
        head[q, 2] = np.float32(h.min())
        cell[q, c[s]] = np.minimum(np.rint((h-h.min())/.1)+1, 255)
    under = int((np.abs(d[o]) > 1e-3).sum())
    if len(o):
        out.save('ground/covered.bin', raw[:4]+head.tobytes()+cell.tobytes())
    raw = site.raw('ground/barriers.bin')
    m, total = struct.unpack_from('<II', raw)
    head = np.frombuffer(raw, '<i2', 4*m, 8).reshape(4, m).astype(int)
    tag, low = np.frombuffer(raw, 'u1', 2*total, 8+8*m).reshape(2, total)
    own = np.repeat(np.arange(m), head[3])
    level = (tag >> 7).astype(int)*256+low
    d = np.rint(F.at((head[0, own]*8+(tag & 7)+.5)*.2, (head[1, own]*8+(tag >> 3 & 7)+.5)*.2)/.1).astype(int)
    if d.any():
        q = np.unique(own[d != 0])
        s = np.isin(own, q)
        h = head[2, own]+level+d
        least = np.full(m, 10**6)
        np.minimum.at(least, own[s], h[s])
        head[2, q] = np.minimum(head[2, q], least[q])
        new = np.where(s, h-head[2, own], level)
        assert new.min() >= 0 and new.max() < 512, 'a barrier block spans more than 51 m'
        out.save('ground/barriers.bin', raw[:8]+head.astype('<i2').tobytes()+((tag & 127) | (new >> 8 << 7)).astype('u1').tobytes()+(new & 255).astype('u1').tobytes())
    log['moved'].update({'cells of floors under roofs': under, 'barriers': int((d != 0).sum())})


def grid_height(corners, centres, i, j, u, v):
    """height of the 8 m stand-in as src/terrain-fallback.js draws it (tools/ground25/rest.py)"""
    a, b, d, e, m = (q*.005 for q in (corners[j, i], corners[j, i+1], corners[j+1, i], corners[j+1, i+1], centres[j, i]))
    near = np.minimum.reduce([u, 1-u, v, 1-v])
    side = np.select([near == v, near == 1-v, near == u], [np.stack([a, b]), np.stack([d, e]), np.stack([a, d])], np.stack([b, e]))
    s = np.where((near == v) | (near == 1-v), u, v)
    return side[0]*(1-s-near)+side[1]*(s-near)+m*2*near


def standin(site, out, fields, log):
    """The 8 m stand-in ground is drawn 0.4 m lower while a sector is on its way. Where it would come through the new ground
    more than before, its square goes down (the rule of steps/standin.mjs)"""
    for path in ('ground/cells/base.bin', 'shore/ground/base.bin'):
        raw = site.raw(path)
        s = codec.StandIn(raw)
        corners, centres = s.corners.copy(), s.centres.copy()
        for _ in range(4):
            need = np.zeros(corners.shape, 'i8')
            for x0, z0, shape, _, _, g0, g1 in fields:
                X, Z = Raster((x0, z0), STEP, tuple(shape)).centres()
                m = (g1 < g0-1e-4) & (X > s.x[0]) & (X < s.x[-1]) & (Z > s.z[0]) & (Z < s.z[-1])
                if not m.any():
                    continue
                x, z = (X[m]-s.x[0])/8, (Z[m]-s.z[0])/8
                i, j = x.astype(int), z.astype(int)
                was = grid_height(s.corners, s.centres, i, j, x-i, z-j)-g0[m]
                over = grid_height(corners, centres, i, j, x-i, z-j)-g1[m]-np.maximum(was, .35)
                np.maximum.at(need, (j, i), np.ceil(np.maximum(over, 0)/.005-1e-6).astype('i8'))
            if not need.any():
                break
            deep = need.copy()
            deep[1:] = np.maximum(deep[1:], need[:-1])
            q = deep.copy(); deep[:, 1:] = np.maximum(deep[:, 1:], q[:, :-1])
            corners, centres = corners-deep, centres-need
        if (corners != s.corners).any():
            out.save(path, s.changed(corners, centres)); log['moved'][path] = int((corners != s.corners).sum())


def preview(a):
    import views
    t0 = time.time()
    all_ = entries(a.places)
    e = next((e for e in all_ if e['name'] == a.name), None)
    if e is None:
        raise SystemExit(f'no place with the name {a.name}: '+', '.join(e['name'] for e in all_))
    if a.look:
        e['look'] = [[float(v) for v in q.split(',')] for q in a.look]
    begin(a.site, None, all_)
    near = with_it(e, all_)
    n = now_of(SITE, e, near)
    r = Relief(n, e, near, doors(n.box))
    y = n.G.v[:, 1]*(1-r.w)+r.y*r.w
    along = Along(n, r, y, e)
    t = time.time()-t0
    out = Path(a.out or tempfile.gettempdir())/'level'
    out.mkdir(parents=True, exist_ok=True)
    views.report(n, r, along, e, out, r.notes+along.notes, doors(n.box))
    print(f'{t:.0f} s for the place, {time.time()-t0:.0f} s with pictures')


def check_one(job):
    import views
    k, out, before = job
    e = ALL[k]
    near = with_it(e, ALL)
    old = Site(before)
    n = now_of(old, e, near)
    g, t = Ground(SITE, n.box), Things(SITE, n.box)
    assert len(g.v) == len(n.G.v) and len(t.v) == len(n.T.v), 'the overlay belongs to another state of the site'
    r = object.__new__(Relief)
    r.now, r.notes = n, []
    r.nominal(); r.kerbs(near)
    n.entry_poly = e['poly']
    return e['name'], views.write(n, views.State(n, n.G.v, n.T.v), views.State(n, g.v, t.v), e, out, getattr(r, 'line', None), doors(n.box), [])


def check(a):
    all_ = [e for e in entries(a.places) if not a.only or e['name'] in a.only]
    out = Path(a.out or tempfile.gettempdir())/'level'
    out.mkdir(parents=True, exist_ok=True)
    after = str(Path(a.overlay)/'public')+';'+a.site
    with ProcessPoolExecutor(min(a.jobs, len(all_)), initializer=begin, initargs=(after, None, all_)) as pool:
        for _ in pool.map(check_one, [(k, out, a.site) for k in range(len(all_))]):
            pass


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='do', required=True)
    for name in ('preview', 'build', 'check'):
        q = sub.add_parser(name)
        q.add_argument('site')
        q.add_argument('name' if name == 'preview' else 'overlay')
        q.add_argument('--places', default=str(HERE/'places'))
        q.add_argument('--out')
        q.add_argument('--only', nargs='*')
        q.add_argument('--jobs', type=int, default=4)
        q.add_argument('--look', action='append', help='a view: --look=x,z,heading[,tilt] (heading 0 = north, 90 = east), may stand several times')
    a = p.parse_args()
    if a.do == 'preview':
        preview(a)
    elif a.do == 'build':
        build(a)
    else:
        check(a)


if __name__ == '__main__':
    main()
