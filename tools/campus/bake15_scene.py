"""The occluders of the campus light, made from the files of the site itself.

    python -B bake15_scene.py --site <checkout with public/> --work <job> --scene <folder for 8 GB>

Ground as the page shows it (lowered lawn edges, openings, laid lawn beside steps; made
with tools/ground25/shape.mjs), buildings with their panes closed, street tiles without the
stand-ins that only show from afar, small things at their places, the museum, the oaks of
Main Mall and a plain crown for every other tree. The rooms are left out: they have light
of their own, and a closed pane neither leaks nor goes black outside.

Writes nodes.npy and tris.npy for bake15_trace.py, scene.json and nothing else.
bake15_bvh.cpp makes bvh.dll:  g++ -O3 -std=c++17 -shared -static -o bvh.dll bake15_bvh.cpp
"""
import argparse
import ctypes as ct
import gzip
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time

sys.dont_write_bytecode = True
os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np

STANDINS = range(980, 990)


def modules(site):
    """The readers of the checkout whose files are baked"""
    site = Path(site).resolve()
    sys.path.insert(0, str(site/'tools/campus'))
    import atlas_meshes as meshes
    if meshes.ROOT != site:
        raise RuntimeError('Readers of another checkout: '+str(meshes.ROOT))
    return meshes


def standin(row):
    name = row['id'].split('/')[-1].split('_')
    return row['kind'] == 'prop' and int(name[1]) in STANDINS


def ground(site, work):
    out = Path(work)/'ground'
    out.mkdir(parents=True, exist_ok=True)
    if not (out/'shown.json').exists():
        subprocess.run(['node', str(site/'tools/ground25/shape.mjs'), str(out/'shown'), str(site/'public'),
                        '[-3000,-3000,5000,5000]', '0'], check=True, cwd=site)
    tri = np.fromfile(out/'shown.f32', '<f4').reshape(-1, 3)
    table = np.full((256, 3), [149, 137, 126], 'u1')        # as atlas_meshes._read
    table[[0, 2, 3, 4, 5, 7, 8]] = [102, 125, 64]
    table[[11, 13, 14, 15, 21, 22, 23]] = [84, 82, 81]
    table[16] = [154, 119, 97]
    kind = np.fromfile(out/'shown.k', 'u1')
    dry = ~np.isin(kind, [18, 19])                          # water was never part of the scene
    return tri, np.arange(len(tri), dtype='i4').reshape(-1, 3)[dry], table[kind[dry]]


