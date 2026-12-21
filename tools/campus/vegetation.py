"""Read the linked Campus plantings into the web renderer's existing model bank.

blender -b --factory-startup /path/to/Modular/Campus.blend --python-exit-code 1 \
    -P tools/campus/vegetation.py -- --output test-results/modular/raw/trees

Run tools/pack-plants.mjs on the output, and copy mall.json beside its cells/.
The web UE5 avenue oaks have their own geometry, leaf anchors and LODs. Only
their site, dimensions and heading come from the Blender tree records.
"""
import argparse
import gzip
import io
import json
import math
from pathlib import Path
import subprocess
import sys

import bpy
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
MALL = 127
CELL_SIZE = 96  # Four of the renderer's 24 m bins.
# The published survey uses one plant per root. These four pairs in Campus
# have coincident roots and independent measurements, retain the surveyed ID.
PREFERRED = {'7453', '11222', '8005', '6446'}
RED_MAPLES = {'2373', '821', '2374', '820'}
BASIS = np.array(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)), 'f')


def model_bank(bank):
    """Use the runtime codec to read the immutable meshes, not old planting cells."""
    cells = bank / 'cells'
    manifest = json.loads((cells / 'index.json').read_bytes())
    # Read only the model data prior to the species table. No source Blender
    # archive, original survey CSV, or pre-streaming canopy file is required.
    mesh_bytes = subprocess.check_output([
        'node', '--input-type=module', '-e', """
        import {readFileSync} from 'node:fs'
        import {gunzipSync} from 'node:zlib'
        import {join} from 'node:path'
        import {restoreMeshes} from './src/plant-codec.js'
        const read = name => readFileSync(join(process.argv[1], name))
        const {species, models} = JSON.parse(read('index.json'))
        const target = new ArrayBuffer(species)
        for (const pack of new Set(models.map(m => m.pack))) {
          restoreMeshes(target, models.filter(m => m.pack === pack), gunzipSync(read(pack + '.bin')))
        }
        process.stdout.write(Buffer.from(target))
        """, str(cells.resolve())
    ], cwd=ROOT)
    assert len(mesh_bytes) == manifest['species']
    models = manifest['models']
    for model in models:
        model.pop('pack')
    # The row index influences LOD variation. Use the old order as a sort
    # key only. Every tree transform is read from the active Blender scene.
    packed = np.frombuffer(gzip.decompress((cells / 'trunks.bin').read_bytes()), 'u1').reshape(35, -1)
    roots = packed[5:17].T.copy().view('<f4')
    assert len(roots) == manifest['trees']
    order = {(x, z): i for i, (x, _, z) in enumerate(roots)}
    avenue = json.loads((bank / 'mall.json').read_bytes())
    assert len(order) == len(roots)
    assert {i for i, code in enumerate(packed[4]) if code == MALL} == {row[0] for row in avenue}
    return models, mesh_bytes, order, avenue


def survey(scene, mesh_names, ids, order, avenue):
    """Deduplicate common survey roots and preserve all dedicated oak slots."""
    by_root = {}
    for ob in scene.objects:
        if ob.type != 'MESH' or ob.hide_render or 'tree_id' not in ob:
            continue
        x, y, _ = ob.matrix_world.translation
        key = x, -y
        if key in by_root and str(ob['tree_id']) not in PREFERRED:
            if str(by_root[key]['tree_id']) not in PREFERRED:
                raise ValueError(f'Unreviewed duplicate planting at {key}')
            continue
        by_root[key] = ob
    sites = {str(r[4]): r for r in avenue}
    matrices, codes, mall = [], [], []
    for key in sorted(by_root, key=lambda p: (order.get(p, len(order)), p)):
        ob = by_root[key]
        uid = str(ob['tree_id'])
        world = np.array(ob.matrix_world)
        m = BASIS @ world @ BASIS.T
        if uid in sites:
            height = ob.data['tree_height'] * m[1, 1]
            width = ob.data['tree_width'] * math.hypot(m[0, 0], m[0, 2])
            yaw = math.atan2(m[0, 2], m[0, 0]) % math.tau
            mall.append([len(codes), round(height, 4), round(width, 4),
                         round(yaw, 6), int(uid), ob.get('taxa', '')])
            codes.append(MALL)
        else:
            codes.append(ids[mesh_names[ob.data.name]] | (128 if uid in RED_MAPLES else 0))
        matrices.append(m[:3])
    if len(mall) != len(avenue):
        raise ValueError('Dedicated Main Mall oak missing from the Blender survey')
    return np.array(matrices, 'f'), np.array(codes, 'u1'), mall


