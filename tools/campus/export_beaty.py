"""Pack the Beaty public interior with its authored normals, finishes and lights.

blender -b --factory-startup BeatyInterior.blend --python-exit-code 1 \
  -P tools/campus/export_beaty.py -- --out public/beaty --python /path/to/env/python

The second pass runs in the same Embree environment as the campus baker.
"""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

PARTS = ('Atrium', 'Bones', 'Books', 'Cases', 'Details', 'Fixtures',
         'Furniture', 'Glazing', 'Lettering', 'Paving', 'Stacks')
FINISHES = ('Surface', 'Alloy', 'Lamp', 'Glass')
CENTRE = np.array([193.6621117, 93.106, 379.1004846])
UNITS = 8192


def array(data, name, width, dtype='f4'):
    out = np.empty((len(data), width), dtype)
    data.foreach_get(name, out.ravel())
    return out


def extract(directory):
    import bpy

    lights = []
    for light in sorted(bpy.context.scene.objects, key=lambda ob: ob.name):
        if light.type != 'LIGHT' or not light.name.startswith('Beaty_Wash_'):
            continue
        x, y, z = light.matrix_world.translation
        relative = np.array([x, z, -y]) - CENTRE
        lights.append([round(v, 5) for v in (*relative, light.data.energy, light.data.cutoff_distance)])
    assert len(lights) == 51
    (directory / 'lights.json').write_text(json.dumps(lights), encoding='utf8')
    for part in PARTS:
        obj = bpy.data.objects['SM_Beaty_' + part + '_Axis']
        mesh = obj.data
        mesh.calc_loop_triangles()
        matrix = np.array(obj.matrix_world)[[0, 2, 1]]
        matrix[2] *= -1
        axes = matrix[:, :3]
        points = array(mesh.vertices, 'co', 3) @ axes.T + (matrix[:, 3] - CENTRE)
        corner = array(mesh.loop_triangles, 'loops', 3, 'i4')
        if np.linalg.det(axes) < 0:
            corner = corner[:, ::-1]
        finishes = [FINISHES.index(m.name.split('.')[0].removeprefix('M_Beaty_'))
                    for m in mesh.materials]
        material = np.array(finishes)[array(mesh.loop_triangles, 'material_index', 1, 'i4').ravel()]
        order = np.argsort(material, kind='stable')
        material = material[order]
        loops = corner[order].ravel()
        vi = array(mesh.loops, 'vertex_index', 1, 'i4').ravel()[loops]
        pos = np.rint(points[vi] * UNITS).astype('i4')
        normals = array(mesh.corner_normals, 'vector', 3)[loops] @ np.linalg.inv(axes)
        normals /= np.maximum(.000001, np.linalg.norm(normals, axis=1, keepdims=True))
        n = np.rint(normals * 127).astype('i1')
        colors = mesh.color_attributes[0]
        assert colors.domain == 'CORNER'
        rgb = array(colors.data, 'color_srgb', 4)[loops, :3]
        color = np.rint(np.clip(rgb, 0, 1) * 255).astype('u1')

        # Index identical corners without welding across hard edges or colour seams.
        key = np.column_stack((pos.view('u1'), n.view('u1'), color))
        _, first, inverse = np.unique(key.view('V18').ravel(), return_index=True, return_inverse=True)
        first_order = np.argsort(first)
        take = first[first_order]
        index = np.argsort(first_order)[inverse].reshape(-1, 3).astype('i4')
        palette, slot = np.unique(color[take], axis=0, return_inverse=True)
        assert len(palette) <= 256, (part, len(palette))
        assert np.array_equal(pos[take][index.ravel()], pos)
        np.savez(directory / (part + '.npz'), pos=pos[take], normal=n[take],
                 index=index, material=material, palette=palette, slot=slot.ravel().astype('u1'))


def deltas(values):
    # Separate delta byte planes keep repeated shelves & glyphs compressible.
    delta = np.diff(values.astype('i4').ravel(), prepend=np.int32(0))
    assert delta.min() >= -8388608 and delta.max() <= 8388607
    return delta.astype('<i4').view('u1').reshape(-1, 4)[:, :3].T.tobytes()


