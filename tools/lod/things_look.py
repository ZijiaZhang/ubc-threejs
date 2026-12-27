"""Pictures and numbers of street objects near and far, without a browser.

    python tools/lod/things_look.py <public> <inventory> <out> <pictures> "GARD | Entrance planting" ...
    python tools/lod/things_look.py <public> <inventory> <out> <pictures> --all            every object of the table
    python tools/lod/things_look.py <public> <inventory> <out> <pictures> --squares        the campus in squares of 96 m

out: what things.py wrote. One picture per object or square: all layers, the large pieces alone, the large pieces
with the stand-ins, from the side where most is lost, as a phone sees it from --dist metres (110). numbers.json has
for both the share of the visible area that differs clearly (off), that is missing (gone), or that is too much
(extra), the mean of four sides, and off as a computer sees it at 300 m (pc). An object is seen alone, before the sky; a square stands on its ground."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
from things_site import HERE, linear
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, str(HERE))
import things
import site25
import codec

SKY = np.array([169, 192, 216.])
SUN = np.array([.45, .75, .5])/np.linalg.norm([.45, .75, .5])
SIDES = .6, 2.17, 3.74, 5.31
GROUND = np.full((256, 3), .2)
for kinds, c in (((0, 2, 3, 4, 5, 7, 8, 255), (.10, .14, .045)), ((1, 6), (.07, .045, .03)), ((9,), (.3, .27, .22)), ((10,), (.25, .22, .17)),
                 ((11, 13, 14, 15, 21, 22, 23), (.1, .1, .105)), ((12, 17), (.17, .13, .1)), ((16,), (.28, .27, .25))):
    GROUND[list(kinds)] = c


class Scene:
    def __init__(self, tri, ink, normal):
        self.rays, self.ink, self.normal = site25.Rays(tri), linear(ink[:, :3]), normal/127.
        self.glass = ink[:, 3] == 1

    def seen(self, eye, axes, rect, w, h):
        """picture (h,w,4) of the scene: colour 0..255 and cover 0..1"""
        x, y, z = axes
        u, v = np.meshgrid(rect[0]+(np.arange(2*w)+.5)/(2*w)*(rect[2]-rect[0]), rect[3]-(np.arange(2*h)+.5)/(2*h)*(rect[3]-rect[1]))
        d = (u[..., None]*x+v[..., None]*y-z).reshape(-1, 3)
        d /= np.linalg.norm(d, axis=1)[:, None]
        o = np.broadcast_to((eye-self.rays.o).astype('f4'), d.shape)
        i = self.rays.scene.run(np.ascontiguousarray(o), d.astype('f4'), query='INTERSECT') if len(self.rays.t) else np.full(len(d), -1)
        hit = np.flatnonzero(i >= 0)
        k = i[hit]
        a, b, c = (self.rays.t[k, j] for j in range(3))
        n = np.cross(b-a, c-a)
        s = ((a-eye)*n).sum(1)/np.where(np.abs((d[hit]*n).sum(1)) < 1e-12, 1e-12, (d[hit]*n).sum(1))
        p = eye+d[hit]*s[:, None]
        nn = np.maximum((n*n).sum(1), 1e-20)
        w1 = np.clip((np.cross(p-a, c-a)*n).sum(1)/nn, 0, 1)
        w2 = np.clip((np.cross(b-a, p-a)*n).sum(1)/nn, 0, 1)
        q = self.normal[k]
        N = q[:, 0]*(1-w1-w2)[:, None]+q[:, 1]*w1[:, None]+q[:, 2]*w2[:, None]
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]
        light = np.array([.42, .47, .55])*(.65+.35*N[:, 1:2])+np.array([1.25, 1.15, 1.])*np.maximum(N@SUN, 0)[:, None]
        col = self.ink[k]*light
        glass = self.glass[k]
        if glass.any():
            col[glass] = col[glass]*.5+np.array([.16, .19, .23])*.5
        col = np.clip(col/(col+.6)*1.35, 0, 1)**(1/2.2)*255
        out = np.zeros((len(d), 4))
        out[hit, :3], out[hit, 3] = col, 1
        out = out.reshape(h, 2, w, 2, 4).mean((1, 3))
        out[..., :3] /= np.maximum(out[..., 3:], 1e-9)
        return out


def differ(A, B):
    a, b = A[..., 3] > .5, B[..., 3] > .5
    cover = max((a | b).sum(), 1)
    f = lambda P: ndimage.uniform_filter(P[..., :3]*P[..., 3:]+SKY*(1-P[..., 3:]), (3, 3, 1))
    d = np.abs(f(A)-f(B)).sum(2) > 60
    return [((a & ~b) | (b & ~a) | (a & b & d)).sum()/cover, (a & ~b).sum()/cover, (b & ~a).sum()/cover]


def compare(name, near, before, after, box, pictures, dist, eye=1.7, sides=SIDES, pixel=.0011, pc=True):
    """near, before, after: (triangles, ink, normals) in metres; box: low and high corner. pixel: its angle, that of
    a phone held upright"""
    lo, hi = box
    mid, size = (lo+hi)/2, hi-lo
    scenes = [Scene(*s) for s in (near, before, after)]
    rows, best = [], None
    corners = np.stack(np.meshgrid(*zip(lo, hi)), -1).reshape(-1, 3)

    def shot(side, far, pixel):
        dx, dz = np.sin(side), np.cos(side)
        t = min(abs(size[0]/2/dx), abs(size[2]/2/dz))
        e = np.array([mid[0]+dx*(t+far), lo[1]+eye, mid[2]+dz*(t+far)])
        z = e-np.array([mid[0], e[1], mid[2]])
        z /= np.linalg.norm(z)
        x, y = np.cross([0, 1, 0], z), np.array([0, 1., 0])
        d = corners-e
        u, v = d@x/-(d@z), d@y/-(d@z)
        # The part of the picture that the thing fills, no wider than 1100 points
        rect = u.min()-3*pixel, v.min()-3*pixel, u.max()+3*pixel, v.max()+3*pixel
        w, h = (int(np.clip((rect[k+2]-rect[k])/pixel, 8, 1100)) for k in (0, 1))
        return [s.seen(e, (x, y, z), rect, w, h) for s in scenes]
    for side in sides:
        got = shot(side, dist, pixel)
        row = differ(got[0], got[1])+differ(got[0], got[2])
        if pc:
            g = shot(side, 300, .0006)
            row += [differ(g[0], g[1])[0], differ(g[0], g[2])[0]]
        rows.append(row)
        if best is None or row[0] > best[0]:
            best = row[0], got
    m = np.mean(rows, 0)
    out = dict(off=[m[0], m[3]], gone=[m[1], m[4]], extra=[m[2], m[5]], pc=[m[6], m[7]] if pc else None)
    if pictures:
        g = best[1]
        on = np.argwhere(np.maximum(g[0][..., 3], g[2][..., 3]) > .3)
        y0, x0 = on.min(0) if len(on) else (0, 0)
        y1, x1 = on.max(0)+1 if len(on) else (3, 4)
        w = max(x1-x0, (y1-y0)*4, 60)*1.04
        q = []
        for p in g:
            img = Image.fromarray(np.uint8(np.clip(p[..., :3]*p[..., 3:]+SKY*(1-p[..., 3:]), 0, 255)))
            cx, cy = (x0+x1)/2, (y0+y1)/2
            wide = Image.new('RGB', (int(w), int(w/4)), tuple(int(v) for v in SKY))
            wide.paste(img, (int(w/2-cx), int(w/8-cy)))
            q.append(wide.resize((480, 120), Image.LANCZOS))
        im = Image.new('RGB', (480*3+8, 120), 'white')
        for k, p in enumerate(q):
            im.paste(p, (k*484, 0))
        im.save(Path(pictures)/f'{name}.jpg', quality=88)
    return {k: v and [round(float(x), 4) for x in v] for k, v in out.items()}


_a = None


def start(args):
    global _a
    objects = things.open_objects(args[:3])
    height = things.ground(objects)
    _a = objects, height, args


def of_object(name):
    objects, height, args = _a
    table = args[5]
    t, c, n, layer, piece = objects.object(name)
    top = np.full(objects.pieces, -1e9)
    np.maximum.at(top, piece, t[:, :, 1].max(1))
    m = t.mean(1)
    keep = top[piece] > height(m[:, 0], m[:, 2])-.6
    t, c, n, layer = t[keep], c[keep], n[keep], layer[keep]
    big = layer == 0
    parts = [things.rounded(V, C, N, table[name]['as'])+(F, k) for _, V, F, C, N, k in things.stand_in(objects, name, table[name], height)] if name in table else []
    more = [(V[F], np.c_[C[F[:, 0]], np.full(len(F), k, 'u1')], N[F]) for V, C, N, F, k in parts]
    after = tuple(np.concatenate([q[big]]+[r[i] for r in more]) for i, q in enumerate((t, c, n)))
    lo, hi = t.min((0, 1)), t.max((0, 1))
    k = objects.number[name]
    got = compare(k, (t, c, n), (t[big], c[big], n[big]), after, (lo, hi), args[3], args[4])
    return dict(name=name, number=k, triangles=[int((layer == q).sum()) for q in range(3)], far=sum(len(r[0]) for r in more), lost=round(float(things.shapes.areas(t[~big])[1].sum())), size=[round(float(v), 1) for v in hi-lo], at=[round(float(v)) for v in (lo+hi)/2], **got)


def of_square(job):
    (i, j), files, far = job
    objects, height, args = _a
    P = [[], [], []]
    for tier, k in files:
        xyz, rgba, ns, index, _, _ = objects.tile(k)
        P[tier].append((xyz[index], rgba[index[:, 0]], ns[index]))
    more = []
    for f in far:
        t = codec.Tile(gzip.decompress(Path(f).read_bytes()))
        more.append((t.xyz[t.index], t.rgba[t.index[:, 0]], t.ns[t.index]))
    floor = []
    if args[6] is not None:
        a, b = np.searchsorted(args[6]['key'], [(i+200)*1000+j+200, (i+200)*1000+j+201])
        t = np.fromfile(args[6]['path'], '<f4', (b-a)*9, offset=int(a)*36).reshape(-1, 3, 3).astype('f8')
        n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        n *= np.where(n[:, 1:2] < 0, -127, 127)/np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        if len(t):
            floor = [(t, np.c_[things.swatch(GROUND[args[6]['kind'][a:b]]), np.zeros(len(t), 'u1')], np.repeat(n[:, None], 3, 1))]
    put = lambda q: tuple(np.concatenate([r[k] for r in q]) for k in range(3))
    y = np.median(floor[0][0][..., 1]) if floor else min(r[0][..., 1].min() for q in P for r in q)
    box = np.array([i*96, y, j*96.]), np.array([i*96+96, y+12, j*96+96.])
    got = compare(f'{i}_{j}', put(floor+P[0]+P[1]+P[2]), put(floor+P[0]) if floor+P[0] else put(P[1]+P[2]), put(floor+P[0]+more) if floor+P[0]+more else put(P[1]+P[2]), box, args[3], 62, 8, (.6, 3.74), .0016, False)
    return dict(name=f'{i}_{j}', triangles=[sum(len(r[0]) for r in q) for q in P], far=sum(len(r[0]) for r in more), **got)


def floor_of(objects):
    """the ground as shown, sorted by square once, so that every worker reads only its own"""
    flat, about = objects.work/'ground-sorted.f4', objects.work/'ground-sorted.npz'
    if not flat.exists():
        site, area = site25.Site(*objects.layers), site25.Area()
        area.on[:] = True
        T, kind = site25.in_ground(site, area)
        laid = site25.laid_again(site).astype('f4')
        T, kind = np.concatenate([T, laid]), np.r_[kind, np.full(len(laid), 255, 'u1')]
        q = np.floor(T[:, :, [0, 2]].mean(1)/96).astype(int)+200
        key = q[:, 0]*1000+q[:, 1]
        o = np.argsort(key, kind='stable')
        np.savez(about, key=key[o], kind=kind[o])
        T[o].astype('<f4').tofile(flat)
    z = np.load(about)
    return dict(path=str(flat), key=z['key'], kind=z['kind'])


def main():
    p = argparse.ArgumentParser()
    for k in ('public', 'inventory', 'out', 'pictures'):
        p.add_argument(k)
    p.add_argument('names', nargs='*'), p.add_argument('--all', action='store_true'), p.add_argument('--squares', action='store_true')
    p.add_argument('--least', type=int, default=0, help='squares: leave out those with fewer fine triangles'), p.add_argument('--dist', type=float, default=110), p.add_argument('--work', default=None), p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--table', default=str(HERE/'things.json'))
    a = p.parse_args()
    Path(a.pictures).mkdir(parents=True, exist_ok=True)
    began, table = time.time(), json.loads(Path(a.table).read_text(encoding='utf8'))['objects']
    work = a.work or a.out+'-work'
    args = [a.public, a.inventory, work, a.pictures, a.dist, table, None]
    objects = things.open_objects(args[:3])
    things.ground(objects)
    if a.squares:
        rect = {f'{r[0]}_{r[1]}_{r[2]}': r[3:7] for r in json.loads(objects.file('props/index.json').read_text())}
        at = lambda r: (int((r[0]+r[2])//192), int((r[1]+r[3])//192))
        files, far = {}, {}
        for k, f in enumerate(objects.files):
            b = f['path'].split('/')[-1][:-4].split('_')[:3]
            files.setdefault(at(rect['_'.join(b)]), []).append((int(b[0]), k))
        for r in json.loads(Path(a.out, 'props/index.json').read_text()):
            if r[0] == 0 and 980 <= r[1] < 990:
                far.setdefault(at(r[3:7]), []).append(str(Path(a.out)/f'props/0_{r[1]}_{r[2]}.bin'))
        args[6] = floor_of(objects)
        jobs, do = [(k, v, far.get(k, [])) for k, v in sorted(files.items()) if sum(objects.files[k]['corners'] for t, k in v if t) > 2*a.least and (not a.names or f'{k[0]}_{k[1]}' in a.names)], of_square
    else:
        jobs, do = list(table) if a.all else a.names, of_object
    with ProcessPoolExecutor(min(a.jobs, len(jobs)), initializer=start, initargs=(args,)) as pool:
        rows = list(pool.map(do, jobs))
    Path(a.pictures, 'numbers.json').write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding='utf8')
    for r in rows[:40]:
        print(r['name'], 'triangles', r['triangles'], '->', r['far'], *(['lost', r['lost'], 'm2'] if 'lost' in r else []), 'off', r['off'], 'gone', r['gone'], 'extra', r['extra'], 'pc', r['pc'])
    print(len(rows), 'in', round(time.time()-began), 's')


if __name__ == '__main__':
    main()