def scatter(source):
    """Read the GN instance transforms without realizing millions of meshes."""
    scratch = bpy.data.scenes.new('Web understory')
    obj = source.copy()
    scratch.collection.objects.link(obj)
    graph = source.modifiers[0].node_group.copy()
    obj.modifiers[0].node_group = graph
    obj.modifiers[0].show_viewport = True
    names, rates = [], []
    try:
        for node in graph.nodes:
            if node.bl_idname == 'GeometryNodeCollectionInfo':
                names.extend(e.data.name for e in node.inputs['Collection'].default_value.objects)
            elif node.bl_idname == 'GeometryNodeDistributePointsOnFaces':
                density = node.inputs['Density']
                link, = density.links
                assert link.from_node.label == 'Camera distance in metres'
                density.default_value = link.from_node.inputs[3].default_value
                rates.append(density.default_value)
                graph.links.remove(link)
                # Only bypass camera distance. All the authored masks for
                # landings, paths, garden courts and wells remain downstream.
                selection = node.inputs['Selection']
                if selection.is_linked:
                    link, = selection.links
                    assert link.from_node.operation == 'LESS_THAN'
                    graph.links.remove(link)
                selection.default_value = True
        assert len(names) == 22 and np.allclose(sorted(rates), [.985, 6.4])
        idmap = {name: i for i, name in enumerate(names)}
        areas = np.empty(len(source.data.polygons), 'f')
        source.data.polygons.foreach_get('area', areas)
        capacity = int(areas.sum() * sum(rates) * 1.2)
        matrices = np.empty((capacity, 3, 4), 'f')
        codes = np.empty(capacity, 'u1')
        n = 0
        with bpy.context.temp_override(scene=scratch, view_layer=scratch.view_layers[0]):
            bpy.context.view_layer.update()
            for inst in bpy.context.evaluated_depsgraph_get().object_instances:
                if not inst.is_instance:
                    continue
                codes[n] = idmap[inst.object.data.name]
                m = inst.matrix_world
                matrices[n] = [m[0][:], m[1][:], m[2][:]]
                n += 1
        return names, codes[:n], matrices[:n]
    finally:
        bpy.data.scenes.remove(scratch)
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.node_groups.remove(graph)


def understory(scene, mesh_names, models, ids):
    """Export placed beds, then evaluate the campus-wide planting graph."""
    manual = [o for c in scene.collection.children_recursive
              if c.name.startswith(('06 |', '06b |')) and not c.hide_render
              for o in c.objects if o.type == 'MESH' and not o.hide_render]
    assert manual
    placed = np.array([o.matrix_world for o in manual], 'f')[:, :3]
    explicit = np.array([ids[mesh_names[o.data.name]] for o in manual], 'u1')
    names, groups, matrices = scatter(scene.objects['Planting | Shrubs and low planting'])
    codes = np.array([ids[name] for name in names], 'u1')[groups]
    # Follow LandscapeStudies_Transfer.py: all distributed shrubs, plus
    # 18.3% of herbs and the full herb layer at the inspection approaches.
    kinds = np.array([m['kind'] for m in models])
    shrubs = kinds[codes] == 'shrub'
    keep = shrubs | (np.random.default_rng(17801).random(len(codes)) < .183)
    eyes = [o.matrix_world.translation[:] for c in scene.collection.children_recursive
            if c.get('godot_module') and not c.hide_render
            for o in c.all_objects if o.type == 'CAMERA' and not o.hide_render]
    p = matrices[:, :, 3]
    # Spatially bucket the 9 m camera neighbourhoods before exact tests.
    cells = np.floor(p[:, :2] / 12).astype('i')
    keys = cells[:, 0] + cells[:, 1] * 4096
    order = np.argsort(keys, kind='stable')
    sorted_keys = keys[order]
    for eye in np.array(eyes, 'f'):
        u, v = np.floor(eye[:2] / 12).astype('i')
        for line in range(v-1, v+2):
            key = u + line * 4096
            a, b = np.searchsorted(sorted_keys, [key-1, key+2])
            candidate = order[a:b]
            keep[candidate] |= np.sum((p[candidate] - eye) ** 2, axis=1) < 81
    print('Understory:', len(placed), 'placed,', len(matrices), 'GN samples,',
          int(shrubs.sum()), 'shrubs,', int((keep & ~shrubs).sum()), 'herbs,',
          len(eyes), 'approaches', flush=True)
    rows = np.concatenate((placed, matrices[keep]))
    return BASIS[:3, :3] @ rows @ BASIS.T, np.concatenate((explicit, codes[keep]))


