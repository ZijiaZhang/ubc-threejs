"""Pack the object files of the outer map into the tiles of the page.

    python tools/outer/load/pack.py [--parts S/outer/parts] [--out public/outer] [--only 'homes/06*,edges/h12*']
                                    [--packages homes,village,edges,ground] [--light quick|<light.npz>] [--points <points.npz>]

--light quick   a guess from height and direction, takes no time; good enough to look at shapes.
--points file   only collects the points where light is needed (for trace.py), writes nothing else.
--light file    the light of these points, as trace.py gives it.
--tight         the same bytes, squeezed harder by 7-Zip (SEVENZIP=<7z.exe>): 7 % smaller, a minute longer. With --index only that.
Without --only everything is packed and old tiles are removed. Prints one place to look from for every object if there are at most 12.

near/<i>_<j>.bin  one OHM3 mesh for a tile of 64 m       far/<i>_<j>.bin  one for a block of 256 m, one index range per tile
An object of up to 40 m stays whole in the tile of its middle. A longer one is cut at the borders of the tiles.
"""
import argparse, fnmatch, glob, hashlib, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import outer_codec as oc
from outer_codec import TILE, BLOCK

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUTER = os.path.abspath(os.path.join(ROOT, '..'))
PACKAGES = ('homes', 'village', 'edges', 'ground')
CELL, WHOLE = .8, 40.
DENSE = 2., 24       # light samples per square metre, and at most this many for a triangle
PULL = .12          # how strongly a light row holds on to the mean of its samples
STEPS = (3, 4, 6)   # light is kept in steps of 255 for the sky, the green of a bounce, and what red and blue differ from it


# ---------------------------------------------------------------- cutting
def cut(o, axis, at):
    """Splits an object at a plane x = at (axis 0) or z = at (axis 2) into (below, above)."""
    x, t = o['xyz'][:, axis] - at, o['tri']
    s = x[t]
    low, high = (s <= 1e-4).all(1), (s >= -1e-4).all(1)
    both = low & high; high &= ~both
    cross = ~(low | high)
    # Lit panes keep their four corners, small things stay whole.
    ext = o['xyz'][t].max(1) - o['xyz'][t].min(1)
    f = o['finish'].astype(int); coded = (f[:, 3] == 1) & (f[:, 2] > 127) & (abs(f[:, :2] - 127.5) > 120).all(1)   # panes that say where their corners are
    stay = cross & ((o['finish'][t, 3] > 15).any(1) | coded[t].any(1) | (ext.max(1) < 1.5))
    mean = s.mean(1)
    # Both triangles of a pane go the same way, or half a window hangs in the air while one tile is near and the other far.
    k = np.flatnonzero(stay & ((o['finish'][t, 3] > 15).any(1) | coded[t].any(1)))
    if len(k):
        pane = np.arange(len(x))
        for _ in range(3): np.minimum.at(pane, t[k].reshape(-1), np.repeat(pane[t[k]].min(1), 3))
        pane = pane[t[k, 0]]; mean[k] = (np.bincount(pane, mean[k]) / np.maximum(np.bincount(pane), 1))[pane]
    low |= stay & (mean <= 0); high |= stay & (mean > 0); cross &= ~stay
    parts = []
    for side, keep in ((-1, low), (1, high)):
        v, n, f, tri = [], [], [], []
        size = 0
        for a in np.flatnonzero(cross):
            q = t[a]; d = s[a] * side; poly = []
            for k in range(3):
                i, j = q[k], q[(k + 1) % 3]; di, dj = d[k], d[(k + 1) % 3]
                if di >= 0: poly.append((o['xyz'][i], o['n'][i], o['finish'][i].astype(float)))
                if di * dj < 0:
                    u = di / (di - dj); e = lambda key: o[key][i].astype(float) * (1 - u) + o[key][j].astype(float) * u
                    g = e('finish'); g[3] = o['finish'][i, 3]
                    # The lowest bits of the colour name the pattern of claddings and roofs, they must not be mixed.
                    if 12 <= g[3] <= 14: low_bits = o['finish'][i, :3] & 1; g[:3] = np.clip(np.round((g[:3] - low_bits) / 2), 0, 127) * 2 + low_bits
                    poly.append((e('xyz'), e('n'), g))
            if len(poly) < 3: continue
            for p in poly: v.append(p[0]); n.append(p[1]); f.append(p[2])
            tri += [(size, size + k, size + k + 1) for k in range(1, len(poly) - 1)]; size += len(poly)
        a = dict(xyz=o['xyz'], n=o['n'], finish=o['finish'], tri=t[keep])
        if size:
            m = np.asarray(n, 'f4'); m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
            a = join([a, dict(xyz=np.asarray(v, 'f4'), n=m, finish=np.round(f).astype('u1'), tri=np.asarray(tri, 'i4'))])
        parts.append(used(a))
    return parts

