# Does the film's camera come close to anything? Checked with data, no browser.
#
#   node tools/film-rail-test.mjs --poses > poses.json
#   python tools/film-clearance.py poses.json --inventory <folder> --public <folder>
#   python tools/film-clearance.py --film inside --public <folder> [--inventory <folder>]
#
# --film takes the rail from the film itself (1 or inside; runs the first line).
# --inventory is the folder the terrain survey wrote: map/grid.json, map/target.npy,
#   map/change_wanted.npy, inventory/shells.json, trees.json, lamps.json, things.csv.
# --public is the site's data folder (places.json, trees/mall.json).
#
# For every shot it prints the camera's height over the ground and everything
# that comes closer than the margins below: buildings by outline and top, trees
# by trunk and crown, lamps, and the listed things standing on the ground. A
# crown is taken as an upright cylinder of the crown's radius over the upper
# 70 % of the tree, which is more than the leaves fill. Exit code 1 when the
# camera is inside a building, a trunk, a crown or a lamp, or under the ground.
# A listed thing is known by its box only (the fountain's stone ring is a box
# with the pool in it), so a camera inside one is printed as LOOK and is for a
# person to judge.
#
# A film that goes into houses is measured against the triangles themselves
# (--meshes, on by itself for a film with stops): the ground floors, the museum,
# the shells as they stand open, and the files of the street with what is in
# them: door frames, glass, furniture, stairs, lamps. For each stretch of the
# rail that is closer to something than --near metres it says how close, to what
# and when, and THROUGH where the camera passes a triangle. Exit code 1 for
# those and for anything closer than --hit. Below 0.12 m a face is cut open by
# the picture itself. Trees are not in these files: --inventory has them, and
# without it they, the lamps and the ground are not looked at.
import argparse, csv, gzip, json, math, os, subprocess, sys
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')
args = argparse.ArgumentParser()
args.add_argument('poses', nargs='?')
args.add_argument('--film', help='the film by its word in the address, in place of a file of poses')
args.add_argument('--inventory')
args.add_argument('--public', required=True)
args.add_argument('--margin', type=float, default=1.5, help='metres of air wanted around the camera')
args.add_argument('--meshes', action='store_true', help='measure against triangles also where a film has no houses')
args.add_argument('--near', type=float, default=.45, help='metres to a triangle from which it is listed')
args.add_argument('--hit', type=float, default=.2, help='metres to a triangle from which it counts as in the way')
args.add_argument('--from', type=float, default=0, dest='begin', help='second of the take to begin at')
args.add_argument('--to', type=float, default=1e9, dest='end', help='second of the take to end at')
args = args.parse_args()
P = args.public.rstrip('/\\') + '/'
if args.film:
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'film-rail-test.mjs')
    shots = json.loads(subprocess.run(['node', tool, '--film', args.film, '--poses'], check=True, capture_output=True).stdout)
else:
    shots = json.load(open(args.poses))


# ---- triangles -----------------------------------------------------------
def raw(path):
    b = open(path, 'rb').read()
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def packed(record, data, units):
    """A mesh of a ground floor or of the museum (src/beaty.js geometry()): corners and faces."""
    d, n, at = np.frombuffer(data, 'u1'), record['vertices'], 0

    def threes(count):
        nonlocal at
        v = d[at:at + count].astype('i8') | d[at + count:at + 2 * count].astype('i8') << 8 | d[at + 2 * count:at + 3 * count].astype('i1').astype('i8') << 16
        at += 3 * count
        return np.cumsum(v)
    corners = np.stack([threes(n) for _ in range(3)], 1) / units
    at += 3 * n + 2 * n
    if record.get('paged'):
        at += 4 * n
        threes(n)
        threes(n)
    return corners, threes(3 * record['triangles']).reshape(-1, 3)


