"""What the scripts of the group around ULOT, KEEN and LARK share: read a GLB, take it apart, write it again.

All places are in the building's own metres as in "bounds" of index.json: x, y up, z.
"""
import json
import struct

import bpy
import numpy as np

UP = np.array([0., 1, 0])
CLASSES = ['plaster', 'glass', 'metal', 'roof', 'masonry', 'timber', 'granite', 'brick']


def load(path):
    """corners (T, 3, 3), normals, look per triangle and the names of the looks, exactly as in the file"""
    data = open(path, 'rb').read()
    size = struct.unpack_from('<I', data, 12)[0]
    j, start = json.loads(data[20:20+size]), 28+size
    kind = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}
    wide = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

    def read(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        assert not v.get('byteStride') or v['byteStride'] == wide[a['type']]*np.dtype(kind[a['componentType']]).itemsize
        x = np.frombuffer(data, kind[a['componentType']], a['count']*wide[a['type']], start+v.get('byteOffset', 0)+a.get('byteOffset', 0))
        return x.reshape(-1, wide[a['type']]) if wide[a['type']] > 1 else x
    P, N, M, names = [], [], [], [m['name'] for m in j['materials']]
    for m in j['meshes']:
        for p in m['primitives']:
            i = read(p['indices']).reshape(-1, 3).astype('i8')
            P.append(read(p['attributes']['POSITION'])[i].astype('f8'))
            N.append(read(p['attributes']['NORMAL'])[i].astype('f8'))
            M.append(np.full(len(i), p['material']))
    return np.concatenate(P), np.concatenate(N), np.concatenate(M), names


def pieces(P, M):
    """what hangs together and has one look: a number per triangle"""
    q = np.round(P.reshape(-1, 3)*1024).astype('i8')+[2**18, 2**15, 2**18]
    key = (((q[:, 0] << 19 | q[:, 2]) << 17 | q[:, 1]) << 8) | np.repeat(M, 3)
    v = np.unique(key, return_inverse=True)[1].reshape(-1, 3)
    at = np.arange(v.max()+1)
    while True:
        low = at[v].min(1)
        new = at.copy()
        np.minimum.at(new, v.ravel(), np.repeat(low, 3))
        new = new[new]
        if (new == at).all():
            break
        at = new
    return np.unique(at[v[:, 0]], return_inverse=True)[1]


def linear(c):
    return (c/255)**2.2


def save(path, P, N, M, names, faces, name):
    """through Blender: one mesh, a material for each look"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    names = list(names)
    # Places on 1/128 m as the tool has them, and floor upon floor: that packs well.
    faces = sorted([(np.round(np.array(p)*128)/128, n, look) for p, n, look in faces],
                   key=lambda f: (f[2], *np.round(f[1], 1).tolist(), len(f[0]), round(float(f[0][0]@np.cross(UP, f[1])), 1), float(f[0][0][1])))
    for _, _, look in faces:
        if look not in names:
            names.append(look)
    T = len(P)
    places, inverse = np.unique(np.round(np.c_[P.reshape(-1, 3), N.reshape(-1, 3), np.repeat(M, 3)], 6), axis=0, return_inverse=True)
    points = [tuple(q) for q in places[:, :3]]
    polygons = [tuple(t) for t in inverse.reshape(-1, 3)]
    normals = N.reshape(-1, 3).tolist()
    of = M.tolist()
    for p, n, look in faces:
        k = len(points)
        points += [tuple(q) for q in p]
        for i in range(2, len(p)):
            polygons.append((k, k+i-1, k+i))
            normals += [list(n)]*3
            of.append(names.index(look))
    swap = lambda q: (q[0], -q[2], q[1])
    m = bpy.data.meshes.new(name)
    m.from_pydata([swap(q) for q in points], [], polygons)
    for look in names:
        a = bpy.data.materials.new(look)
        a.use_nodes = True
        n = a.node_tree.nodes['Principled BSDF']
        ink = look.split()[1]
        n.inputs['Base Color'].default_value = (*[linear(int(ink[i:i+2], 16)) for i in (0, 2, 4)], 1)
        n.inputs['Roughness'].default_value = .1 if look.startswith('glass') else .8
        m.materials.append(a)
    m.polygons.foreach_set('material_index', of)
    m.normals_split_custom_set([swap(n) for n in normals])
    m.update()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_normals=True, export_materials='EXPORT',
                              export_texcoords=False, export_animations=False, export_skins=False, export_morph=False)
    print(name, T, '+', len(polygons)-T, 'triangles in', path)