def used(o):
    ids, back = np.unique(o['tri'], return_inverse=True)
    return dict(xyz=o['xyz'][ids], n=o['n'][ids], finish=o['finish'][ids], tri=back.reshape(-1, 3).astype('i4'))

def join(parts):
    at = np.cumsum([0] + [len(p['xyz']) for p in parts])
    return dict(**{k: np.concatenate([p[k] for p in parts]) for k in ('xyz', 'n', 'finish')}, tri=np.concatenate([p['tri'] + a for p, a in zip(parts, at)]))

def tiles_of(near, far, whole=WHOLE):
    """{(i, j): (near, far)}"""
    x = np.concatenate([near['xyz'], far['xyz']])
    lo, hi = x.min(0), x.max(0); size = hi - lo
    home = tuple(int(math.floor((lo[k] + hi[k]) / 2 / TILE)) for k in (0, 2))
    if max(size[0], size[2]) <= whole: return {home: (near, far)}
    out = {}
    for which, o in enumerate((near, far)):
        if not len(o['tri']): continue
        rest = o
        for i in range(math.floor(lo[0] / TILE), math.floor(hi[0] / TILE) + 1):
            row, rest = cut(rest, 0, (i + 1) * TILE) if rest is not None and len(rest['tri']) else (None, None)
            if row is None: break
            for j in range(math.floor(lo[2] / TILE), math.floor(hi[2] / TILE) + 1):
                piece, row = cut(row, 2, (j + 1) * TILE)
                if len(piece['tri']): out.setdefault((i, j), [oc.empty(), oc.empty()])[which] = piece
                if not len(row['tri']): break
    return {k: tuple(v) for k, v in out.items()}


# ---------------------------------------------------------------- light
def spots(o, low, units, cell=CELL, dense=DENSE):
    """Where the light of a mesh is asked for: places spread over all triangles, large ones get more. Returns the units of a
    cell, and per place its three light rows, their shares, square metres, point, normal and whether it is a leaf."""
    x, n, t = o['xyz'].astype(float), o['n'].astype(float), o['tri']
    cell = max(160, int(round(cell * units)))
    key, first = oc.light_rows(np.round((x - low) * units).astype(np.int64), oc.octahedron(n), o['finish'][:, 3], cell)
    e = x[t]; area = np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1) / 2
    count = np.clip(np.round(area * dense[0]), 1, dense[1]).astype(int); who = np.repeat(np.arange(len(t)), count)
    turn = np.arange(len(who)) - np.repeat(np.cumsum(count) - count, count)
    # An even spread: Roberts' R2 row of points, folded into the triangle.
    u, v = (.21 + .7548776662 * turn) % 1, (.32 + .5698402910 * turn) % 1; flip = u + v > 1; u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    b = np.stack([1 - u - v, u, v], 1); b[count[who] == 1] = 1 / 3
    q, m = t[who], (n[t[who]] * b[:, :, None]).sum(1); m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-6)
    return cell, len(first), key[q], b, np.maximum(area[who] / count[who], 1e-4), (x[q] * b[:, :, None]).sum(1), m, o['finish'][q[:, 0], 3] == oc.KINDS['leaf']