def streamed(path):
    """A shell or a file of the street: corners and faces."""
    data = raw(path)
    n, count = (int(v) for v in np.frombuffer(data, 'u4', 2))
    d, sign = np.frombuffer(data, 'u1'), lambda a: (a >> 1) ^ -(a & 1)
    corners = np.empty((n, 3))
    for axis in range(3):
        q = [d[8 + 4 * n * axis + k * n:8 + 4 * n * axis + (k + 1) * n].astype('i8') for k in range(4)]
        s = np.cumsum(sign(q[0] | q[1] << 8 | q[2] << 16 | q[3] << 24))
        corners[:, axis] = np.where(s < 0, s + 1, s) / 8192
    at, wide = 8 + 19 * n + n % 4, 2 if n < 65536 else 4
    faces = np.cumsum(sign(sum(d[at + k * count:at + (k + 1) * count].astype('i8') << (8 * k) for k in range(wide))))
    return corners, (faces & 65535 if wide == 2 else faces).reshape(-1, 3)


def solids(box, stops):
    """(name, triangles) of everything whose file reaches into box = x0, z0, x1, z1."""
    codes = {code for stop in stops for code in stop.get('rooms') or ([stop['house']] if stop.get('house') else [])}
    apart = lambda x0, z0, x1, z1: x1 < box[0] or x0 > box[2] or z1 < box[1] or z0 > box[3]
    leaves = {}
    for stop in stops:
        for leaf in stop.get('open') or []:
            leaves.setdefault(leaf.get('tile') or leaf.get('shell'), []).append(leaf['box'])

    def cleared(name, corners, faces):
        t = corners[faces]
        for b in leaves.get(name, []):
            t = t[~((t >= np.array(b[:3])) & (t <= np.array(b[3:]))).all((1, 2))]
        return t
    out = []
    for code in sorted(codes):
        folder = P + ('beaty/' if code == 'BETY' else f'rooms/{code.lower()}/')
        index = json.load(open(folder + 'index.json', encoding='utf-8'))
        for m in index['meshes']:
            corners, faces = packed(m, raw(folder + m['file']), index['units'])
            corners, first = corners + np.array(index['origin']), 0
            for kind, count in m['groups']:
                out.append((f'{code} {m["name"]} {kind}', corners[faces[first // 3:(first + count) // 3]]))
                first += count
    rooms = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../src/rooms.json')))
    for head in json.load(open(P + 'buildings/index.json')):
        (x, _, z), (x0, _, z0, x1, _, z1) = head['origin'], head['bounds']
        if apart(x + x0, z + z0, x + x1, z + z1):
            continue
        corners, faces = streamed(P + f'buildings/{head["uid"]}.bin')
        corners += np.array(head['origin'])
        if head['code'] in codes and rooms.get(head['code']) == head['uid']:
            # The panes and doors that go when the ground floor stands open
            marks = np.frombuffer(raw(P + f'rooms/{head["code"].lower()}/shell.bin'), 'u1')
            if len(marks) == len(faces):
                faces = faces[marks == 0]
            else:
                print(f'   {head["code"]}: the marks of its shell are for another one')
        out.append((f'shell {head["code"]} {head["uid"]}', cleared(head['uid'], corners, faces)))
    cells, files = json.load(open(P + 'props/cells/index.json')), []
    for row in json.load(open(P + 'props/index.json')):
        # 98x are the stand-ins for what is far away.
        if row[0] == 0 and 980 <= row[1] < 990:
            continue
        key = f'{row[0]}_{row[1]}_{row[2]}'
        files += [(f'props/cells/{key}_{i}', cell[:4]) for i, cell in enumerate(cells[key])] if key in cells else [(f'props/{key}', row[3:7])]
    for name, (x0, z0, x1, z1) in files:
        if x1 > x0 and not apart(x0, z0, x1, z1):
            out.append((name, cleared(name, *streamed(P + name + '.bin'))))
    return out


def distance(p, t):
    """From one point to every triangle (n, 3, 3)."""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    ab, ac, n = b - a, c - a, np.cross(b - a, c - a)
    size = np.maximum(np.einsum('ij,ij->i', n, n), 1e-18)
    ap = p - a
    v = np.einsum('ij,ij->i', np.cross(ap, ac), n) / size
    w = np.einsum('ij,ij->i', np.cross(ab, ap), n) / size
    over = (v >= 0) & (w >= 0) & (v + w <= 1)
    best = np.where(over, np.abs(np.einsum('ij,ij->i', ap, n)) / np.sqrt(size), np.inf)
    for q, r in ((a, b), (b, c), (c, a)):
        e = r - q
        s = np.clip(np.einsum('ij,ij->i', p - q, e) / np.maximum(np.einsum('ij,ij->i', e, e), 1e-18), 0, 1)
        best = np.minimum(best, np.linalg.norm(p - q - s[:, None] * e, axis=1))
    return best


def crosses(p, q, t):
    """Which triangles does the way from p to q pass through?"""
    d, e1, e2 = q - p, t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    h = np.cross(d, e2)
    det = np.einsum('ij,ij->i', e1, h)
    safe = np.where(np.abs(det) < 1e-14, 1, det)
    s = p - t[:, 0]
    u = np.einsum('ij,ij->i', s, h) / safe
    k = np.cross(s, e1)
    v, w = k @ d / safe, np.einsum('ij,ij->i', e2, k) / safe
    return (np.abs(det) >= 1e-14) & (u >= 0) & (v >= 0) & (u + v <= 1) & (w >= 0) & (w <= 1)


def through(shot):
    """The rail against triangles: prints what is close, returns how much is in the way."""
    poses = [p for p in shot['poses'] if args.begin <= p['t'] <= args.end]
    way = np.array([[p['x'], p['y'], p['z']] for p in poses])
    reach, found = args.near, {}
    lo, hi = way.min(0) - reach, way.max(0) + reach
    parts = solids((lo[0], lo[2], hi[0], hi[2]), shot.get('stops') or [])
    names, sizes = [name for name, _ in parts], [len(t) for _, t in parts]
    all_, owner = np.concatenate([t for _, t in parts]), np.repeat(np.arange(len(parts)), sizes)
    low, high = all_.min(1), all_.max(1)
    some = ((high > lo) & (low < hi)).all(1)
    all_, owner, low, high = all_[some], owner[some], low[some], high[some]
    bad = 0
    for first in range(0, len(way), 8):
        block = way[first:first + 9]
        mask = ((high > block.min(0) - reach) & (low < block.max(0) + reach)).all(1)
        if not mask.any():
            continue
        t, who = all_[mask], owner[mask]
        for i, p in enumerate(block[:8]):
            at, air = poses[first + i]['t'], distance(p, t)
            for k in np.unique(who[air < reach]):
                near = air[who == k].min()
                rows = found.setdefault(k, [])
                if not rows or at > rows[-1][1] + .5:
                    rows.append([at, at, near, at, False])
                row = rows[-1]
                row[1] = at
                if near < row[2]:
                    row[2:4] = near, at
            if first + i + 1 < len(way):
                for k in np.unique(who[crosses(p, way[first + i + 1], t)]):
                    rows = found.setdefault(k, [])
                    if not rows or at > rows[-1][1] + .5:
                        rows.append([at, at, 0, at, True])
                    rows[-1][2:] = 0, at, True
    print(f'== triangles: {len(all_)} beside the rail, in {len(parts)} parts of files; listed below {reach} m')
    lines = [(row, names[k]) for k, rows in found.items() for row in rows]
    for (begin, end, near, at, hit), name in sorted(lines, key=lambda line: line[0][0]):
        p = poses[min(range(len(poses)), key=lambda i: abs(poses[i]['t'] - at))]
        wrong = hit or near < args.hit
        bad += wrong
        print(f'   {"THROUGH" if hit else "HIT    " if wrong else "       "} {name}: {near:.2f} m at {at:.2f} s, {begin:.2f} to {end:.2f} s, camera ({p["x"]:.2f}, {p["y"]:.2f}, {p["z"]:.2f})')
    if not lines:
        print('   nothing closer')
    return bad


meshes = {name: shot for name, shot in shots.items() if args.meshes or shot.get('stops')}
if not args.inventory:
    if not meshes:
        sys.exit('--inventory is wanted for a film without houses')
    print('without --inventory: trees, lamps and the ground are not looked at')
    bad = sum(through(shot) for shot in meshes.values())
    print('nothing in the way' if not bad else f'{bad} places to look at')
    sys.exit(1 if bad else 0)

# ---- the survey ----------------------------------------------------------
S = args.inventory.rstrip('/\\') + '/'

grid = json.load(open(S + 'map/grid.json'))
cx, cz = grid['corner']
step = grid['step']
rows, cols = grid['shape']
target = np.load(S + 'map/target.npy', mmap_mode='r')
wanted = np.load(S + 'map/change_wanted.npy', mmap_mode='r')


def ground(x, z):
    i, j = int((z - cz) / step), int((x - cx) / step)
    if not (0 <= i < rows and 0 <= j < cols):
        return float('nan')
    return float(target[i, j]) - float(wanted[i, j])


places = json.load(open(P + 'places.json', encoding='utf-8'))
shells = {s['uid']: s for s in json.load(open(S + 'inventory/shells.json'))}
buildings = []
for b in places['buildings']:
    pts = [q for ring in b['polygons'] for q in ring]
    shell = shells.get(b['id'])
    buildings.append(dict(code=b['code'], polys=b['polygons'], y=shell['y'] if shell else None,
                          box=(min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))))
trees = json.load(open(S + 'inventory/trees.json'))
mall = {r[0]: r for r in json.load(open(P + 'trees/mall.json'))}
lamps = json.load(open(S + 'inventory/lamps.json'))
things = []
with open(S + 'inventory/things.csv', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        try:
            things.append(dict(name=r['first_object'], x0=float(r['x0']), z0=float(r['z0']), x1=float(r['x1']), z1=float(r['z1']),
                               y0=float(r['y0']), y1=float(r['y1']), top=float(r['top_over_ground'] or 0)))
        except ValueError:
            pass


def inside(polys, x, z):
    hit = False
    for ring in polys:
        a, b = ring[-1]
        for c, d in ring:
            if (b > z) != (d > z) and x < a + (z - b) * (c - a) / (d - b):
                hit = not hit
            a, b = c, d
    return hit


def edge(polys, x, z):
    best = 1e9
    for ring in polys:
        a, b = ring[-1]
        for c, d in ring:
            vx, vz = c - a, d - b
            t = max(0, min(1, ((x - a) * vx + (z - b) * vz) / ((vx * vx + vz * vz) or 1)))
            best = min(best, math.hypot(x - a - vx * t, z - b - vz * t))
            a, b = c, d
    return best


def tree_size(t):
    if t.get('mall') and t['id'] in mall:
        r = mall[t['id']]
        return r[1], r[2] / 2          # height, crown radius
    m = t['model'] or ''
    if 'fir_tree' in m:
        return 24, 5
    if 'sapling' in m:
        return 6, 2
    if 'jacaranda' in m:
        return 12, 7
    return 8, 4


M = args.margin
bad = 0
for name, shot in shots.items():
    found, heights = {}, []

    def note(key, air, text, hit=False, look=False):
        if key not in found or air < found[key][0]:
            found[key] = (air, text, 'HIT  ' if hit else 'LOOK ' if look else '     ')

    for p in shot['poses']:
        x, y, z, t = p['x'], p['y'], p['z'], p.get('t', 0)
        g = ground(x, z)
        if g == g:
            heights.append((y - g, t))
        for b in buildings:
            x0, z0, x1, z1 = b['box']
            if x < x0 - 2 * M - 3 or x > x1 + 2 * M + 3 or z < z0 - 2 * M - 3 or z > z1 + 2 * M + 3:
                continue
            top = b['y'][1] if b['y'] else 999
            # A house of the film: its triangles say more than its outline.
            if b['code'] in {stop.get('house') or stop.get('outline') for stop in shot.get('stops') or []}:
                continue
            within = inside(b['polys'], x, z)
            d = 0 if within else edge(b['polys'], x, z)
            if within and y < top + M:
                note('building ' + b['code'], y - top, f'OVER THE OUTLINE {y - top:+.1f} m from its top ({top:.1f}) at {t} s', y < top)
            elif d < 2 * M and y < top:
                note('building ' + b['code'], d, f'{d:.1f} m beside it, top {top:.1f}, camera {y:.1f} at {t} s')
        for tree in trees:
            tx, ty, tz = tree['xyz']
            d = math.hypot(tx - x, tz - z)
            if d > 18:
                continue
            h, r = tree_size(tree)
            low = ty + .3 * h
            kind = 'oak' if tree.get('mall') else str(tree['model'])[11:34]
            if d < .6 + M and y < ty + h:
                note(f'trunk {tree["id"]} {kind}', d, f'{d:.1f} m from the trunk at {t} s', d < .6)
            if low - M < y < ty + h + M:
                air = d - r if low < y < ty + h else math.hypot(max(0, d - r), min(abs(y - low), abs(y - ty - h)))
                if air < M:
                    note(f'crown {tree["id"]} {kind}', air, f'{air:+.1f} m from the crown (radius {r:.1f}, from {low - ty:.1f} to {h:.1f} m, camera {y - ty:.1f} m over the root, {d:.1f} m out) at {t} s', air < 0)
        for lamp in lamps:
            lx, ly, lz = lamp['xyz']
            d = math.hypot(lx - x, lz - z)
            if d < M and y < ly + M:
                note(f'lamp {lamp["row"]}', d, f'{d:.1f} m from the lamp, top {ly:.1f}, camera {y:.1f} at {t} s', d < .4 and y < ly)
        for thing in things:
            if thing['top'] < .15 or (thing['x1'] - thing['x0']) * (thing['z1'] - thing['z0']) > 900:
                continue
            reach = 4 * M if thing['top'] > 6 else M / 2
            dx = max(thing['x0'] - x, 0, x - thing['x1'])
            dz = max(thing['z0'] - z, 0, z - thing['z1'])
            d = math.hypot(dx, dz)
            if d < reach and thing['y0'] - reach < y < thing['y1'] + reach:
                note('thing ' + thing['name'][:44], d, f'{d:.1f} m from its box (top {thing["y1"]:.1f}, {thing["top"]:.1f} m over the ground), camera {y:.1f} at {t} s', look=d == 0 and thing['y0'] < y < thing['y1'])
    low = min(heights) if heights else (float('nan'), 0)
    print(f'== {name}: {shot["seconds"]} s, over the ground: start {heights[0][0]:.2f} m, lowest {low[0]:.2f} m at {low[1]} s, end {heights[-1][0]:.2f} m'
          f' · ground at the datum {ground(shot["datum"]["x"], shot["datum"]["z"]):.2f}, written {shot["datum"]["y"]}')
    if low[0] < .4:
        bad += 1
        print('   UNDER OR ON THE GROUND')
    for key, (air, text, mark) in sorted(found.items(), key=lambda item: item[1][0]):
        bad += mark == 'HIT  '
        print('   ' + mark + key + ': ' + text)
for shot in meshes.values():
    bad += through(shot)
print('nothing in the way' if not bad else f'{bad} places to look at')
sys.exit(1 if bad else 0)
