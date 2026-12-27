"""Heights under a visitor before and after, on every object that convert.py changed.

    python footing.py --scene FOLDER --tiles FOLDER[;FOLDER...] --new FOLDER [--log FILE]

Asks for the highest surface that carries a visitor (src/props.js, walkFaces) near the top of the stones,
at points spread over the faces that look up. The new tiles lie in --new, all others in --tiles.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from scene import Scene
from tiles import Site, Tile

STEP = .25      # metres between the points


def setup(tiles, new, scene):
    global OLD, NEW, SCENE, CHANGED
    tiles = tiles.split(';')
    OLD, NEW, SCENE = Site(tiles), Site([new]+tiles), Scene(scene)
    CHANGED = {n for n in OLD.names if (Path(new)/Site.file(n)).is_file()}


def carrying(site, box):
    """Triangles of the tiers 0 and 1 that look up, over a box of x and z."""
    out = []
    for name, b in zip(site.names, site.box):
        if name[0] == '2' or b[0] > box[2]+1 or b[2] < box[0]-1 or b[1] > box[3]+1 or b[3] < box[1]-1:
            continue
        t = site.tile(name)
        kind = t.ink[t.faces[:, 0], 3] & 15
        p = t.pos[t.faces[(kind < 7) | (kind == 11) | (kind == 9)]]/8192.
        if not len(p):
            continue
        n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
        hit = (n[:, 1] > .5*np.linalg.norm(n, axis=1)) & (p[:, :, 0].min(1) < box[2]) & (p[:, :, 0].max(1) > box[0])
        out.append(p[hit & (p[:, :, 2].min(1) < box[3]) & (p[:, :, 2].max(1) > box[1])])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def heights(tri, at, near):
    """Height of the surface nearest to `near` over each point, NaN without one."""
    best = np.full(len(at), np.nan)
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    d = (b[:, 2]-c[:, 2])*(a[:, 0]-c[:, 0])+(c[:, 0]-b[:, 0])*(a[:, 2]-c[:, 2])
    ok = abs(d) > 1e-12
    a, b, c, d = a[ok], b[ok], c[ok], d[ok]
    order = np.argsort(at[:, 0])
    x = at[order, 0]
    lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
    first, last = np.searchsorted(x, lo[:, 0]), np.searchsorted(x, hi[:, 0], 'right')
    n = last-first
    f = np.repeat(np.arange(len(a)), n)
    i = order[np.repeat(first-np.r_[0, np.cumsum(n)[:-1]], n)+np.arange(n.sum())] if n.sum() else np.zeros(0, int)
    z = at[i, 1]
    keep = (z >= lo[f, 2]) & (z <= hi[f, 2])
    f, i = f[keep], i[keep]
    u = ((b[f, 2]-c[f, 2])*(at[i, 0]-c[f, 0])+(c[f, 0]-b[f, 0])*(at[i, 1]-c[f, 2]))/d[f]
    v = ((c[f, 2]-a[f, 2])*(at[i, 0]-c[f, 0])+(a[f, 0]-c[f, 0])*(at[i, 1]-c[f, 2]))/d[f]
    inside = (u >= -1e-9) & (v >= -1e-9) & (u+v <= 1+1e-9)
    f, i, u, v = f[inside], i[inside], u[inside], v[inside]
    y = u*a[f, 1]+v*b[f, 1]+(1-u-v)*c[f, 1]
    y[abs(y-near[i]) > .3] = np.nan
    good = ~np.isnan(y)
    y, i = y[good], i[good]
    best = np.full(len(at), -np.inf)
    np.maximum.at(best, i, y)
    return np.where(np.isfinite(best), best, np.nan)


def one(name):
    at, corners, faces = SCENE.at[name]
    xyz = np.frombuffer(SCENE.raw[at:at+12*corners].tobytes(), '<f4').reshape(-1, 3).astype('f8')
    # Points on a grid that lie on the object, its height there taken from the tiles.
    spots = np.unique(np.floor(xyz[:, [0, 2]]/STEP).astype('i4'), axis=0)
    out = []
    for cell in np.unique(spots//int(24/STEP), axis=0):
        at = spots[(spots//int(24/STEP) == cell).all(1)]
        rng = np.random.default_rng(1)
        at = (at+rng.random(at.shape))*STEP
        box = [*(at.min(0)-.1), *(at.max(0)+.1)]
        touched = any(n in CHANGED for n, b in zip(OLD.names, OLD.box)
                      if n[0] != '2' and b[0] <= box[2]+1 and b[2] >= box[0]-1 and b[1] <= box[3]+1 and b[3] >= box[1]-1)
        if not touched:
            continue
        mine = xyz[(abs(xyz[:, [0, 2]]-at.mean(0)) < 14).all(1)]
        near = mine[cKDTree(mine[:, [0, 2]]).query(at)[1], 1]
        # The ground of 2025 moved the stones of the scene: look for them in the old tiles first.
        old = carrying(OLD, box)
        shift = np.nanmedian(heights(old, at, near)-near) if len(old) else 0
        near = near+(0 if np.isnan(shift) else shift)
        out.append(np.c_[at, near, heights(old, at, near), heights(carrying(NEW, box), at, near)])
    return name, np.concatenate(out) if out else np.zeros((0, 5))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--scene', required=True)
    a.add_argument('--tiles', required=True)
    a.add_argument('--new', required=True)
    a.add_argument('--objects', default=str(Path(__file__).with_name('objects.json')))
    a.add_argument('--only')
    a.add_argument('--jobs', type=int, default=4)
    a = a.parse_args()
    names = [n for m in json.loads(Path(a.objects).read_text(encoding='utf8')).values() for n in m]
    if a.only:
        names = [n for n in names if any(p in n for p in a.only.split(';'))]
    every, bad = [], []
    with ProcessPoolExecutor(a.jobs, initializer=setup, initargs=(a.tiles, a.new, a.scene)) as pool:
        for name, r in pool.map(one, names):
            before, after = ~np.isnan(r[:, 3]), ~np.isnan(r[:, 4])
            d = 1000*(r[:, 4]-r[:, 3])[before & after]
            if not len(d):
                continue
            every.append(d)
            lost, won = int((before & ~after).sum()), int((after & ~before).sum())
            far = abs(d) > 10
            if far.any() or lost:
                bad.append((int(far.sum()), lost, won, len(d), round(float(abs(d).max()), 1), name))
    d = np.concatenate(every)
    print(f'{len(d)} points on {len(every)} objects: middle {np.median(d):+.1f} mm, 98 of 100 between '
          f'{np.percentile(d, 1):+.1f} and {np.percentile(d, 99):+.1f}, more than 10 mm: {(abs(d) > 10).sum()}, greatest {abs(d).max():.0f}')
    print('more than 10 mm, footing lost, footing won, points, greatest, object')
    for row in sorted(bad, reverse=True)[:40]:
        print(*row, sep='\t')


if __name__ == '__main__':
    main()