def fit(rows, key, share, w, light):
    """The light rows whose blend over the triangles comes closest to the samples (least squares, a little pulled to the
    mean of the samples around). light: bytes as trace.py gives them. Samples behind a board or inside a wall do not count."""
    y = np.asarray(light, float) / 255; y[:, 1:] **= 2                        # the page blends the square of the bytes
    y[:, 1:] *= 4; seen = (y[:, 0] > .012) | (y[:, 1:].max(1) > .004)
    k = key.reshape(-1); total = lambda v: np.bincount(k, v.reshape(-1), rows)
    a = share * (w * seen)[:, None]; full = total(a); blind = full <= 1e-9
    if blind.any():       # rows that only have covered samples take these
        extra = ~seen & blind[key].any(1); a[extra] = share[extra] * w[extra, None]; full = total(a)
    weight = np.where(a.sum(1) > 0, w, 0); full = np.maximum(full, 1e-12); mean = np.stack([total(a * y[:, c, None]) for c in range(10)], 1) / full[:, None]
    pull = PULL * full; diag = total(a * share) + pull; out = np.empty((rows, 10))
    low, high = np.full((rows, 10), 9.), np.full((rows, 10), -9.); use = weight > 0
    for c in range(3): np.minimum.at(low, key[use, c], y[use]); np.maximum.at(high, key[use, c], y[use])
    ask = lambda v: total(share * (weight * (share * v[key]).sum(1))[:, None]) + pull * v
    for c in range(10):
        v = mean[:, c].copy(); r = total(share * (weight * y[:, c])[:, None]) + pull * mean[:, c] - ask(v); z = r / diag; d = z.copy(); s = r @ z
        for _ in range(25):
            if s < 1e-12: break
            q = ask(d); g = s / (d @ q); v += g * d; r -= g * q; z = r / diag; s, old = r @ z, s; d = z + s / old * d
        out[:, c] = v
    room = .25 * np.maximum(high - low, 0); out = np.clip(out, np.maximum(low - room, 0), np.minimum(high + room, 4)); out = np.where(high >= low, out, mean)
    out[:, 1:] = np.sqrt(out[:, 1:] / 4)
    return np.round(255 * out).clip(0, 255).astype(np.uint8)

def quick(p, n, height):
    """n x 10: sky, then three bounces, guessed."""
    p, n = p.reshape(-1, 3), n.reshape(-1, 3)
    up = np.clip((p[:, 1] - height) / 4, 0, 1)
    sky = np.clip(.5 + .5 * n[:, 1], 0, 1) * (.62 + .3 * up) + .02
    bounce = .05 + .05 * np.clip(-n[:, 1], 0, 1) + .03 * (1 - up)
    out = np.zeros((len(p), 10))
    out[:, 0] = 255 * np.clip((sky - .08) / .92, 0, 1)
    for k, c in enumerate(((1, .93, .8), (.6, .5, .42), (.25, .3, .36))): out[:, 1 + 3 * k:4 + 3 * k] = 255 * np.sqrt(np.clip(bounce[:, None] * np.array(c) / .25, 0, 1))
    return out

class Light:
    """Collects the points of all meshes in a fixed order, later hands the light out in the same order."""
    def __init__(self, mode):
        self.mode, self.p, self.n, self.leaf, self.at = mode, [], [], [], 0
        if mode not in ('quick', 'collect'):
            with np.load(mode) as d: self.light = d['light'].astype(float)
    def __call__(self, rows, key, share, w, p, n, leaf, ground):
        if self.mode == 'collect': self.p.append(p); self.n.append(n); self.leaf.append(leaf); return np.zeros((rows, 10), np.uint8)
        if self.mode == 'quick': l = quick(p, n, ground)
        else: l = self.light[self.at:self.at + len(p)]; self.at += len(p)
        return fit(rows, key, share, w, l)


# ---------------------------------------------------------------- tiles
def tidy(o, units, low):
    """Welds equal corners, drops flat triangles, numbers vertices in the order of use."""
    q = np.round((o['xyz'].astype(float) - low) * units).astype(np.int64)
    a = np.concatenate([q, oc.octahedron(o['n']).astype(np.int64), o['finish'].astype(np.int64)], 1)
    a = np.ascontiguousarray(a)
    _, first, back = np.unique(a.view([('', a.dtype)] * a.shape[1]).ravel(), return_index=True, return_inverse=True)
    t = back.reshape(-1)[o['tri'].reshape(-1)].reshape(-1, 3); c = q[first][t]
    t = t[(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]) != 0).any(1)].reshape(-1)
    _, seen = np.unique(t, return_index=True); order = t[np.sort(seen)]
    new = np.full(len(first), -1); new[order] = np.arange(len(order)); keep = first[order]
    return dict(xyz=q[keep] / units + low, n=o['n'][keep], finish=o['finish'][keep], tri=new[t].reshape(-1, 3).astype('i4'))

