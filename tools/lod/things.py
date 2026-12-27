"""Street objects from far off: stand-ins for what fades away with the fine layers.

The packer (tools/campus/pack_props.py) sorts every triangle by its size into one of three layers, and only the
large ones are seen beyond 120 to 212 metres. A crown of small leaves, a hedge, a walk of small blocks is in none
of them and vanishes. things.json names the objects that get a stand-in, and how many triangles it may have. The
stand-ins go into tiles of their own, props/0_980_<n>.bin for what layer 1 loses and props/0_981_<n>.bin for
layer 2, which src/props.js shows from where those layers end. No other tile is touched, so the baked light,
the walls to walk along and the tiles of tools/ground25 and tools/things25 stay as they are.

    python tools/lod/things.py <public> <inventory> <out> [--only "GARD | Entrance planting"] [--work <folder>]

public: the site's data, several folders with ";" between them, the first that has a file wins.
inventory: the folder of tools/ground25/inventory. out: gets props/ with the new tiles and the three lists.
--taken is the list of the small things (tools/lod-small), which have levels of their own for the distance. When the
tiles have changed since the inventory, <public> stays the older ones; a second call with --lists <newer folders> does
nothing but add the stand-ins of <out> to the lists of those.
See things.md for the settings."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
from things_site import HERE, Objects, linear, swatch
import numpy as np
from scipy import ndimage
sys.path.insert(0, str(HERE))
import things_shapes as shapes
import site25

SQUARE = 96
PLAIN, PAVING = 12, 9          # finishes: no scan, never walked on; and the look of weathered paving
KINDS = 'leaves', 'sheet', 'blocks', 'coarse', 'own', 'mass'


def ground(objects):
    """height of the ground as shown (x, z), the lowest within a metre; kept in the work folder"""
    kept = objects.work/'ground.npz'
    if not kept.exists():
        site, area = site25.Site(*objects.layers), site25.Area()
        area.on[:] = True
        T = np.concatenate([site25.in_ground(site, area)[0], site25.laid_again(site).astype('f4')])
        x0, z0 = np.floor(T[:, :, [0, 2]].min((0, 1)))
        x1, z1 = np.ceil(T[:, :, [0, 2]].max((0, 1)))
        x, z = np.meshgrid(np.arange(x0, x1), np.arange(z0, z1), indexing='ij')
        y = site25.Rays(T).down(x.ravel(), z.ravel(), np.full(x.size, 400.))[1].reshape(x.shape)
        y = ndimage.minimum_filter(np.where(np.isnan(y), 1e3, y), 3)
        np.savez(kept, y=np.where(y > 900, -1e3, y).astype('f4'), at=[x0, z0])
    kept = np.load(kept)
    y, (x0, z0) = kept['y'], kept['at']
    return lambda x, z: y[np.clip(np.rint(x-x0).astype(int), 0, y.shape[0]-1), np.clip(np.rint(z-z0).astype(int), 0, y.shape[1]-1)]


def lost(objects, name, row, tiles=None):
    """what the layers 1 and 2 have of an object, split by the layer that ends it"""
    t, c, n, layer, piece = objects.object(name, tiles)
    if not len(t):
        return []
    if row.get('only'):
        # x0, z0, x1, z1: a part of it
        x0, z0, x1, z1 = row['only']
        m = t.mean(1)
        m = (m[:, 0] > x0) & (m[:, 0] < x1) & (m[:, 2] > z0) & (m[:, 2] < z1)
        t, c, n, layer, piece = (v[m] for v in (t, c, n, layer, piece))
    a = shapes.areas(t)[1]
    fine = [a[layer == k].sum() for k in (1, 2)]
    whole = sum(fine)
    if whole <= 0:
        return []
    if fine[1] < .35*whole or row['as'] in ('sheet', 'mass'):
        groups = [(1, (1, 2))] if fine[0] > .35*whole else [(2, (1, 2))]
    elif fine[0] < .35*whole:
        groups = [(2, (1, 2))]
    else:
        groups = [(1, (1,)), (2, (2,))]
    return [(k, *(v[np.isin(layer, of)] for v in (t, c, n, piece)), sum(fine[i-1] for i in of)/whole) for k, of in groups]


def stand_in(objects, name, row, height, tiles=None):
    """[(layer, corners, triangles, colours, normals, finish)] of one object"""
    out = []
    how = row['as']
    for layer, t, c, n, piece, share in lost(objects, name, row, tiles):
        # Pieces that tools/things25 took away lie deep in the ground
        top = np.full(objects.pieces, -1e9)
        np.maximum.at(top, piece, t[:, :, 1].max(1))
        m = t.mean(1)
        keep = top[piece] > height(m[:, 0], m[:, 2])-.6
        t, c, n, piece = t[keep], c[keep], n[keep], piece[keep]
        if not len(t):
            continue
        colours = linear(c[:, :3])
        if row.get('colour'):
            want = linear([int(row['colour'][k:k+2], 16) for k in (1, 3, 5)])
            mean = (colours*shapes.areas(t)[1][:, None]).sum(0)/shapes.areas(t)[1].sum()
            colours = np.clip(colours*want/np.maximum(mean, 1e-4), 0, 1)
        normals, count = n/127, max(2, round(row.get('triangles', 200)*share))
        more = {k: v for k, v in row.items() if k in ('cover', 'own', 'up', 'cell', 'lift', 'join', 'span', 'wide', 'long', 'least', 'step', 'face', 'fill', 'size')}
        if how == 'leaves':
            got = shapes.leaves(t, colours, normals, count, **more)
        elif how == 'sheet':
            got = shapes.sheet(t, colours, normals, **more)
        elif how == 'blocks':
            got = shapes.blocks(t, colours, piece, **more)
        elif how == 'coarse':
            got = shapes.coarse(t, colours, count)
        elif how == 'own':
            got = shapes.own(t, colours, normals, count)
        else:
            got = shapes.mass(t, colours, ground=height, **more)
        if len(got[1]):
            out.append((layer, *got, PAVING if how == 'sheet' and row.get('paving', True) else PLAIN))
    return out


def rounded(V, C, N, how):
    """fewer different numbers, for a smaller file: 3 cm for a leaf, 8 mm for a sheet"""
    q = 32 if how == 'leaves' else 128
    return np.rint(V*q)/q, np.minimum(np.rint(swatch(C)/4.)*4, 255).astype('u1'), np.clip(np.rint(N*7.9)*16, -127, 127).astype('i1')


_o = _h = None


def start(args):
    global _o, _h
    _o = open_objects(args)
    _h = ground(_o)


def open_objects(args):
    o = Objects(args[0].split(';'), *args[1:])
    o.index()
    o.pieces = int(np.load(o.inventory/'w/pieces.npz')['object'].size)
    return o


def work(rows):
    tiles, out = {}, []
    for name, row in rows:
        if len(tiles) > 24:
            tiles.clear()
        for layer, V, F, C, N, finish in stand_in(_o, name, row, _h, tiles):
            v, c, n = rounded(V, C, N, row['as'])
            out.append((name, layer, v, F, c, n, finish))
    return out


def squares(parts):
    """by square of the campus: {(layer, i, j): [corners, ink, normals, triangles, names]}"""
    out = {}
    for name, layer, V, F, C, N, finish in parts:
        ink = np.c_[C, np.full(len(C), finish, 'u1')]
        m = np.floor(V[F].mean(1)[:, [0, 2]]/SQUARE).astype(int)
        for i, j in np.unique(m, axis=0):
            v, f, c, n = shapes.compact(V, F[np.all(m == (i, j), 1)], ink, N)
            out.setdefault((layer, int(i), int(j)), []).append((v, f, c, n, name))
    return out


def join(rows):
    n = np.cumsum([0]+[len(r[0]) for r in rows])
    return np.concatenate([r[0] for r in rows]), np.concatenate([r[2] for r in rows]), np.concatenate([r[3] for r in rows]), np.concatenate([r[1]+k for r, k in zip(rows, n)])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('public'), p.add_argument('inventory'), p.add_argument('out')
    p.add_argument('--work', default=None), p.add_argument('--only', action='append'), p.add_argument('--table', default=str(HERE/'things.json'))
    p.add_argument('--jobs', type=int, default=4), p.add_argument('--taken'), p.add_argument('--lists')
    a = p.parse_args()
    out = Path(a.out)
    write = lambda path, value: (out/path).write_text(json.dumps(value, separators=(',', ':')), encoding='utf8', newline='')
    if a.lists:
        own = [json.loads((out/f'props/{f}.json').read_text()) for f in ('index', 'cells/heights')]
        k = sum(980 <= r[1] < 990 for r in own[0])
        for f, rows in zip(('index', 'cells/heights', 'cells/index'), (*own, None)):
            new = json.loads(next(q for p in a.lists.split(';') if (q := Path(p)/f'props/{f}.json').is_file()).read_text())
            if f == 'index' and any(980 <= r[1] < 990 for r in new):
                raise SystemExit('there are stand-ins already')
            write(f'props/{f}.json', new+rows[-k:] if rows else new)
        print(k, 'tiles added to the lists')
        return
    args = a.public, a.inventory, a.work or str(out)+'-work', a.taken
    began = time.time()
    objects = open_objects(args)
    ground(objects)
    table = json.loads(Path(a.table).read_text(encoding='utf8'))['objects']
    wrong = [n for n, r in table.items() if n not in objects.number or r['as'] not in KINDS]
    if wrong:
        raise SystemExit(f'not known: {wrong[:5]}')
    rows = [(n, r) for n, r in table.items() if not a.only or n in a.only]
    # What stands side by side comes from the same files
    rows.sort(key=lambda r: (int(objects.member[objects.first[objects.number[r[0]]]]), r[0]))
    step = max(1, math.ceil(len(rows)/(a.jobs*6)))
    with ProcessPoolExecutor(a.jobs, initializer=start, initargs=(args,)) as pool:
        parts = [q for got in pool.map(work, [rows[k:k+step] for k in range(0, len(rows), step)]) for q in got]
    index = json.loads(objects.file('props/index.json').read_text())
    heights = json.loads(objects.file('props/cells/heights.json').read_text())
    # A run over data that has stand-ins already takes the old ones out, they are the last rows
    old = sum(980 <= r[1] < 990 for r in index)
    if old:
        index, heights = index[:-old], heights[:-old]
    (out/'props/cells').mkdir(parents=True, exist_ok=True)
    for f in (out/'props').glob('0_98?_*.bin'):
        f.unlink()
    number, told = {1: 0, 2: 0}, {}
    for (layer, i, j), got in sorted(squares(parts).items()):
        V, C, N, F = join(got)
        lo, hi = V.min(0), V.max(0)
        data = site25.packed(V, C, N, F)
        key = f'0_{979+layer}_{number[layer]}'
        (out/f'props/{key}.bin').write_bytes(data)
        index.append([0, 979+layer, number[layer], *(math.floor(lo[k]) for k in (0, 2)), *(math.ceil(hi[k]) for k in (0, 2)), len(F), len(data)])
        heights.append(math.ceil(hi[1]-lo[1]))
        number[layer] += 1
        for r in got:
            told[r[4]] = told.get(r[4], 0)+len(r[1])
    write('props/index.json', index)
    write('props/cells/heights.json', heights)
    (out/'props/cells/index.json').write_bytes(objects.file('props/cells/index.json').read_bytes())
    new = index[len(index)-sum(number.values()):]
    Path(args[2], 'told.json').write_text(json.dumps(told, indent=0, ensure_ascii=False), encoding='utf8')
    print(f'{len(told)} objects, {number[1]}+{number[2]} tiles, {sum(r[7] for r in new)} triangles (at most {max(r[7] for r in new)} a tile), {sum(r[8] for r in new)/1e6:.2f} MB, {time.time()-began:.0f} s')
    empty = [n for n, r in rows if n not in told]
    if empty:
        print('nothing came out of', empty)


if __name__ == '__main__':
    main()