def spatial_order(positions, codes, models):
    # Safari allocates the sparse runtime buffers on demand. Keep each request
    # contiguous so opening one garden does not touch pages across the island.
    # Stable within each 24 m render bin for the triangle budget tie-breaks.
    kinds = np.array([m['kind'] for m in models])[codes]
    x, z = np.floor(positions[:, [0, 2]] / 24).astype('i').T
    span = CELL_SIZE // 24
    x[kinds == 'stone'] = z[kinds == 'stone'] = 0
    return np.lexsort((z, x, z // span, x // span, kinds))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path)
    parser.add_argument('--output', '--out', required=True, type=Path)
    parser.add_argument('--bank', type=Path, default=ROOT / 'public/trees')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.source:
        bpy.ops.wm.open_mainfile(filepath=str(args.source.resolve()), use_scripts=False)
    scene = bpy.context.scene
    catalog = Path(bpy.data.filepath).with_name('Site.json')
    mesh_names = {item['mesh']: item['data_name'] for page in json.loads(catalog.read_bytes())
                  for item in page['items']}
    models, meshes, order, avenue = model_bank(args.bank)
    ids = {m['name']: i for i, m in enumerate(models)}
    assert len(ids) == len(models) < MALL
    trees, types, sites = survey(scene, mesh_names, ids, order, avenue)
    beds, plant_types = understory(scene, mesh_names, models, ids)
    sort = spatial_order(beds[:, :, 3], plant_types, models)
    rows = np.concatenate((trees, beds[sort]))
    codes = np.concatenate((types, plant_types[sort]))
    axes = np.rint(rows[:, :, :3] * 2048)
    assert np.isfinite(rows).all() and np.abs(axes).max() < 32768
    assert len(rows) == len(codes) and len(trees) > len(sites) > 0
    assert (np.linalg.det(rows[:, :, :3]) > 0).all()
    buf = io.BytesIO()
    buf.write(meshes)

    def append(values, dtype):
        buf.write(bytes(-buf.tell() % 4))
        offset = buf.tell()
        buf.write(np.ascontiguousarray(values, dtype=dtype).tobytes())
        return offset

    manifest = dict(models=models, trees=len(trees), count=len(rows), cellSize=CELL_SIZE,
                    species=append(codes, 'u1'), roots=append(rows[:, :, 3], '<f4'),
                    axes=append(axes, '<i2'))
    args.output.mkdir(exist_ok=True, parents=True)
    for name, value in [('mall', sites), ('canopy', manifest)]:
        (args.output / (name + '.json')).write_text(
            json.dumps(value, separators=(',', ':')) + '\n', encoding='utf8')
    (args.output / 'canopy.bin').write_bytes(gzip.compress(buf.getvalue(), compresslevel=5, mtime=0))
    print('Wrote', len(trees), 'trees including', len(sites), 'avenue oaks,',
          len(beds), 'planted instances to', args.output, flush=True)


if __name__ == '__main__':
    main()
