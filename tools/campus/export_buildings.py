"""Export the linked building shells, object finishes and two mesh levels.

blender -b --factory-startup /path/to/Modular/Campus.blend --python-exit-code 1
    -P tools/campus/export_buildings.py -- --out test-results/modular/raw/buildings

Run tools/pack-tiles.mjs and tools/pack-horizon.mjs on the resulting streams.
The distant level made here is only a start: tools/lod/buildings.mjs replaces it.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import struct
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from Palette import sample

# These surfaces have real geometry behind them. Use their authored opacity
# instead of treating them as ordinary opaque windows with parallax interiors.
SCREENS = {'View Koerner | Frit screen', 'HORT | Horticultural glass',
           'HORT | Diffusing roof glass'}


def material(mat):
    r, g, b, kind = sample(mat)
    name = mat.name.lower() if mat else ''
    if name in ('koerner | blue', 'koerner | sky'):
        kind = 1
    elif kind == 4 and ('granite' in name or 'basalt' in name):
        kind = 6
    elif kind == 4 and ('brick' in name or 'clinker' in name):
        kind = 7
    return [round(max(0, min(v, 1)) * 255) for v in (r, g, b)] + [kind]


def read(data, field, dtype, width=1):
    out = np.empty(len(data) * width, dtype=dtype)
    data.foreach_get(field, out)
    return out.reshape((-1, width)) if width > 1 else out


def y_up(array):
    array = array[:, [0, 2, 1]].copy()
    array[:, 2] *= -1
    return array


def encode(out, uid, code, centre, positions, normals, corners, ids, palette, opacity, patina):
    # Keep millimetre reveals on long façades. Contiguous, aligned attributes
    # become typed array views in the browser, without another geometry copy.
    pos = np.rint(y_up(positions) * 4096) / 4096
    n = np.rint(y_up(normals) * 127).astype('i1')
    key = corners.astype('i8') * len(palette) + np.repeat(ids, 3)
    for component in n.T:
        key = key * 256 + component.astype('i8') + 127
    _, keep, inverse = np.unique(key, return_index=True, return_inverse=True)
    idx = inverse.reshape(-1, 3).astype('<u4')
    vertex = pos[corners[keep]]
    normal = n[keep]
    colours = palette[ids[keep // 3]]

    if patina is not None:
        slot, colours_srgb = patina
        target = ids[keep // 3] == slot
        colours[target, :3] = np.rint(255 * np.clip(colours_srgb[keep[target], :3], 0, 1))

    # Keep glass class 1 for the baker. Place see-through faces last and
    # record triangle counts for independent Three.js transparent draws.
    glazing = []
    if opacity:
        alpha = np.ones(len(palette), dtype='f')
        for slot, value in opacity.items():
            alpha[slot] = value
        order = np.argsort(-alpha[ids], kind='stable')
        idx, ids = idx[order], ids[order]

    def pack(suffix, index, choose):
        count = len(vertex[choose])
        chunks = [
            struct.pack('<II', count, index.size),
            vertex[choose].tobytes(), colours[choose].tobytes(),
            normal[choose].tobytes(), bytes(count % 4),
            index.astype('<u2' if count < 65536 else '<u4').tobytes()
        ]
        content = gzip.compress(b''.join(chunks), compresslevel=3, mtime=0)
        (out / (uid + suffix + '.bin')).write_bytes(content)
        return len(content)

    detail = pack('', idx, slice(None))
    # Distant pass keeps the original silhouettes and glazing. Thin reveals,
    # railings and other small fittings come back in the full mesh.
    a, b, c = vertex[idx].transpose(1, 0, 2)
    area = .5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    distant = area >= np.minimum(np.where(palette[ids, 3] == 1, .09, .32), area.max() * .025)
    coarse = idx[distant]
    if opacity:
        for value in np.unique(alpha[ids])[::-1]:
            if value < 1:
                mask = alpha[ids] == value
                glazing.append([round(float(value), 4), int(mask.sum()), int((mask & distant).sum())])
    subset, compact = np.unique(coarse.ravel(), return_inverse=True)
    proxy = pack('-far', compact, subset)
    bounds = [*vertex.min(axis=0).tolist(), *vertex.max(axis=0).tolist()]
    row = dict(uid=uid, code=code, origin=centre, bounds=bounds,
               triangles=len(idx), proxy=len(coarse), sizes=[detail, proxy])
    if glazing:
        row['glazing'] = glazing
    return row


def extract(ob):
    # HORT's geometry nodes remove the opaque backing behind its greenhouse.
    # Evaluate only the shell, without instantiating the campus vegetation.
    scratch = None
    try:
        mesh = ob.data
        if any(m.show_render for m in ob.modifiers):
            scratch = bpy.data.scenes.new('Building export')
            scratch.collection.objects.link(ob)
            with bpy.context.temp_override(scene=scratch, view_layer=scratch.view_layers[0]):
                evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
                mesh = evaluated.data
                print(ob.name, 'evaluated', len(ob.data.polygons), 'to', len(mesh.polygons), flush=True)
        if not mesh.polygons or len(mesh.loops) != 3 * len(mesh.polygons):
            raise ValueError(f'{ob.name}: expected a triangulated shell')
        # Preview swatches live on the linked mesh. The actual shaders are
        # overrides on each campus object, including the new SOWK finishes.
        mats = [s.material for s in ob.material_slots]
        # Geometry Nodes may append a material slot (HORT doors).
        mats.extend(list(mesh.materials)[len(mats):])
        ids = read(mesh.polygons, 'material_index', 'i')
        if any(i >= len(mats) or not mats[i] or mats[i].is_missing for i in np.unique(ids)):
            raise ValueError(f'{ob.name}: unresolved material')
        palette = np.array([material(m) for m in mats], dtype='u1')
        opacity = {i: m.diffuse_color[3] for i, m in enumerate(mats) if m and m.name in SCREENS}
        if any(not 0 < weight < 1 or palette[i, 3] != 1 for i, weight in opacity.items()):
            raise ValueError(f'{ob.name}: invalid glazing material')
        patina = None
        if 'Patina' in mesh.color_attributes:
            attr = mesh.color_attributes['Patina']
            slot = next(i for i, m in enumerate(mats) if m and m.name == 'Arrival | Stained granite')
            patina = slot, read(attr.data, 'color_srgb', 'f', 4)
        # The current 434 modular shells are authored in campus axes.
        # Use their live world pivots. Do not apply the legacy KLIB recess
        # correction, already addressed by the modular split-screen mesh.
        world = ob.matrix_world
        if not world.to_3x3().is_identity:
            raise ValueError(f'{ob.name}: unbaked rotation or scale')
        x, north, y = world.translation
        return (ob['uid'], ob['code'], [x, y, -north], read(mesh.vertices, 'co', 'f', 3),
                read(mesh.corner_normals, 'vector', 'f', 3),
                read(mesh.loops, 'vertex_index', 'i'), ids, palette, opacity, patina)
    finally:
        if scratch:
            bpy.data.scenes.remove(scratch)


def main(out):
    source = Path(bpy.data.filepath).parent
    catalogue = json.loads((source / 'Buildings.json').read_bytes())
    shells = [ob for ob in bpy.context.scene.objects if ob.type == 'MESH'
              and ob.get('uid') and ob.data.name.startswith('Shell VBL') and not ob.hide_render]
    buildings = {ob['uid']: ob for ob in shells}
    if len(buildings) != len(shells) or len(buildings) != len(catalogue) or set(buildings) != {r['uid'] for r in catalogue}:
        raise ValueError('Missing or duplicate building shells')
    out.mkdir(exist_ok=True, parents=True)
    rows, waiting = [], []
    # Only the main thread touches Blender objects.
    with ThreadPoolExecutor(max_workers=5) as pool:
        for entry in catalogue:
            ob = buildings[entry['uid']]
            if ob['code'] != entry['code'] or ob.data.library.name != Path(entry['path']).name:
                raise ValueError(f'Unexpected building source for {ob.name}')
            waiting.append(pool.submit(encode, out, *extract(ob)))
            if len(waiting) >= 10:
                rows.append(waiting.pop(0).result())
                if len(rows) % 50 == 0:
                    print('Buildings packed', len(rows), flush=True)
        rows.extend(job.result() for job in waiting)
    (out / 'index.json').write_text(json.dumps(rows, separators=(',', ':')), encoding='utf8')
    print(len(rows), 'buildings, triangles', sum(row['triangles'] for row in rows),
          'far', sum(row['proxy'] for row in rows), 'bytes', np.sum([r['sizes'] for r in rows], axis=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    args = parser.add_mutually_exclusive_group(required=True)
    args.add_argument('directory', nargs='?', type=Path)
    args.add_argument('--out', type=Path)
    opts = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    main(opts.out or opts.directory)
