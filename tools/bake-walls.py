"""Bake local reflection panoramas for the glass planes of the walking site.

Run glass-walls.mjs, wall-structures.mjs and wall-landscape.mjs first.
Python dependencies: numpy, Pillow with WebP, scipy, embreex.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import struct
import time

from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'test-results/walls'
OUT = ROOT / 'public/finishes/walls'
PERIODS = ('sun', 'gold', 'night')
START = time.perf_counter()


def log(*msg):
    print(f'{time.perf_counter()-START:.1f}s', *msg, flush=True)


def world():
    # One Embree geometry preserves the triangle-to-material index. Both
    # inputs are produced from the public Three.js assets, in world metres.
    blocks = []
    for name in ['structures', 'landscape']:
        path = WORK / (name + '.bin')
        with path.open('rb') as f:
            while header := f.read(8):
                nv, nf = struct.unpack('<II', header)
                blocks.append((path, f.tell(), nv, nf))
                f.seek(nv*12 + nf*16, 1)
            assert f.tell() == path.stat().st_size
    v = np.empty((sum(b[2] for b in blocks), 3), 'f4')
    f = np.empty((sum(b[3] for b in blocks), 3), 'i4')
    tints = np.empty((len(f), 4), 'u1')
    i = j = 0
    for path, offset, nv, nf in blocks:
        with path.open('rb') as fp:
            fp.seek(offset)
            fp.readinto(v[i:i+nv])
            fp.readinto(f[j:j+nf])
            fp.readinto(tints[j:j+nf])
        f[j:j+nf] += i
        i += nv
        j += nf
    log('Building reflection scene', i, 'vertices', j, 'triangles')
    scene = EmbreeScene()
    geo = TriangleMesh(scene, v, f)
    scene.run(np.zeros((1, 3), 'f4'), np.float32([[0, 1, 0]]))
    log('Scene ready')
    return scene, geo, tints


def layout():
    table = json.loads((WORK/'planes.json').read_text())
    pages = []
    for size in (256, 128):
        # Keep the walls of each building together. Small panes share the
        # exact same ray geometry at a lower angular resolution.
        group = [w for walls in table.values() for w in walls
                 if (256 if w[8] >= 35 else 128) == size]
        capacity = (512//size)**2
        for start in range(0, len(group), capacity):
            part = group[start:start+capacity]
            for slot, wall in enumerate(part):
                wall[9:9] = [len(pages), slot, size]
            pages.append(part)
    assert all(len(w) == 14 for walls in table.values() for w in walls)
    log(len(table), 'buildings', sum(map(len, pages)), 'probes', len(pages), 'pages per period')
    return table, pages


def directions(width):
    # Match panoramaRadiance: first row points down, u=.5 looks along +X.
    latitude = np.pi*((np.arange(width//2)+.5)/(width//2)-.5)
    longitude = 2*np.pi*((np.arange(width)+.5)/width-.5)
    a, b = np.meshgrid(longitude, latitude)
    return np.ascontiguousarray(np.stack([np.cos(a)*np.cos(b), np.sin(b),
                                          np.sin(a)*np.cos(b)], -1).reshape(-1, 3), 'f4')


def capture_points(scene, pages):
    # The centroid of a row of panes often lies inside a column, a mullion or
    # a floor slab. Test both hemispheres independently. Keep the central
    # sample unless nearby obstructions cover a substantial part of its view.
    walls = np.asarray([w for page in pages for w in page], 'f4')
    n = walls[:, 3:6]
    u = np.column_stack((-n[:, 2], np.zeros(len(n), 'f4'), n[:, 0]))
    u[np.linalg.norm(u, axis=1) < .001] = [1, 0, 0]
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(n, u)
    lateral = np.minimum(walls[:, 6:7]*.24, 2.2) * u
    vertical = np.minimum(walls[:, 7:8]*.18, 1.2) * v
    offsets = [(.42,0,0), (.92,0,0), (1.5,0,0), (.52,1,0), (.52,-1,0),
               (.52,0,1), (.52,0,-1), (1,1,0), (1,-1,0)]
    both = []
    moved = 0
    for axis in (n, -n):
        rays = np.stack([axis + a*u + b*v for a in (-1,0,1) for b in (-.65,0,.65)], 1)
        rays /= np.linalg.norm(rays, axis=2, keepdims=True)
        best = np.full(len(n), -1., 'f4')
        choice = np.zeros(len(n), 'i4')
        origins = np.empty_like(n)
        for i, (d, x, y) in enumerate(offsets):
            pos = walls[:, :3] + d*axis + x*lateral + y*vertical
            hits = scene.run(pos.repeat(9, axis=0), rays.reshape(-1,3), output=1)
            depth = np.where(hits['primID'] >= 0, hits['tfar'], 20.)
            score = np.clip((depth.reshape(-1, 9)-.25)/6, 0, 1).mean(axis=1)
            score -= .10*(d-.42) + .08*(abs(x)+abs(y))
            better = score > best
            origins[better] = pos[better]
            best[better] = score[better]
            choice[better] = i
        moved += np.count_nonzero(choice)
        both.append(origins)
    log('Adjusted obstructed sample points', moved, '/', 2*len(n))
    return np.split(np.stack(both, 1), np.cumsum(list(map(len, pages)))[:-1])


def trace(pages, indices, jobs):
    from wall_radiance import make_skies, shade, SUN_DIRS
    scene, geo, palette = world()
    samples = capture_points(scene, pages)
    rays = {width:directions(width) for width in (128,256)}
    skies = {width:make_skies(v) for width,v in rays.items()}
    # Initialise shared lighting tables on the main thread.
    shade(np.float32([[0, 85, 0]]), np.float32([[0,1,0]]),
          np.uint8([[128,128,128,0]]), np.ones((1,2), bool))

    def bake(page):
        entries = np.asarray(pages[page], 'f4')
        w = int(entries[0,11])
        count = len(entries)
        axes = entries[:, 3:6].copy()
        # A single plane can have panes on both sides. Start each hemisphere
        # just beyond its own face, outside the frame and double glazing.
        side = np.einsum('ij,kj->ik', axes, rays[w]) >= 0
        start = np.where(side[:, :, None], samples[page][:, 0:1], samples[page][:, 1:2])
        start = np.ascontiguousarray(start.reshape(-1, 3))
        incoming = np.tile(rays[w], (count, 1))
        hit = scene.run(start, incoming, output=1)
        keep = np.flatnonzero((hit['primID'] >= 0) & (hit['tfar'] < 900))
        pixels = np.tile(skies[w], (count, 1, 1))
        if len(keep):
            tints = palette[hit['primID'][keep]]
            n = hit['Ng'][keep]
            n /= np.sqrt(np.maximum(1.e-25, np.einsum('ij,ij->i', n, n)))[:,None]
            direction = incoming[keep]
            n[np.einsum('ij,ij->i', n, direction)>0] *= -1
            points = start[keep] + direction*hit['tfar'][keep,None] + n*.003
            visible = np.zeros((len(keep),2), bool)
            for k, sun in enumerate(SUN_DIRS):
                lit = np.flatnonzero((np.einsum('ij,j->i', n, sun)>0) | (tints[:,3]==2))
                if len(lit):
                    visible[lit,k] = scene.run(points[lit], sun.reshape(1,3), query='OCCLUDED') < 0
            pixels[keep] = shade(points,n,tints,visible)
        output = np.zeros((3,256,512,3), 'u1')
        for i, image in enumerate(pixels.reshape(count,w//2,w,3,3)):
            y, x = divmod(i, 512//w)
            output[:, y*(w//2):(y+1)*(w//2), x*w:(x+1)*w] = image.transpose(2,0,1,3)
        output.tofile(WORK/'pages'/f'{page}.rgb')

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for i, _ in enumerate(pool.map(bake,indices), 1):
            if i in (1,10) or i%50 == 0 or i==len(indices):
                log('Traced', i, '/', len(indices))


def encode(table, indices, quality, jobs):
    for period in PERIODS:
        (OUT/period).mkdir(parents=True,exist_ok=True)
    def save(page):
        raw = np.fromfile(WORK/'pages'/f'{page}.rgb','u1').reshape(3,256,512,3)
        size = 0
        for image, period in zip(raw, PERIODS):
            path = OUT/period/f'{page}.webp'
            Image.fromarray(image).save(path,quality=quality,method=4)
            size += path.stat().st_size
        return size
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        size = sum(pool.map(save,indices))
    (OUT/'index.bin').write_bytes(gzip.compress(json.dumps(table,separators=(',',':')).encode(),mtime=0))
    log('WebP bytes', size, 'quality', quality)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs',type=int,default=8)
    parser.add_argument('--quality',type=int,default=87)
    parser.add_argument('--encode-only',action='store_true')
    parser.add_argument('--resume',action='store_true')
    args = parser.parse_args()
    table, pages = layout()
    cache=WORK/'pages'
    cache.mkdir(exist_ok=True)
    record=WORK/'layout.json'
    if args.resume or args.encode_only:
        assert json.loads(record.read_text())==table, 'Stale wall bake'
    else:
        record.write_text(json.dumps(table))
    all_pages=range(len(pages))
    if not args.encode_only:
        pending=[i for i in all_pages if not args.resume or not (cache/f'{i}.rgb').exists()
                 or (cache/f'{i}.rgb').stat().st_size!=3*256*512*3]
        if pending:
            trace(pages, pending, args.jobs)
    encode(table, all_pages, args.quality, args.jobs)