def tile_mesh(pieces, light, cell=CELL):
    """pieces [((i, j), object), ...] in the order they are drawn."""
    x = np.concatenate([o['xyz'] for _, o in pieces]).astype(float)
    low = np.floor(x.min(0) * 4) / 4; units = oc.units_for(float((x.max(0) - low).max()) + .01)
    parts, ranges, at = [], [], 0
    for (i, j), o in pieces:
        o = tidy(o, units, low); parts.append(o); ranges.append((i, j, at, o['tri'].size)); at += o['tri'].size
    o = join(parts)
    while True:
        size, rows, *ask = spots(o, low, units, cell, DENSE if cell < 2 else (DENSE[0] / 8, 12))
        if rows < 65535: break
        cell *= 1.3
    l = light(rows, *ask, float(np.percentile(o['xyz'][:, 1], 2)))
    raw = oc.mesh(o['xyz'], o['n'], o['finish'], l, o['tri'], ranges, size, low, units, STEPS, still=True)
    y = o['xyz'][:, 1]
    return raw, dict(triangles=len(o['tri']), vertices=len(o['xyz']), rows=len(l), low=float(y.min()), high=float(y.max()),
                     box=[float(o['xyz'][:, 0].min()), float(o['xyz'][:, 2].min()), float(o['xyz'][:, 0].max()), float(o['xyz'][:, 2].max())])


def objects(parts, packages, only):
    for name in packages:
        for path in sorted(glob.glob(os.path.join(parts, name, '*.npz'))):
            ident = name + '/' + os.path.basename(path)[:-4]
            if ident.endswith('.part') or only and not any(fnmatch.fnmatch(ident, q) for q in only): continue
            yield ident, path

def look_from(o, places):
    """A place on a road or path to look from, 9 to 30 m away."""
    x = o['xyz']; c = (x.min(0) + x.max(0)) / 2; half = max(x[:, 0].max() - x[:, 0].min(), x[:, 2].max() - x[:, 2].min()) / 2
    q = np.concatenate([np.asarray(l, float) for l in places['roads'] + places['paths']])
    d = np.hypot(q[:, 0] - c[0], q[:, 1] - c[2]); ok = np.flatnonzero(d > half + 5)
    k = ok[np.argmin(d[ok])]
    return '%.0f %.0f %.3f %.2f' % (q[k, 0], q[k, 1], math.atan2(q[k, 0] - c[0], q[k, 1] - c[2]), min(.3, .1 * (x[:, 1].max() - x[:, 1].min()) / max(d[k], 1)))


def write_index(out, index):
    """Lists every file of the folder. Props, woods and ground of public/outer are listed for a trial folder too."""
    index['files'] = {}
    home = os.path.join(ROOT, 'public', 'outer')
    for top in dict.fromkeys((home, out)):
        for folder, _, names in sorted(os.walk(top)):
            for name in sorted(names):
                file = os.path.relpath(os.path.join(folder, name), top).replace(os.sep, '/')
                if file == 'index.json' or name.endswith(('.part', '.tmp')) or top != out and (file.startswith('tiles/') or file == 'walk.bin'): continue
                with open(os.path.join(folder, name), 'rb') as f: data = f.read()
                if name == 'manifest.json': index[file.split('/')[0]] = json.loads(data); continue
                index['files'][file] = [len(data), hashlib.sha1(data).hexdigest()[:8]]
    os.makedirs(out, exist_ok=True); part = os.path.join(out, 'index.json.%d.part' % os.getpid())
    with open(part, 'w', encoding='utf-8', newline='\n') as f: json.dump(index, f, separators=(',', ':'))
    os.replace(part, os.path.join(out, 'index.json'))


