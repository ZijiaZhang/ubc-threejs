"""Does what one sees from above have the right light? Looks straight down from a bit over the
ground around some places and compares the baked pages with a direct calculation there.

    <python with warp> -B bake15_check.py --site .. --work <job> --scene .. --near "x,z;x,z" [--radius 20] [--picture out.png]
"""
import argparse
from pathlib import Path

import numpy as np

from bake15_scene import modules, standin


def main():
    p = argparse.ArgumentParser()
    for k in ('site', 'work', 'scene'):
        p.add_argument('--'+k, type=Path, required=True)
    p.add_argument('--near', required=True)
    p.add_argument('--radius', type=float, default=20)
    p.add_argument('--step', type=float, default=.15)
    p.add_argument('--picture', type=Path)
    a = p.parse_args()
    meshes = modules(a.site)
    from atlas_charts import unwrap_batch
    from atlas_layout import place
    from bake15_bake import laid, narrow, queue, relay
    from bake15_compare import read
    from bake15_trace import GpuTracer
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    from PIL import Image
    tracer, sods, tiles = GpuTracer(a.scene), laid(meshes), []
    rows = queue(meshes)
    for spot in a.near.split(';'):
        x0, z0 = map(float, spot.split(','))
        r, tri, own, uv, name = a.radius, [], [], [], []
        for base, row in rows:
            l, t, q, d = row['box'][:4]
            if q < x0-r or l > x0+r or d < z0-r or t > z0+r or not (a.work/'out'/str(base)/'done.json').exists():
                continue
            xyz, faces, mask = meshes.read_mesh(row)
            c = narrow(unwrap_batch(xyz, faces, mask, a.step))
            T = c.xyz[c.faces]
            near = (T[:, :, 0].max(1) > x0-r) & (T[:, :, 0].min(1) < x0+r) & (T[:, :, 2].max(1) > z0-r) & (T[:, :, 2].min(1) < z0+r)
            tri.append(T[near]); uv.append(place(c)[c.faces][near]); own.append(np.full(near.sum(), len(name))); name.append((base, row['id']))
        if not tri:
            print(spot, 'nothing baked here')
            continue
        tri, uv, own = (np.concatenate(q) for q in (tri, uv, own))
        o = np.array([x0, 0, z0])
        scene = EmbreeScene()
        TriangleMesh(scene, np.ascontiguousarray(tri-o, 'f4'))
        g = np.arange(-r, r, .1)+.013
        X, Z = np.meshgrid(g, g)
        # Below roofs and crowns: start 2.2 m above the ground as the page shows it
        ground = np.fromfile(a.work.parent/'ground/shown.f32', '<f4').reshape(-1, 3, 3) if (a.work.parent/'ground/shown.f32').exists() else np.fromfile(a.work/'ground/shown.f32', '<f4').reshape(-1, 3, 3)
        ground = ground[(np.abs(ground[:, 0, 0]-x0) < r+60) & (np.abs(ground[:, 0, 2]-z0) < r+60)]
        low = EmbreeScene()
        TriangleMesh(low, np.ascontiguousarray(ground-o, 'f4'))
        down = np.tile(np.float32([0, -1, 0]), (X.size, 1))
        q = np.column_stack((X.ravel(), np.full(X.size, 220), Z.ravel())).astype('f4')
        q[:, 1] -= low.run(q, down, query='DISTANCE')-2.2
        hit = scene.run(q, down, output=1)
        i = hit['primID']
        ok = (i >= 0) & (hit['tfar'] < 4)
        P = q+down*hit['tfar'][:, None]+o
        n = hit['Ng']/np.maximum(np.linalg.norm(hit['Ng'], axis=1, keepdims=True), 1e-9)
        n = np.where(n[:, 1:2] < 0, -n, n)
        ids = np.flatnonzero(ok)
        A, u, v = tri[i[ids], 0], tri[i[ids], 1]-tri[i[ids], 0], tri[i[ids], 2]-tri[i[ids], 0]
        d = P[ids]-A
        uu, vv, w, du, dv = (np.einsum('ij,ij->i', *k) for k in ((u, u), (v, v), (u, v), (d, u), (d, v)))
        det = np.maximum(uu*vv-w*w, 1e-15)
        s, t = np.clip((vv*du-w*dv)/det, 0, 1), np.clip((uu*dv-w*du)/det, 0, 1)
        U = uv[i[ids]]
        at = U[:, 0]*(1-s-t)[:, None]+U[:, 1]*s[:, None]+U[:, 2]*t[:, None]
        baked = np.full((len(ids), 10), np.nan)
        for k in np.unique(own[i[ids]]):
            m = own[i[ids]] == k
            baked[m] = read(a.work, name[k][0], at[m])[0]
        # Laid lawn is no receiver of its own, the lowered ground below it stands for it
        direct = P[ids].astype('f4')
        side = n[ids].astype('f4')
        for k in np.unique(own[i[ids]]):
            if name[k][1] in sods:
                m = np.flatnonzero(own[i[ids]] == k)
                q, w = direct[m], side[m]
                relay(sods[name[k][1]], q, w)
                direct[m], side[m] = q, w
        up, _ = tracer.seat(direct, side, .06, .01)
        direct[:, 1] += up
        true = tracer.sample(direct, side, 5, 256)
        good = np.isfinite(baked).all(1)
        sky, ref = baked[good, 0], true[good, 0]
        day, dref = baked[good, 1:4].sum(1), true[good, 1:4].sum(1)
        dark = (sky < .5*ref) & (ref > .15)
        light = (sky > 2*ref+.1)
        print(spot, 'points', int(good.sum()), 'mean sky', sky.mean().round(3), 'direct', ref.mean().round(3), '| day', day.mean().round(4), dref.mean().round(4),
              '| too dark', f'{100*dark.mean():.2f} %', 'too light', f'{100*light.mean():.2f} %', flush=True)
        for word, m in (('dark', dark), ('light', light)):
            who = own[i[ids]][good][m]
            for k in np.argsort(-np.bincount(who, minlength=len(name)))[:3]:
                if (who == k).any():
                    print('   ', word, 'in', name[k][1], int((who == k).sum()), 'around', np.round(np.median(P[ids][good][m][who == k], 0), 2))
        im = np.zeros((X.size, 2), 'f4')
        im[ids, 0], im[ids, 1] = np.nan_to_num(baked[:, 0]), true[:, 0]
        im = im.reshape(*X.shape, 2)
        tiles.append(np.hstack((im[..., 0], im[..., 1])))
    if a.picture and tiles:
        Image.fromarray((255*np.clip(np.vstack(tiles), 0, 1)**.7).astype('u1')).save(a.picture)


if __name__ == '__main__':
    main()
