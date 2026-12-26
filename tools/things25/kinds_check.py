"""Makes every new thing of list.json once and says what comes out: triangles, faults, bytes.

    python tools/things25/kinds_check.py [work folder]

With a work folder the things are also laid out on a wavy ground, in cells of 256 m, and written there
for `node tools/ground25/steps/world.mjs size <public> <work folder>`, which tells the packed bytes."""
import collections
import json
from pathlib import Path
import sys

import numpy as np

import kinds


def made(r, k):
    """the mesh for a row of list.json"""
    angle = r['facing'] if 'facing' in r else kinds.turn(r['kind'], r['angle'])
    path = r.get('path')
    if path:                                                    # one line, or the parts of a line
        path = [kinds.local(q, r['x'], r['z'], angle).tolist() for q in (path if np.ndim(path[0]) > 1 else [path])]
        path = path if len(path) > 1 else path[0]
    posts = kinds.told(r['kind'], r['count'], r['x'], r['z'], angle, r.get('look'))
    return kinds.make(r['cls'], r['kind'], r['length'], r['width'], r['count'], k, posts=posts, path=path, look=r.get('look')), angle


def write(work, cells):
    """per cell and level one mesh, in the arrays that world.mjs reads"""
    tiles = []
    for (u, v), parts in cells.items():
        for tier in range(3):
            P, C, N, I, n = [], [], [], [], 0
            for q in parts:
                f = q['indices'][q['levels'] == tier]
                if not len(f):
                    continue
                use, i = np.unique(f, return_inverse=True)
                P.append(q['vertices'][use]), C.append(q['colours'][use]), N.append(q['normals'][use]), I.append(i.reshape(-1, 3)+n)
                n += len(use)
            if n:
                name, p, i = f'{tier}_{u}_{v}', np.concatenate(P), np.concatenate(I)
                p.astype('<f4').tofile(work/f'{name}.p.f32'), np.concatenate(C).astype('u1').tofile(work/f'{name}.c.u8')
                np.concatenate(N).astype('i1').tofile(work/f'{name}.n.i8'), i.astype('<u4').tofile(work/f'{name}.i.u32')
                lo, hi = p.min(0), p.max(0)
                tiles.append(dict(name=name, key=[tier, u, v], box=[int(np.floor(lo[0])), int(np.floor(lo[2])), int(np.ceil(hi[0])), int(np.ceil(hi[2]))],
                                  span=float(hi[1]-lo[1]), corners=len(p), triangles=len(i)))
    return tiles


def main():
    rows = json.loads((Path(__file__).resolve().parent/'list.json').read_text(encoding='utf8'))['add']
    n, none, fault, cells = collections.defaultdict(lambda: np.zeros(5, int)), collections.Counter(), [], collections.defaultdict(list)
    ground = lambda x, z: 60+4*np.sin(x/90)+3*np.cos(z/70)
    for k, r in enumerate(rows):
        try:
            t, angle = made(r, k)
        except Exception as e:
            fault.append((r['id'], r['cls'], r['kind'][:70], repr(e)))
            continue
        if t is None:
            none[(r['cls'], kinds.why(r['cls'], r['kind']))] += 1
            continue
        p, i = t['vertices'], t['indices']
        g = np.cross(p[i[:, 1]]-p[i[:, 0]], p[i[:, 2]]-p[i[:, 0]])
        size, out = np.ptp(p, axis=0), ((g*t['normals'][i].astype('f8').sum(1)).sum(1) < -1e-9).sum()
        n[r['cls']] += [1, len(i), *np.bincount(t['levels'], minlength=3)]
        say = lambda *a: fault.append((r['id'], r['cls'], r['kind'][:70], r['length'], r['count'], *a))
        if out:
            say(int(out), 'faces inside out')
        if not np.isfinite(p).all() or p[:, 1].min() > .03 or p[:, 1].min() < -.5 or t['height'] < .2:
            say('height from', round(float(p[:, 1].min()), 2), 'to', t['height'])
        if 'path' not in r and r['length'] and abs(size[0]-r['length']) > .35 and r['cls'] in ('bench', 'seat wall', 'planter', 'picnic table', 'bike rack') and r['length'] > 1.2:
            say('size', size.round(2).tolist())
        if 'path' not in r and np.abs((p[:, [0, 2]].min(0)+p[:, [0, 2]].max(0))/2).max() > .5 and r['cls'] not in ('street lamp', 'emergency phone', 'bus stop', 'flagpole', 'seat wall', 'bench'):
            say('not in the middle', ((p[:, [0, 2]].min(0)+p[:, [0, 2]].max(0))/2).round(2).tolist())
        if len(sys.argv) > 1:
            cells[950+int((r['x']+4096)//256), int((r['z']+4096)//256)].append(kinds.place(t, r['x'], r['z'], ground, angle))
    for c, q in sorted(n.items()):
        print(f'{c:28} things {q[0]:4}  triangles {q[1]:7}  far, fittings, fine {q[2]} {q[3]} {q[4]}')
    a = sum(n.values())
    print(f'all {a[0]} things {a[1]} triangles, {a[2]} {a[3]} {a[4]}')
    print('nothing made:', dict(none))
    print(len(fault), 'faults', *fault, sep='\n')
    if cells:
        work = Path(sys.argv[1])
        work.mkdir(parents=True, exist_ok=True)
        (work/'new.json').write_text(json.dumps(dict(tiles=write(work, cells), plants=[p for q in cells.values() for t in q for p in t['plants']])))


if __name__ == '__main__':
    main()
