"""Which lightmap pages can a walker see from each 4 m square of the campus?

A page is a sheet of small charts from all over its mesh, so its bounding box says
little about what it lights nearby. Phones keep few pages. Trace the published UVs
of the source meshes from the walkable ground instead, and let the page look up the
answer. Offline, after publishing a bake:
  python -B tools/campus/atlas_views.py <folder v3> [--public DIR] [--floors DIR] [--work DIR] [--out DIR]
Run it with the .venv of test-results/gpu-bake. The folder is ubc-lightmaps/v3 or the staged
one, and its name goes into the output. --public is the data of the site that was baked,
--out the finishes/atlas-views to write, --work holds the traced rows. The areas come from
--areas, the ios-atlas-cells.js that stage_atlas.py wrote (by default the one in src).
Writes public/finishes/atlas-views for src/atlas-source.js. Add --pack to repeat only
that step. Reads the walkable floors that tools/bake-covered.mjs leaves in
test-results/covered.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
from multiprocessing import Pool
from pathlib import Path
from time import perf_counter
import gzip
import json
import re
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_meshes as meshes
import atlas_surfaces as surfaces

options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
options.add_argument('light', type=Path, nargs='?', default=meshes.ROOT.parent / 'ubc-lightmaps/v3')
options.add_argument('--pack', action='store_true')
options.add_argument('--public', type=Path, default=meshes.PUBLIC)
options.add_argument('--floors', type=Path, default=meshes.ROOT / 'test-results/covered')
options.add_argument('--work', type=Path, default=meshes.ROOT / 'test-results/atlas-views')
options.add_argument('--out', type=Path)
options.add_argument('--areas', type=Path, default=meshes.ROOT / 'src/ios-atlas-cells.js')
# The worker processes of scene() read the same command line.
options, _ = options.parse_known_args()
PACK, LIGHT, WORK, FLOORS = options.pack, options.light, options.work, options.floors
meshes.PUBLIC = options.public
surfaces.ROOT = options.public.resolve().parent   # it reads public/buildings from there
OUTPUT = options.out or options.public / 'finishes/atlas-views'
CELL = 4        # metres
EYE = 1.62
SPOTS = 4       # eyes per square
RAYS = 1024     # per eye
REACH = 40      # metres. Page light fades out well before this on phones.
CHUNK = 256     # squares per task
AREA = 64       # squares along one index area of src/atlas-source.js
HALO = 3        # squares. A walker keeps an area for 12 m beyond its edge.
MOST = 64       # pages per square, more than a phone holds
LEAST = .0006   # of the whole sphere: half a square metre at eight metres
CROWD = 28      # pages within 8 m, a few less than a phone holds
CLOSE = 24      # pages within 4 m, which leaves some for the next square
CELLAR = 91.8   # metres. Museum floors below this have open campus above them.


def charted(job):
    """Triangles of one mesh, and the page base of those that carry light coordinates."""
    row, base, parts = job
    xyz, faces, mask = meshes.read_mesh(row)
    faces = np.asarray(faces)[mask].astype('i8')
    packet = gzip.decompress(b''.join((LIGHT / str(base) / f'uv-{i}.bin').read_bytes() for i in range(parts)))
    n, m, k, _ = struct.unpack_from('<4I', packet)
    if n != len(xyz):
        raise ValueError('Published UVs belong to another mesh: ' + row['id'])
    size = n + m
    uv = np.cumsum(np.frombuffer(packet, 'u1', 4*size, 16).reshape(4, size), axis=1, dtype='u1').T.copy().view('<u2')
    corners = faces.copy()
    if k:
        # Triangles on a chart seam use copies of their vertices.
        patch = np.frombuffer(packet, '<u4', 6*k, 16 + 4*size + 4*m).reshape(k, 6).astype('i8')
        key = lambda t: t[:, 0] << 42 | t[:, 1] << 21 | t[:, 2]
        source, order = key(patch), np.argsort(key(patch), kind='stable')
        at = np.searchsorted(source[order], key(faces))
        at[at == k] = 0
        hit = source[order[at]] == key(faces)
        corners[hit] = patch[order[at[hit]], 3:]
    uv = uv[corners]
    live = (uv != 65535).all(axis=(1, 2))
    uv[~live] = 0
    return xyz[faces].astype('f4'), uv, np.where(live, base, 0).astype('i4'), row['kind'] == 'ground'


def scene(rows, log):
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    with Pool(12) as pool:
        parts = [p for p in pool.imap_unordered(charted, rows, chunksize=4) if len(p[0])]
    log('Unpacked', len(parts), 'meshes')
    corners = np.concatenate([p[0] for p in parts])
    uv = np.concatenate([p[1] for p in parts])
    count = [len(p[0]) for p in parts]
    base = np.concatenate([p[2] for p in parts])
    ground = np.repeat(np.array([p[3] for p in parts]), count)
    world = EmbreeScene()
    TriangleMesh(world, corners)
    world.run(np.float32([[0, 220, 0]]), np.float32([[0, -1, 0]]))
    return world, uv, base, ground


def floors():
    """Reachable floors beside and under buildings, from the collision sweep: up to SPOTS per square.
    Then those of the museum galleries below the campus, which have a floor plan of their own."""
    squares = {}
    n = 200
    rng = np.random.default_rng(5)
    for file in (FLOORS / 'tiles').iterdir():
        i, j = map(int, file.stem.split('_'))
        data = file.read_bytes()
        total = struct.unpack_from('<I', data)[0]
        height = np.frombuffer(data, '<f4', total, 4 + 2*n*n + total)
        at = np.repeat(np.arange(n*n), np.frombuffer(data, 'u1', n*n, 4))
        state = np.frombuffer((FLOORS / 'state' / file.name).read_bytes(), 'u1')
        # Use fenced yards, where a visitor can land, if a square has nothing else.
        spare = np.ones(100, bool)
        spare[(at // n // 20*10 + at % n // 20)[state == 1]] = False
        live = rng.permutation(np.flatnonzero((state == 1) | (state == 2) & spare[at // n // 20*10 + at % n // 20]))
        at, y = at[live], height[live]
        x, z = at % n, at // n
        square = z // 20*10 + x // 20
        # Always include the lowest and highest floor of stacked levels.
        rank = np.empty(len(y), 'i8')
        for order in (np.argsort(square, kind='stable'),):
            start = np.searchsorted(square[order], square[order])
            rank[order] = np.arange(len(order)) - start
        for pick, order in ((0, np.lexsort((y, square))), (1, np.lexsort((-y, square)))):
            head = order[np.r_[True, np.diff(square[order]) != 0]] if len(order) else order
            rank[head] = np.minimum(rank[head], pick)
        spots = np.column_stack((i*40 + (x + .5)*.2, y, j*40 + (z + .5)*.2))
        # The sweep leaves out open campus (zone 0). Nobody stands in the
        # other squares without a reachable floor, such as closed buildings.
        zone = np.frombuffer(data, 'u1', n*n, 4 + n*n).reshape(10, 20, 10, 20)
        for b, a in np.argwhere(zone.any((1, 3))):
            squares[int(i*10 + a), int(j*10 + b)] = spots[:0]
        near = np.flatnonzero(rank < SPOTS)
        near = near[np.lexsort((rank[near], square[near]))]
        for part in np.split(near, np.flatnonzero(np.diff(square[near])) + 1):
            if len(part):
                k = square[part[0]]
                squares[int(i*10 + k % 10), int(j*10 + k//10)] = spots[part[:SPOTS]]
    cellar = {}
    plan = json.loads((FLOORS / 'museum.json').read_bytes())
    for spot in np.array(plan['museum'] + plan['above']):
        into = cellar if spot[1] < CELLAR else squares
        key = int(spot[0]//CELL), int(spot[2]//CELL)
        into[key] = np.concatenate((into.get(key, np.empty((0, 3))), spot[None]))
    return squares, cellar


def pack():
    """One table per 256 m area: pages, then a list for every square from near to far.
    A second one follows where the museum galleries lie below."""
    a, b, level, page, share, near, _ = np.load(WORK / 'views.npy').T
    # Some meshes scatter their charts over dozens of pages. Where a phone could
    # not hold all pages nearby, and so would show none, leave out more small ones.
    square = np.unique(((a + 4096)*8192 + b + 4096)*2 + level, return_inverse=True)[1]
    # Go further for those around the feet. One missing there puts out all the rest.
    least = np.full(square.max() + 1, LEAST)
    for reach, most, more in ((8, CROWD, .001), (8, CROWD, .0015), (8, CROWD, .002),
                              (4, CLOSE, .0025), (4, CLOSE, .003), (4, CLOSE, .004)):
        close = square[(near <= reach) & (share >= least[square])]
        least[np.bincount(close, minlength=len(least)) > most] = more
    order = np.lexsort((near, b, a))
    order = order[(share >= least[square])[order]]
    a, b, page, near = a[order].astype('i4'), b[order].astype('i4'), page[order].astype('u4'), near[order]
    level = level[order]
    folder = OUTPUT / LIGHT.name
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('*.bin'):
        old.unlink()
    width, total, sizes = AREA + 2*HALO, 0, []
    # Every area with an index gets a table, even if none of its pages is in sight.
    areas = re.findall(r'"(-?\d+)_(-?\d+)":', options.areas.read_text('utf8'))
    for i, j in areas:
        x0, z0 = int(i)*AREA - HALO, int(j)*AREA - HALO
        area = (a >= x0) & (a < x0 + width) & (b >= z0) & (b < z0 + width)
        data = b''
        for floor in (0, 1):
            inside = area & (level == floor)
            if floor and not inside.any():
                break
            square = (b[inside] - z0)*width + a[inside] - x0
            order = np.argsort(square, kind='stable')
            square, pages, far = square[order], page[inside][order], near[inside][order]
            rank = np.arange(len(square)) - np.searchsorted(square, square)
            end = np.full(width*width, REACH, 'f4')
            cut = rank == MOST
            end[square[cut]] = far[cut]
            keep = rank < MOST
            square, pages, far = square[keep], pages[keep], far[keep]
            ids, at = np.unique(pages, return_inverse=True)
            data += bytes(-len(data) % 4)
            data += b''.join((np.array([1, x0, z0, width, width, len(ids)], '<i4').tobytes(), ids.astype('<u4').tobytes(),
                              np.bincount(square, minlength=width*width).astype('u1').tobytes(),
                              np.floor(end*4).astype('u1').tobytes(), (at & 255).astype('u1').tobytes(),
                              (at >> 8).astype('u1').tobytes(), np.floor(far*4).astype('u1').tobytes()))
        data = gzip.compress(data, 9, mtime=0)
        (folder / f'{i}_{j}.bin').write_bytes(data)
        total += len(data)
        sizes.append(len(data))
    print(len(sizes), 'areas', round(total/1e6, 1), 'MB, largest', max(sizes)//1024, 'KiB')


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    clock = perf_counter()
    log = lambda *a: print(f'{perf_counter() - clock:6.1f}s', *a, flush=True)
    index = json.loads(gzip.decompress((LIGHT / 'index.bin').read_bytes()))['meshes']
    source = {row['id']: row for row in meshes.list_meshes()}
    rows = sorted(((source[id], base, parts) for id, base, parts, *_ in index), key=lambda r: -r[2])
    world, uv, base, ground = scene(rows, log)
    log(len(base), 'triangles')
    swept, cellar = floors()
    log(len(swept), 'squares near buildings,', len(cellar), 'in the museum galleries')
    boxes = np.array([row['box'] for row in source.values() if row['kind'] == 'ground'])
    low, high = np.floor(boxes[:, :2].min(0)/CELL).astype(int), np.ceil(boxes[:, 2:].max(0)/CELL).astype(int)
    squares = [(a, b, 0) for a in range(low[0], high[0]) for b in range(low[1], high[1])] + [(*k, 1) for k in cellar]
    golden = np.pi*(3 - 5**.5)
    k = np.arange(RAYS)
    z = 1 - (2*k + 1)/RAYS
    ring = np.sqrt(1 - z*z)
    sphere = np.stack((ring*np.cos(golden*k), z, ring*np.sin(golden*k)), 1)

    def eyes(cells, rng):
        """Standing places in every square: the known floors, or else the lowest open surface."""
        spots, owner, open_cells = [], [], []
        for c, cell in enumerate(cells):
            known = (cellar if cell[2] else swept).get(cell[:2])
            if known is None:
                open_cells.append(c)
            else:
                spots += list(known)
                owner += [c]*len(known)
        if open_cells:
            c = np.repeat(open_cells, SPOTS)
            at = (np.array(cells)[c, :2] + rng.random((len(c), 2)))*CELL
            y, above, best = np.full(len(c), 500.), np.full(len(c), 500.), np.full(len(c), np.nan)
            todo = np.arange(len(c))
            for _ in range(12):
                start = np.column_stack((at[todo, 0], y[todo], at[todo, 1])).astype('f4')
                hit = world.run(start, np.tile(np.float32([[0, -1, 0]]), (len(todo), 1)), output=1)
                live = hit['primID'] >= 0
                todo, face, fall = todo[live], hit['primID'][live], hit['tfar'][live]
                if not len(todo):
                    break
                floor = y[todo] - fall
                clear = above[todo] - floor > 1.75
                best[todo[clear]] = floor[clear]
                above[todo], y[todo] = floor, floor - .002
                # Paving and decks lie just above the terrain.
                last = ground[face] & (best[todo] - floor < 2.5)
                spots += [(at[t, 0], best[t], at[t, 1]) for t in todo[last]]
                owner += list(c[todo[last]])
                todo = todo[~ground[face]]
        return np.array(spots, 'f4').reshape(-1, 3), np.array(owner, 'i4')

    def task(first):
        rng = np.random.default_rng(first)
        cells = squares[first:first + CHUNK]
        spots, owner = eyes(cells, rng)
        if not len(spots):
            return np.empty((0, 7), 'f4')
        turn = rng.random(len(spots))*2*np.pi
        c, s = np.cos(turn)[:, None], np.sin(turn)[:, None]
        rays = np.stack((sphere[:, 0]*c - sphere[:, 2]*s, np.broadcast_to(sphere[:, 1], (len(spots), RAYS)),
                         sphere[:, 0]*s + sphere[:, 2]*c), 2).reshape(-1, 3).astype('f4')
        start = np.repeat(spots + np.float32([0, EYE, 0]), RAYS, 0)
        hit = world.run(start, rays, output=1)
        face, far = hit['primID'], hit['tfar']
        live = (face >= 0) & (far < REACH)
        live[live] = base[face[live]] > 0
        if not live.any():
            return np.empty((0, 7), 'f4')
        face, far = face[live], far[live]
        u, v = hit['u'][live], hit['v'][live]
        t = uv[face].astype('f4')/4
        point = t[:, 0]*(1 - u - v)[:, None] + t[:, 1]*u[:, None] + t[:, 2]*v[:, None]
        page = base[face] + (point[:, 0]//640).astype('i4') + 16*(point[:, 1]//640).astype('i4')
        who = np.repeat(owner, RAYS)[live]
        # Weigh a square's eyes equally. Its hits per page are a solid angle.
        share = 1/np.bincount(owner, minlength=len(cells))[who]/RAYS
        order = np.lexsort((far, page, who))
        who, page, far, share = who[order], page[order], far[order], share[order]
        head = np.flatnonzero(np.r_[True, (who[1:] != who[:-1]) | (page[1:] != page[:-1])])
        size = np.diff(np.r_[head, len(who)])
        near = far[head + size//20]     # nearest five percent, without grazing slivers
        cell = np.array(cells)[who[head]]
        return np.column_stack((cell, page[head], np.add.reduceat(share, head), near, size)).astype('f8')

    # One Embree tree, shared by threads.
    with ThreadPoolExecutor(18) as pool:
        out = []
        for i, part in enumerate(pool.map(task, range(0, len(squares), CHUNK))):
            out.append(part)
            if i % 200 == 199:
                log(i + 1, 'of', len(squares)//CHUNK + 1)
    out = np.concatenate([p for p in out if len(p)])
    np.save(WORK / 'views.npy', out)
    pack()
    log(len(np.unique(out[:, :2], axis=0)), 'squares,', len(out), 'rows,', len(np.unique(out[:, 3])), 'pages seen')


if __name__ == '__main__':
    pack() if PACK else main()
