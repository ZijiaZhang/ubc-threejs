"""Light of two bakes where a mesh did not change: read at the middle of the same triangles.

    python -B bake15_compare.py --site <checkout> --new <job> [--step .15] --old <job of the 5 cm bake>
"""
import argparse
import json
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from bake15_scene import modules

KEYS = 'sky', 'sun', 'gold', 'night'


def atlas(job, base, page, entry, key):
    k = KEYS.index(key)
    data = b''.join((job/'out'/str(base)/f'{page}-{key}-{i}.bin').read_bytes() for i in range(entry[7+k]))
    return np.asarray(Image.open(BytesIO(data)).convert('RGB')).astype('f4')/255


def read(job, base, uv):
    """Ten channels at texel coordinates, linear light. Nothing where there is no page"""
    done = json.loads((job/'out'/str(base)/'done.json').read_bytes())
    out = np.full((len(uv), 10), np.nan)
    at = np.floor(uv/640).astype(int)
    number = at[:, 0]+16*at[:, 1]
    for entry in done[3]:
        ids = np.flatnonzero(number == entry[0])
        if not len(ids):
            continue
        q = uv[ids]-640*at[ids]+.5
        i = np.clip(np.floor(q).astype(int), 0, 640)
        f = q-i
        for c, key in enumerate(KEYS):
            im = atlas(job, base, entry[0], entry, key)
            v = sum(im[i[:, 1]+b, i[:, 0]+a]*((f[:, 0] if a else 1-f[:, 0])*(f[:, 1] if b else 1-f[:, 1]))[:, None] for a in (0, 1) for b in (0, 1))
            if c:
                out[ids, 3*c-2:3*c+1] = v*v
            else:
                out[ids, 0] = v[:, 0]
    return out, sum(json.loads((job/'state'/str(base)/f'{e[0]}.json').read_bytes())['samples'] for e in done[3])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--site', type=Path, required=True)
    p.add_argument('--new', type=Path, required=True)
    p.add_argument('--old', type=Path, required=True)
    p.add_argument('--step', type=float, default=.15)
    a = p.parse_args()
    meshes = modules(a.site)
    from atlas_charts import unwrap_batch
    from atlas_layout import place
    from bake15_bake import narrow, queue
    old = {r['id']: b for b, r in json.loads((a.old/'queue.json').read_bytes())}
    total, points = [], np.zeros(2)
    for base, row in queue(meshes):
        name = row['id']+'.bin'
        if not (a.new/'out'/str(base)/'done.json').exists() or row['id'] not in old or \
                (a.old/'snapshot/public'/name).read_bytes() != (meshes.PUBLIC/name).read_bytes():
            continue
        xyz, faces, mask = meshes.read_mesh(row)
        got = []
        for job, number, step in ((a.old, old[row['id']], .05), (a.new, base, a.step)):
            c = unwrap_batch(xyz, faces, mask, step)
            c = c if job is a.old else narrow(c)
            v, n = read(job, number, place(c)[c.faces].mean(1))
            order = np.argsort(c.face_ids)
            got.append((v[order], n, c.face_ids[order]))
        t = xyz[faces[got[0][2]]].astype('f8')
        n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        w = np.linalg.norm(n, axis=1)/2
        x, y = got[0][0], got[1][0]
        ok = np.isfinite(x).all(1) & np.isfinite(y).all(1)
        total.append((w[ok], x[ok], y[ok]))
        points += got[0][1], got[1][1]
        m = [np.average(q[ok], axis=0, weights=w[ok]) for q in (x, y)]
        print(f"{row['id']:34}", f'points {got[0][1]:>10,} -> {got[1][1]:>9,}', 'new/old sky, day, evening, night',
              np.round([m[1][0]/m[0][0]]+[m[1][s].sum()/m[0][s].sum() for s in (slice(1, 4), slice(4, 7), slice(7, 10))], 3), flush=True)
    if total:
        w, x, y = (np.concatenate(q) for q in zip(*total))
        print('All', len(total), 'meshes, points', points, round(points[1]/points[0], 3))
        print('old ', np.round(np.average(x, axis=0, weights=w), 4))
        print('new ', np.round(np.average(y, axis=0, weights=w), 4))
        print('ratio', np.round(np.average(y, axis=0, weights=w)/np.average(x, axis=0, weights=w), 3))
        print('median of the difference', np.round(np.median(np.abs(y-x), axis=0), 4))


if __name__ == '__main__':
    main()
