"""Do the new houses, hedges and walls leave every road and path free, and no garden shut?

    D:/UBC/ubc-web-source/.venv/Scripts/python.exe tools/outer/load/solid_test.py [--parts S/outer/parts] [--packages homes,village,edges] [--png <picture>]

1. Every road and path line of places.json (roads also 1.6 m to both sides) is followed in steps of .25 m. A new outline or
   block that a walker with a radius of .26 m would touch there is named.
2. On a grid of .25 m everything a walker can reach from a road or path is filled. Free places of more than 1 m2 that are not
   reached are traps: whoever lands there with a click on the map cannot leave. Blocks lower than .36 m do not count.
Heights come from S/outer/a/height.npz. It ends with 1 if something is wrong.
"""
import argparse, json, math, os, sys
import numpy as np
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import outer_codec as oc
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUTER = os.path.dirname(ROOT)
CELL, RADIUS = .25, .26

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('--parts', default=os.path.join(OUTER, 'parts')); a.add_argument('--packages', default='homes,village,edges,ground'); a.add_argument('--png', default=''); a = a.parse_args()
with open(os.path.join(ROOT, 'public', 'places.json'), encoding='utf-8') as f: places = json.load(f)
rings, blocks, ramps = [], [], []
for name in a.packages.split(','):
    path = os.path.join(a.parts, name, 'solid.json')
    if not os.path.exists(path): continue
    s = oc.read_solid(path)
    rings += [(f'{name} outline {k}', np.asarray(r, float)) for k, r in enumerate(s['outlines'])]
    blocks += [(f'{name} wall {k}', w) for k, w in enumerate(s['walls'])]; ramps += [(f'{name} ramp {k}', w) for k, w in enumerate(s['ramps'])]
if not rings and not blocks: raise SystemExit('no outlines and no walls yet')
every = np.concatenate([r for _, r in rings]+[np.float64([w['a'], w['b']])[:, [0, 2]] for _, w in blocks])
x0, z0 = np.floor(every.min(0))-40; x1, z1 = np.ceil(every.max(0))+40; W, H = int((x1-x0)/CELL), int((z1-z0)/CELL)
d = np.load(os.path.join(OUTER, 'a', 'height.npz')); hh, hx, hz = d['h'], float(d['x0']), float(d['z0'])
def ground(x, z):
    i = np.clip(np.round(np.asarray(x)-hx).astype(int), 0, hh.shape[1]-1); j = np.clip(np.round(np.asarray(z)-hz).astype(int), 0, hh.shape[0]-1); return hh[j, i]

shut = np.zeros((H, W), np.int32)       # 0 free, else number of the thing
names = [''] + [n for n, _ in rings] + [n for n, _ in blocks]
def window(p, r):
    i0, j0 = np.floor((p.min(0)-r-(x0, z0))/CELL).astype(int); i1, j1 = np.ceil((p.max(0)+r-(x0, z0))/CELL).astype(int)
    i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, W-1), min(j1, H-1)
    x, z = np.meshgrid(x0+(np.arange(i0, i1+1)+.5)*CELL, z0+(np.arange(j0, j1+1)+.5)*CELL); return (slice(j0, j1+1), slice(i0, i1+1)), x, z
def near(x, z, p, q):
    v = q-p; t = np.clip(((x-p[0])*v[0]+(z-p[1])*v[1])/max((v*v).sum(), 1e-9), 0, 1); return np.hypot(x-p[0]-t*v[0], z-p[1]-t*v[1])
for k, (_, r) in enumerate(rings):
    w, x, z = window(r, RADIUS+.02); hit = np.zeros(x.shape, bool); close = np.full(x.shape, 9.)
    for p, q in zip(r, np.roll(r, -1, 0)):
        if p[1] != q[1]: hit ^= ((p[1] > z) != (q[1] > z)) & (x < p[0]+(z-p[1])*(q[0]-p[0])/(q[1]-p[1]))
        close = np.minimum(close, near(x, z, p, q))
    s = shut[w]; s[(hit | (close < RADIUS)) & (s == 0)] = k+1
low = 0
for k, (_, b) in enumerate(blocks):
    p, q = np.float64(b['a']), np.float64(b['b']); w, x, z = window(np.stack([p, q])[:, [0, 2]], b['r']+RADIUS)
    v = q-p; n2 = v[0]**2+v[2]**2; t = ((x-p[0])*v[0]+(z-p[2])*v[2])/max(n2, 1e-9); u = np.clip(t, 0, 1); y = p[1]+u*v[1]
    past = np.maximum(0, np.maximum(-t, t-1))*math.sqrt(n2) if n2 > 1e-6 else np.hypot(x-p[0], z-p[2]); off = np.abs((x-p[0])*v[2]-(z-p[2])*v[0])/math.sqrt(n2) if n2 > 1e-6 else 0*x
    g = ground(x, z); hit = (np.hypot(np.maximum(0, off-b['r']), past) < RADIUS) & (y+b['h'] > g+.36) & (y < g+1.72)
    low += not hit.any(); s = shut[w]; s[hit & (s == 0)] = len(rings)+k+1
