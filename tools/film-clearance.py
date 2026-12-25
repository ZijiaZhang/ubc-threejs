# Does the film's camera come close to anything? Checked with data, no browser.
#
#   node tools/film-rail-test.mjs --poses > poses.json
#   python tools/film-clearance.py poses.json --inventory <folder> --public <folder>
#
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
import argparse, csv, json, math, sys
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')
args = argparse.ArgumentParser()
args.add_argument('poses')
args.add_argument('--inventory', required=True)
args.add_argument('--public', required=True)
args.add_argument('--margin', type=float, default=1.5, help='metres of air wanted around the camera')
args = args.parse_args()
S = args.inventory.rstrip('/\\') + '/'
P = args.public.rstrip('/\\') + '/'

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
for name, shot in json.load(open(args.poses)).items():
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
print('nothing in the way' if not bad else f'{bad} places to look at')
sys.exit(1 if bad else 0)