def visibility(world, mesh, smooth):
    """Integrate diffuse accessibility against the complete collection."""
    p = mesh['pos'].astype('f4') / UNITS
    n = mesh['normal'].astype('f4') / 127
    tri = mesh['index']
    # Move a few mm towards the incident faces, so the edge of a case doesn't
    # cast spurious shadows on every vertex of its own vertical panels.
    centre = p[tri].mean(axis=1)
    inward = np.zeros_like(p)
    for i in range(3):
        np.add.at(inward, tri[:, i], centre - p[tri[:, i]])
    p += .002 * n + .003 * inward / np.maximum(1.e-5, np.linalg.norm(inward, axis=1, keepdims=True))
    axis = np.zeros_like(p)
    axis[:, 1] = np.abs(n[:, 1]) < .8
    axis[:, 2] = 1 - axis[:, 1]
    tangent = np.cross(n, axis)
    tangent /= np.maximum(1.e-5, np.linalg.norm(tangent, axis=1, keepdims=True))
    bitangent = np.cross(n, tangent)
    result = np.zeros(len(p), 'f4')
    samples = 18
    for i in range(samples):
        r2 = (i + .5) / samples
        theta = 2.39996323 * i
        direction = (tangent * (r2 ** .5 * np.cos(theta)) +
                     bitangent * (r2 ** .5 * np.sin(theta)) + n * (1 - r2) ** .5)
        hit = world.run(p, direction.astype('f4'), query='DISTANCE')
        result += hit / (.22 + hit)
    if smooth:
        # Intersections between the individually modelled vertebrae can
        # occlude entire corner samples. Diffuse only along connected faces
        # of each bone to avoid checker shading and preserve the open gaps.
        corners = tri.ravel()
        degree = np.maximum(np.bincount(corners, minlength=len(p)), 1)
        for _ in range(4):
            centroid = result[tri].mean(axis=1)
            local = np.bincount(corners, np.repeat(centroid, 3), minlength=len(p)) / degree
            result = .30 * result + .70 * local
    return np.rint(result * (255 / samples)).astype('u1')


def bake(directory, out):
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    meshes = {}
    world = EmbreeScene()
    geometry = []
    for part in PARTS:
        with np.load(directory / (part + '.npz')) as f:
            mesh = meshes[part] = dict(f)
        if part != 'Glazing':
            geometry.append(TriangleMesh(world, mesh['pos'].astype('f4') / UNITS, mesh['index']))
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for part, mesh in meshes.items():
        groups = [[name, int((mesh['material'] == i).sum()) * 3]
                  for i, name in enumerate(FINISHES) if i in mesh['material']]
        ambient = (np.full(len(mesh['pos']), 255, 'u1') if part in ('Glazing', 'Fixtures')
                   else visibility(world, mesh, part == 'Bones'))
        raw = (b''.join(deltas(axis) for axis in mesh['pos'].T) +
               mesh['normal'].T.tobytes() + mesh['slot'].tobytes() + ambient.tobytes() +
               deltas(mesh['index']))
        payload = gzip.compress(raw, compresslevel=8, mtime=0)
        filename = part + '.bin'
        (out / filename).write_bytes(payload)
        print(part, len(mesh['index']), 'triangles,', len(payload), 'bytes', flush=True)
        records.append(dict(name=part, file=filename, bytes=len(payload),
                            triangles=len(mesh['index']), vertices=len(mesh['pos']),
                            palette=mesh['palette'].tolist(), groups=groups))
    assert next(m['triangles'] for m in records if m['name'] == 'Bones') == 96544
    lights = json.loads((directory / 'lights.json').read_text(encoding='utf8'))
    index = dict(origin=CENTRE.tolist(), units=UNITS, lights=lights, meshes=records)
    (out / 'index.json').write_text(json.dumps(index, separators=(',', ':')) + '\n', encoding='utf8')
    print('Total', sum(m['bytes'] for m in records), 'bytes', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--python', type=Path)
    parser.add_argument('--bake', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else None)
    if args.bake:
        bake(args.bake, args.out)
        return
    if not args.python:
        parser.error('Use --python to select the Python environment with embreex')
    with tempfile.TemporaryDirectory(prefix='beaty-') as tmp:
        extract(Path(tmp))
        subprocess.run([str(args.python), '-B', str(Path(__file__).resolve()), '--bake', tmp,
                        '--out', str(args.out.resolve())], check=True)


if __name__ == '__main__':
    main()