def squeeze(out, workers=3):
    """Every tile once more through the thorough Deflate of 7-Zip. What the page unpacks stays the same."""
    import gzip, shutil, subprocess
    from concurrent.futures import ThreadPoolExecutor
    tool = os.environ.get('SEVENZIP') or shutil.which('7z') or next((p for p in (r'C:\Program Files\7-Zip\7z.exe',) if os.path.exists(p)), None)
    if not tool: print('no 7-Zip here, the tiles stay as they are'); return
    def one(path):
        with open(path, 'rb') as f: old = f.read()
        raw = gzip.decompress(old)
        new = subprocess.run([tool, 'a', '-tgzip', '-mx=9', '-mfb=258', '-mpass=5', '-si', '-so', 'x'], input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True).stdout
        if new[3] & 4: raise ValueError('an unexpected gzip head')
        at = 10
        for bit in (8, 16):
            if new[3] & bit: at = new.index(b'\0', at) + 1
        # No name and no time in the head, so that the same tile gives the same file.
        new = b'\x1f\x8b\x08\0\0\0\0\0\x02\xff' + new[at:]
        if gzip.decompress(new) != raw: raise ValueError(path + ' came out changed')
        if len(new) < len(old):
            with open(path + '.part', 'wb') as f: f.write(new)
            os.replace(path + '.part', path)
        return len(old), min(len(new), len(old))
    with ThreadPoolExecutor(workers) as pool: sizes = list(pool.map(one, sorted(glob.glob(os.path.join(out, 'tiles', '*', '*.bin')))))
    print(f'squeezed {len(sizes)} tiles from {sum(s[0] for s in sizes):,} to {sum(s[1] for s in sizes):,} bytes')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--parts', default=os.path.join(OUTER, 'parts')); a.add_argument('--out', default=os.path.join(ROOT, 'public', 'outer'))
    a.add_argument('--only', default=''); a.add_argument('--packages', default=','.join(PACKAGES)); a.add_argument('--light', default='quick'); a.add_argument('--points', default='')
    a.add_argument('--index', action='store_true', help='only list the files of the folder again'); a.add_argument('--tight', action='store_true')
    a = a.parse_args()
    if a.index:
        out = os.path.abspath(a.out); path = os.path.join(out, 'index.json')
        index = dict(version=1, tile=TILE, block=BLOCK, near=[], far=[], outlines=[])
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f: old = json.load(f)
            index.update({k: old[k] for k in ('near', 'far', 'outlines') if k in old})
        if a.tight: squeeze(out)
        write_index(out, index); print(len(index['files']), 'files', sum(v[0] for v in index['files'].values()), 'bytes'); return
    packages, only = a.packages.split(','), [q for q in a.only.split(',') if q]
    light = Light('collect' if a.points else a.light)
    near, far, seen, total = {}, {}, [], {}
    for ident, path in objects(a.parts, packages, only):
        try: n, f = oc.read_object(path)
        except Exception as error: print('left out', ident, error); continue
        for key, o in (('near', n), ('far', f)):
            for doubt in oc.check(o, ident): print(f'{ident} {key}: {doubt}')
        if not len(n['tri']) + len(f['tri']): continue
        seen.append((ident, n if len(n['tri']) else f)); p = ident.split('/')[0]
        s = total.setdefault(p, [0, 0, 0]); s[0] += 1; s[1] += len(n['tri']); s[2] += len(f['tri'])
        for tile, (u, v) in tiles_of(n, f).items():
            if len(u['tri']): near.setdefault(tile, []).append((tile, u))
            if len(v['tri']): far.setdefault((tile[0] * TILE // BLOCK, tile[1] * TILE // BLOCK), []).append((tile, v))
    if not seen: raise SystemExit('nothing to pack in ' + a.parts)
    files, rows = {}, dict(near=[], far=[])
    stats = dict(near=[0, 0, 0, 0], far=[0, 0, 0, 0])
    for kind, bank in (('near', near), ('far', far)):
        for (i, j), pieces in sorted(bank.items(), key=lambda e: (e[0][1], e[0][0])):
            grouped = {}
            for tile, o in pieces: grouped.setdefault(tile, []).append(o)
            raw, info = tile_mesh([(t, join(o)) for t, o in sorted(grouped.items())], light, CELL if kind == 'near' else 2.4)
            if info['triangles'] > 20000 and kind == 'near': print(f'near tile {i} {j}: {info["triangles"]} triangles, more than 20,000')
            files[f'tiles/{kind}/{i}_{j}.bin'] = raw
            rows[kind].append([i, j, info['triangles'], math.floor(info['low']), math.ceil(info['high'])] + [round(v) for v in info['box']])
            for k, v in enumerate((1, info['triangles'], info['vertices'], info['rows'])): stats[kind][k] += v
    if a.points:
        np.savez(a.points, p=np.concatenate(light.p).astype('f4'), n=np.concatenate(light.n).astype('f4'), leaf=np.concatenate(light.leaf).astype('u1'))
        print(f'{sum(map(len, light.p)):,} points in {a.points}'); return
    if light.mode != 'quick' and light.at != len(light.light): raise SystemExit(f'the light has {len(light.light)} points, the meshes need {light.at}. Collect the points again.')

    out = os.path.abspath(a.out); sizes = {}
    for name, raw in files.items(): sizes[name] = oc.save(os.path.join(out, *name.split('/')), raw)
    for path in glob.glob(os.path.join(out, 'tiles', '*', '*.bin')):
        if os.path.relpath(path, out).replace(os.sep, '/') not in files: os.remove(path)

    if a.tight: squeeze(out)
    # Outlines, blocks and ramps.
    outlines, things = [], []
    for name in packages:
        path = os.path.join(a.parts, name, 'solid.json')
        if not os.path.exists(path): continue
        solid = oc.read_solid(path); outlines += solid['outlines']
        for w in solid['walls']: things += [dict(type=2, floor=2, a=q[0], b=q[1], r=min(5.1, w['r']), h=min(10.2, w['h'])) for q in pieces_of(w)]
        for w in solid['ramps']: things += [dict(type=3, floor=2, a=q[0], b=q[1], r=min(5.1, w['r'])) for q in pieces_of(w)]
    extra = {}
    walk = os.path.join(out, 'walk.bin')
    if things: extra['walk.bin'] = oc.write_walk(walk, things)
    elif os.path.exists(walk): os.remove(walk)

    index = dict(version=1, tile=TILE, block=BLOCK, near=[v for r in rows['near'] for v in r], far=[v for r in rows['far'] for v in r], files={}, outlines=[])
    for ring in outlines:
        q = np.round(np.asarray(ring, float) * 100).astype(int)
        if len(q) > 1 and (q[0] == q[-1]).all(): q = q[:-1]
        if len(q) > 2: index['outlines'].append(np.r_[q[0], (q[1:] - q[:-1]).reshape(-1)].tolist())
    write_index(out, index)

    for name, (c, n, f) in total.items(): print(f'{name}: {c} objects, {n:,} near and {f:,} far triangles')
    for kind in ('near', 'far'):
        s = stats[kind]; print(f'{kind}: {s[0]} files, {s[1]:,} triangles, {s[2]:,} vertices, {s[3]:,} light rows, {sum(v for k, v in sizes.items() if "/" + kind in k):,} bytes')
    print(f'{len(index["outlines"])} outlines, {len(things)} blocks and ramps, index.json {os.path.getsize(os.path.join(out, "index.json")):,} bytes, everything {sum(v[0] for v in index["files"].values()):,} bytes')
    if len(seen) <= 12:
        with open(os.path.join(ROOT, 'public', 'places.json'), encoding='utf-8') as f: places = json.load(f)
        print('look from:', ' '.join(f"'{ident.split('/')[1]}|{look_from(o, places)}'" for ident, o in seen))

def pieces_of(w):
    """Lines longer than 60 m in pieces, so that they fit the walking rows."""
    p, q = np.asarray(w['a'], float), np.asarray(w['b'], float); k = max(1, math.ceil(math.hypot(q[0] - p[0], q[2] - p[2]) / 60))
    return [(tuple(p + (q - p) * i / k), tuple(p + (q - p) * (i + 1) / k)) for i in range(k)]


if __name__ == '__main__': main()