def small(meshes):
    """Racks, benches, lamps: level 1 of each model, as src/small-codec.js puts them down"""
    folder = meshes.PUBLIC/'props/small'
    raw = gzip.decompress((folder/'places.bin').read_bytes())
    magic, n = struct.unpack_from('<II', raw)
    if magic != 0x31504d53:
        raise ValueError('Not a file of small things')
    at, col = 8, {}
    for name, kind, size in (('kind', '<u2', 1), ('at', '<i4', 3), ('turn', '<u2', 1), ('lean', '<i2', 2), ('scale', '<u2', 3), ('paint', 'u1', 9), ('made', '<u2', 1)):
        a = np.frombuffer(raw, kind, n*size, at).reshape(n, size)
        col[name] = a.astype('f8') if name != 'kind' else a[:, 0]
        at += (a.nbytes+3)//4*4
    a = col['turn'][:, 0]*2*np.pi/65536
    c, s = np.cos(a), np.sin(a)
    ux, uz = (col['lean']/32767).T
    uy = np.sqrt(1-ux*ux-uz*uz)
    k = 1/(1+uy)

    def tip(x, z):
        d = ux*x+uz*z
        return np.stack((x-ux*d*k, -d, z-uz*d*k), 1)
    axes = np.stack((tip(c, -s), np.stack((ux, uy, uz), 1), tip(s, c)), 1)*(col['scale']/4096)[:, :, None]
    place = col['at']/4096
    kinds = json.loads((folder/'index.json').read_bytes())['kinds']
    for i, kind in enumerate(kinds):
        ids = np.flatnonzero(col['kind'] == i)
        if not len(ids):
            continue
        b = gzip.decompress((folder/(kind['id']+'.bin')).read_bytes())
        magic, count = struct.unpack_from('<II', b)
        sizes = np.frombuffer(b, '<u4', 2*count, 8).reshape(-1, 2)
        at = 8+8*count
        levels = []
        for size, has in sizes:
            record = b[at:at+int(size)]
            m = struct.unpack_from('<I', record)[0]
            levels.append(record)
            at += int(size)+((m+3)//4*4 if has & 1 else 0)+(4*m if has & 2 else 0)
        xyz, faces, ink = meshes._vertex_tile(levels[min(1, count-1)])
        row = dict(id='props/1_0_0', kind='prop')
        faces = faces[meshes.prop_faces(row, xyz, faces, ink)]
        if not len(faces):
            continue
        p = np.einsum('vk,nkj->nvj', xyz.astype('f8'), axes[ids])+place[ids, None]
        f = faces[None]+(len(xyz)*np.arange(len(ids)))[:, None, None]
        yield p.reshape(-1, 3).astype('f4'), f.reshape(-1, 3).astype('i4'), np.tile(meshes.optical_palette(row, ink[faces[:, 0]]), (len(ids), 1))


def planting(meshes):
    """oak_occluders.planting() for the trees where they stand now"""
    folder = meshes.PUBLIC/'trees'
    models = json.loads((folder/'cells/index.json').read_bytes())['models']
    rows = np.frombuffer(gzip.decompress((folder/'cells/trunks.bin').read_bytes()), 'u1').reshape(35, -1).T.copy()
    types = rows[:, 4] & 127
    roots = rows[:, 5:17].copy().view('<f4')
    basis = rows[:, 17:35].copy().view('<i2').astype('f4')/2048
    sites = json.loads((folder/'mall.json').read_bytes())
    if sorted(s[0] for s in sites) != np.flatnonzero(types == 127).tolist():
        raise ValueError('Main Mall oaks do not match the trunks')
    other = types != 127
    h, w = (np.float32([m.get(k, d) for m in models]+[d]*(128-len(models)))[types[other]] for k, d in (('height', 19), ('width', 15)))
    size = np.column_stack((h*np.abs(basis[other, 4]), w*np.hypot(basis[other, 0], basis[other, 6])))
    if np.any(size <= 0):
        raise ValueError('Tree without size')
    return sites, roots, np.column_stack((roots[other], size))


def crowns(proxies):
    from scipy.spatial import ConvexHull
    x, floor, z, h, w = proxies.T
    center = np.stack([x, floor+h*.665, z], 1)
    radius = np.stack([w*.405, h*.302, w*.405], 1)
    i = np.arange(30)
    a, u = 2.399963*i, (i+.5)/len(i)*2-1
    unit = np.stack([np.cos(a)*np.sqrt(1-u*u), u, np.sin(a)*np.sqrt(1-u*u)], 1)
    p = center[:, None]+radius[:, None]*unit
    f = ConvexHull(unit).simplices+np.arange(len(x))[:, None, None]*len(unit)
    return p.reshape(-1, 3).astype('f4'), f.reshape(-1, 3).astype('i4'), np.full((f.size//3, 3), [83, 110, 47], 'u1')


def world(meshes, work, log=print):
    import oak_occluders as oaks
    yield 'ground', ground(meshes.ROOT, work)
    for row in meshes.list_meshes():
        if row['kind'] == 'ground' or row['id'] == 'beaty/Glazing' or standin(row):
            continue
        item = meshes.read_occluders(row)
        if len(item[1]):
            if row['kind'] == 'prop':
                # Leaves shade the ground but never cover it like a slab
                xyz, faces, mask, _ = meshes._read(row, False)
                _, f, ink = meshes._vertex_tile(meshes._data(row))
                item = (*item, ~meshes._static(xyz, f, ink)[meshes.prop_faces(row, xyz, f, ink)])
            yield row['kind'], item
    for item in small(meshes):
        yield 'small', item
    sites, roots, proxies = planting(meshes)
    log('Oaks', len(sites), 'crowns', len(proxies))
    for item in oaks.mall_meshes(sites, roots):
        yield 'oak', item
    yield 'crown', crowns(proxies)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--site', type=Path, default=Path(__file__).resolve().parents[2])
    a.add_argument('--work', type=Path, required=True)
    a.add_argument('--scene', type=Path, required=True)
    a.add_argument('--threads', type=int, default=10)
    a = a.parse_args()
    t0 = time.perf_counter()
    log = lambda *q: print(round(time.perf_counter()-t0, 1), *q, flush=True)
    meshes = modules(a.site)
    X, F, C, L, count, n = [], [], [], [], {}, 0
    for kind, (xyz, faces, c, *plant) in world(meshes, a.work, log):
        if c.dtype != np.uint8 or len(c) != len(faces):
            raise ValueError('Palette of '+kind)
        if kind not in count:
            log(kind)
        # Red, green, blue, bit 24 a lit window, 25 a plant, 26 a building; the light a leaf lets through
        X.append(np.ascontiguousarray(xyz, 'f4')); F.append(faces.astype('i4')+n)
        c = c.astype('u4')
        C.append(c[:, 0] | c[:, 1] << 8 | c[:, 2] << 16 | ((c[:, 3] != 0).astype('u4') << 24 if c.shape[1] == 4 else 0)
                 | (plant[0].astype('u4') << 25 if plant else np.uint32((kind in ('oak', 'crown')) << 25 | (kind == 'building') << 26)))
        L.append(c[:, 3] | c[:, 4] << 8 | c[:, 5] << 16 if c.shape[1] == 6 else np.zeros(len(c), 'u4'))
        n += len(xyz)
        count[kind] = count.get(kind, 0)+len(faces)
    X, F, C, L = (np.concatenate(q) for q in (X, F, C, L))
    if not np.isfinite(X).all() or F.min() < 0 or F.max() >= len(X):
        raise ValueError('Bad scene')
    log(count, len(X), 'corners', len(F), 'triangles', X.min(0), X.max(0))
    n, cap = len(F), int(len(F)*.75)
    nodes, tris, depth = np.zeros((cap, 16), 'f4'), np.empty((n, 12), 'f4'), ct.c_int()
    lib = ct.CDLL(str(Path(a.work).resolve()/'bvh.dll'))
    lib.build.restype = ct.c_int64
    ptr = lambda q: q.ctypes.data_as(ct.c_void_p)
    C, L = C.astype('u4'), L.astype('u4')
    used = lib.build(ptr(X), ptr(F), ct.c_int64(n), ptr(C), ptr(L), ptr(nodes), ct.c_int64(cap), ptr(tris), a.threads, ct.byref(depth))
    if used < 0:
        raise RuntimeError('Too many nodes')
    log('Tree', used, 'nodes, depth', depth.value, round((used*64+n*48)/1e9, 2), 'GB')
    a.scene.mkdir(parents=True, exist_ok=True)
    np.save(a.scene/'nodes.npy', nodes[:used])
    np.save(a.scene/'tris.npy', tris)
    (a.scene/'scene.json').write_text(json.dumps(dict(site=str(meshes.ROOT), triangles=count, nodes=int(used))))
    log('Saved', a.scene)


if __name__ == '__main__':
    main()