print(f'{len(rings)} outlines, {len(blocks)} blocks ({low} of them stop nobody), {len(ramps)} ramps; {W*CELL:.0f} x {H*CELL:.0f} m from {x0:.0f} {z0:.0f}')

bad = 0; seeds = np.zeros((H, W), bool)
for kind, lines, sides in (('road', places['roads'], (0, -1.6, 1.6)), ('path', places['paths'], (0,))):
    length, stops, found = 0, 0, {}
    for number, line in enumerate(lines):
        for (ax, az), (bx, bz) in zip(line, line[1:]):
            if min(ax, bx) > x1 or max(ax, bx) < x0 or min(az, bz) > z1 or max(az, bz) < z0: continue
            l = math.hypot(bx-ax, bz-az); n = max(1, int(l/CELL)); t = np.arange(n)/n
            for side in sides:
                x = ax+(bx-ax)*t-(bz-az)/max(l, 1e-6)*side; z = az+(bz-az)*t+(bx-ax)/max(l, 1e-6)*side
                i, j = ((x-x0)/CELL).astype(int), ((z-z0)/CELL).astype(int); ok = (i >= 0) & (j >= 0) & (i < W) & (j < H); i, j = i[ok], j[ok]
                c = shut[j, i]; seeds[j[c == 0], i[c == 0]] = True
                if side == 0: length += len(i)*CELL
                for thing in np.unique(c[c > 0]):
                    k = np.flatnonzero(c == thing); found.setdefault((number, int(thing)), []).append((side, len(k)*CELL, x[ok][k[0]], z[ok][k[0]]))
    for (number, thing), rows in sorted(found.items()):
        side, size, x, z = max(rows, key=lambda r: (r[0] == 0, r[1])); bad += 1
        print(f'STOP {kind} {number} at {x:.1f} {z:.1f}: {names[thing]} for {size:.1f} m'+('' if side == 0 else ' beside the middle'))
    print(f'{kind}s: {length/1000:.1f} km followed, {len(found)} stops')

# Page buildings are closed too, but not our fault.
from PIL import Image, ImageDraw
im = Image.new('L', (W, H)); draw = ImageDraw.Draw(im)
for b in places['buildings']:
    for ring in b['polygons'][:1]:
        q = [((x-x0)/CELL, (z-z0)/CELL) for x, z in ring]
        if any(0 <= u < W and 0 <= v < H for u, v in q): draw.polygon(q, fill=1)
old = np.asarray(im) > 0
free = (shut == 0) & ~old; label, count = nd.label(free)
good = np.zeros(count+1, bool); good[np.unique(label[seeds & free])] = True
edge = np.concatenate([label[0], label[-1], label[:, 0], label[:, -1]]); good[np.unique(edge)] = True; good[0] = True
size = np.bincount(label.ravel(), minlength=count+1)*CELL*CELL; traps = [k for k in range(1, count+1) if not good[k] and size[k] > 1]
box = nd.find_objects(label)
shown = 0
for k in sorted(traps, key=lambda k: -size[k]):
    m = label[box[k-1]] == k; j, i = np.argwhere(m)[m.sum()//2]; around = nd.binary_dilation(np.pad(m, 3), iterations=3)
    w = tuple(slice(max(0, s.start-3), s.stop+3) for s in box[k-1]); part = shut[w]; ring = around[:part.shape[0], :part.shape[1]] if box[k-1][0].start >= 3 and box[k-1][1].start >= 3 else np.ones(part.shape, bool)
    who = [names[t] for t in np.unique(part[ring & (part > 0)])][:6]
    if not who: continue        # a court of the page's own
    shown += 1
    print(f'TRAP {size[k]:.0f} m2 at {x0+(box[k-1][1].start+i+.5)*CELL:.1f} {z0+(box[k-1][0].start+j+.5)*CELL:.1f} between {", ".join(who)}')
print(f'{shown} traps')
if a.png:
    rgb = np.full((H, W, 3), (232, 236, 226), 'u1'); rgb[old] = (120, 120, 130); rgb[(shut > 0) & (shut <= len(rings))] = (96, 120, 150); rgb[shut > len(rings)] = (50, 100, 50); rgb[seeds] = (250, 190, 90)
    for k in traps: w = box[k-1]; rgb[w][label[w] == k] = (230, 30, 30)
    Image.fromarray(rgb).resize((W//2, H//2), Image.NEAREST).save(a.png)
sys.exit(1 if bad or shown else 0)
