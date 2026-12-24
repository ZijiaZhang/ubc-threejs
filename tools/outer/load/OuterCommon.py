"""Homes, village, hedges and curbs round the campus as Blender libraries, and hand edits back to the page.

    blender -b --factory-startup -t 4 -P OuterCommon.py -- homes [--parts <folder>] [--out <folder>]     writes OuterHomes.blend
    blender -b <OuterHomes.blend> -t 4 -P OuterCommon.py -- homes --export [--parts <folder>] [--prune]  writes edited objects back
    blender -b <OuterHomes.blend> -t 4 -P OuterCommon.py -- homes --check [--parts <folder>]             compares both

Packages: homes, village, edges, ground. The object files <parts>/<package>/<id>.npz are the ones the page's tiles are packed from
(tools/outer/load/outer_codec.py), and stay the only source: --export only touches files whose object was changed by hand.

A library holds one collection OUTER_HOMES with one object per building, hedge run or curb run, named like its file, and OUTER_HOMES_FAR
(hidden, never linked into the campus) with the plain shapes for the distance. Web metres x east, y up, z south are x, -z, y here.
Colour and kind byte of every corner lie in the colour attribute `finish`; the material says the kind to a new face. A lit window is the
material `OUTER lamp ...`, its room number and hour stay in the attribute `code`. Move, bend, delete or add faces as you like, use only
the materials of the file, then run --export, pack.py and trace.py. A changed ground plan also needs its outline in solid.json.

OUTER_EDGES also gets the street things of public/outer/props (--props <folder>): one mesh per lantern, hydrant, bin, sign or pole and an
object with that mesh for every place. They are made by tools/outer/edges/things.py and are for looking only: --export leaves them alone.
"""
import glob
import hashlib
import json
import os
import sys

import bpy
import numpy as np

PACKAGES = dict(homes='OuterHomes', village='OuterVillage', edges='OuterEdges', ground='OuterGround')
HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = {0: 'plaster', 1: 'glass', 2: 'metal', 3: 'roof', 4: 'masonry', 5: 'timber', 6: 'granite', 7: 'brick', 9: 'leaf', 12: 'cladding', 13: 'asphalt shingle', 14: 'shake', 15: 'car paint'}
LOOKS = {12: ('lap 11 cm', 'lap 20 cm', 'wall shingles', 'board and batten', 'fieldstone', 'ledgestone', 'stucco', 'panels'),
         13: ('three-tab', 'laminated', 'three-tab old', 'laminated old', 'three-tab', 'laminated', 'three-tab old', 'laminated old'),
         14: ('cedar', 'flat tile', 'barrel tile', 'standing seam', 'cedar old', 'flat tile old', 'barrel tile old', 'standing seam old')}
ROUGH = {0: .85, 1: .08, 2: .4, 3: .85, 4: .9, 5: .8, 6: .7, 7: .9, 9: .85, 12: .75, 13: .95, 14: .85, 15: .34}


def argument(args, name, default):
    return args[args.index(name)+1] if name in args else default


def to_blender(v):
    v = np.asarray(v, 'f4').reshape(-1, 3)
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)


def to_web(v):
    v = np.asarray(v, 'f8').reshape(-1, 3)
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)


# ---------------------------------------------------------------- materials
def material_key(finish):
    """(kind, look) of corners, a lit pane is kind 16."""
    f = np.asarray(finish).reshape(-1, 4).astype(int)
    kind = f[:, 3].copy()
    kind[f[:, 3] > 15] = 16
    look = (f[:, 0] & 1)+2*(f[:, 1] & 1)+4*(f[:, 2] & 1)
    look[~np.isin(kind, list(LOOKS))] = 0
    return kind*8+look


def material(key):
    kind, look = divmod(int(key), 8)
    name = 'OUTER lamp' if kind == 16 else 'OUTER '+KINDS[kind]+(' '+LOOKS[kind][look] if kind in LOOKS else '')
    if kind in LOOKS:
        name += f' {look}'
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m['outer_kind'], m['outer_look'] = kind, look
    m.use_nodes = True
    t = m.node_tree
    link = t.links.new
    p = t.nodes['Principled BSDF']
    a = t.nodes.new('ShaderNodeVertexColor')
    a.layer_name = 'finish'
    colour = a.outputs[0]
    p.inputs['Roughness'].default_value = ROUGH.get(kind, .6)
    p.inputs['Metallic'].default_value = .6 if kind == 2 or kind == 14 and look % 4 == 3 else 0.
    if kind == 15:
        p.inputs['Coat Weight'].default_value = .6
    if kind == 16:
        p.inputs['Emission Color'].default_value = (1, .72, .42, 1)
        p.inputs['Emission Strength'].default_value = 0.
        p.inputs['Roughness'].default_value = .08

    def maths(op, x, y=None):
        n = t.nodes.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((x, y)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs[0]
    if kind in (7, 9, 12, 13, 14):
        g = t.nodes.new('ShaderNodeNewGeometry')
        place, normal = t.nodes.new('ShaderNodeSeparateXYZ'), t.nodes.new('ShaderNodeSeparateXYZ')
        link(g.outputs['Position'], place.inputs[0])
        link(g.outputs['True Normal'], normal.inputs[0])
        # Metres along the eaves and up the slope, for any direction of the face.
        flat = maths('MAXIMUM', maths('SQRT', maths('SUBTRACT', 1., maths('MULTIPLY', normal.outputs[2], normal.outputs[2]))), .02)
        along = maths('DIVIDE', maths('SUBTRACT', maths('MULTIPLY', place.outputs[1], normal.outputs[0]), maths('MULTIPLY', place.outputs[0], normal.outputs[1])), flat)
        up = maths('DIVIDE', place.outputs[2], flat)
        noise = t.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 9. if kind == 9 else 1.2
        noise.inputs['Detail'].default_value = 6.
        link(g.outputs['Position'], noise.inputs['Vector'])
        shade, height = maths('ADD', .82 if kind != 9 else .45, maths('MULTIPLY', noise.outputs[0], .36 if kind != 9 else 1.1)), noise.outputs[0]
        course = {12: (.114, .2, .145, 0, .25, .15, 0, 2.44)[look], 13: .143, 14: (.235, .33, .33, 0)[look % 4], 7: .076}.get(kind, 0)
        piece = {12: (0, 0, .135, .305, .36, .4, 0, 1.22)[look], 13: (.305, .21)[look % 2], 14: (.165, .315, .22, .42)[look % 4], 7: .21}.get(kind, 0)
        if course:
            row = maths('DIVIDE', up, course)
            y = maths('FRACT', row)
            seam = maths('GREATER_THAN', y, .92)
            shade = maths('MULTIPLY', shade, maths('SUBTRACT', 1., maths('MULTIPLY', seam, .5)))
            height = maths('MULTIPLY', y, -1.)
        if piece:
            x = maths('DIVIDE', along, piece)
            if course and kind != 14:
                x = maths('ADD', x, maths('MULTIPLY', maths('FLOOR', row), .5))
            gap = maths('LESS_THAN', maths('FRACT', x), .05)
            shade = maths('MULTIPLY', shade, maths('SUBTRACT', 1., maths('MULTIPLY', gap, .45)))
        mix = t.nodes.new('ShaderNodeVectorMath')
        mix.operation = 'SCALE'
        link(colour, mix.inputs[0])
        link(shade, mix.inputs['Scale'])
        colour = mix.outputs[0]
        bump = t.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .5
        bump.inputs['Distance'].default_value = .05 if kind == 9 else .012
        link(height, bump.inputs['Height'])
        link(bump.outputs[0], p.inputs['Normal'])
    link(colour, p.inputs['Base Color'])
    return m


# ---------------------------------------------------------------- arrays to mesh
def outlines(o):
    """Polygons of a fan of triangles that share corners: quads for editing instead of halves."""
    tri = o['tri']
    if not len(tri):
        return []
    faces, now = [], list(tri[0])
    for a, b, c in tri[1:]:
        if a == now[0] and b == now[-1] and c not in now:
            n = o['n'][[a, b, c, now[1]]]
            if (np.abs(n-n[0]) < 1e-4).all():
                now.append(c)
                continue
        faces.append(now)
        now = [a, b, c]
    return faces+[now]


def build_mesh(name, o):
    """Corners at one place become one vertex; what belongs to a face stays at its corners."""
    faces = outlines(o)
    grid = np.round(o['xyz'].astype('f8')*5000).astype(np.int64)
    _, first, weld = np.unique(grid, axis=0, return_index=True, return_inverse=True)
    weld = weld.reshape(-1)
    points, seen, loops, source = [o['xyz'][first]], set(), [], []
    count = len(first)
    for f in faces:
        ids = weld[f].tolist()
        key = tuple(sorted(ids))
        if len(set(ids)) < len(ids) or key in seen:
            # The back of a sheet lies on the same corners as its front.
            points.append(o['xyz'][f])
            ids = list(range(count, count+len(f)))
            count += len(f)
        seen.add(key)
        loops += ids
        source += list(f)
    size = np.array([len(f) for f in faces], 'i4')
    source = np.array(source, 'i4')
    m = bpy.data.meshes.new(name)
    p = to_blender(np.concatenate(points))
    m.vertices.add(len(p))
    m.vertices.foreach_set('co', p.ravel())
    m.loops.add(len(loops))
    m.loops.foreach_set('vertex_index', np.array(loops, 'i4'))
    m.polygons.add(len(size))
    m.polygons.foreach_set('loop_start', np.r_[0, np.cumsum(size)[:-1]].astype('i4'))
    head = np.r_[0, np.cumsum(size)[:-1]]
    keys = material_key(o['finish'][source[head]])
    used = np.unique(keys)
    for k in used:
        m.materials.append(material(k))
    m.polygons.foreach_set('material_index', np.searchsorted(used, keys).astype('i4'))
    m.update(calc_edges=True)
    f = o['finish'][source]
    a = m.color_attributes.new('finish', 'BYTE_COLOR', 'CORNER')
    c = np.ones((len(f), 4), 'f4')
    c[:, :3] = f[:, :3]/255.
    a.data.foreach_set('color_srgb', c.ravel())
    k = m.attributes.new('code', 'INT', 'CORNER')
    k.data.foreach_set('value', f[:, 3].astype('i4'))
    # Bent surfaces keep their own normals, flat ones need none.
    n = to_blender(o['n'][source])
    face = np.empty(3*len(size), 'f4')
    m.polygons.foreach_get('normal', face)
    bent = np.abs(n-np.repeat(face.reshape(-1, 3), size, 0)).max(initial=0) > .02
    m.polygons.foreach_set('use_smooth', np.full(len(size), bool(bent)))
    if bent:
        m.normals_split_custom_set(n.tolist())
    m['bent'] = bool(bent)
    return m


def arrays(ob, graph=None):
    """What the page needs of an object, with modifiers and transform applied."""
    source = ob.evaluated_get(graph) if graph and ob.modifiers else ob
    m = source.to_mesh() if source is not ob else ob.data
    m.calc_loop_triangles()
    count = len(m.loop_triangles)
    if not count:
        return None
    co = np.empty(3*len(m.vertices), 'f4')
    m.vertices.foreach_get('co', co)
    at = np.empty(len(m.loops), 'i4')
    m.loops.foreach_get('vertex_index', at)
    normal = np.empty(3*len(m.loops), 'f4')
    m.corner_normals.foreach_get('vector', normal)
    tri, poly = np.empty(3*count, 'i4'), np.empty(count, 'i4')
    m.loop_triangles.foreach_get('loops', tri)
    m.loop_triangles.foreach_get('polygon_index', poly)
    w = np.array(ob.matrix_world, 'f8')
    p = co.reshape(-1, 3)[at] @ w[:3, :3].T+w[:3, 3]
    n = normal.reshape(-1, 3) @ np.linalg.inv(w[:3, :3])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    tri = tri.reshape(-1, 3)
    if np.linalg.det(w[:3, :3]) < 0:
        tri = tri[:, ::-1]
    colour = np.ones(4*len(m.loops), 'f4')
    if 'finish' in m.color_attributes and m.color_attributes['finish'].domain == 'CORNER':
        m.color_attributes['finish'].data.foreach_get('color_srgb', colour)
    code = np.zeros(len(m.loops), 'i4')
    if 'code' in m.attributes and m.attributes['code'].domain == 'CORNER':
        m.attributes['code'].data.foreach_get('value', code)
    f = np.c_[np.round(colour.reshape(-1, 4)[:, :3]*255), code].clip(0, 255).astype('u1')
    # A new or repainted face takes its kind from its material.
    slot = np.empty(len(m.polygons), 'i4')
    m.polygons.foreach_get('material_index', slot)
    owner = np.empty(len(m.loops), 'i4')
    start, total = np.empty(len(m.polygons), 'i4'), np.empty(len(m.polygons), 'i4')
    m.polygons.foreach_get('loop_start', start)
    m.polygons.foreach_get('loop_total', total)
    owner[:] = np.repeat(np.arange(len(m.polygons)), total)[np.argsort(np.argsort(np.concatenate([np.arange(s, s+c) for s, c in zip(start, total)])))] if (np.diff(start) < 0).any() else np.repeat(np.arange(len(m.polygons)), total)
    want = np.array([[s.material.get('outer_kind', -1), s.material.get('outer_look', 0)] if s.material else [-1, 0] for s in ob.material_slots] or [[-1, 0]])[np.minimum(slot, max(len(ob.material_slots)-1, 0))][owner]
    have = material_key(f)
    wrong = (want[:, 0] >= 0) & (want[:, 0]*8+want[:, 1] != have)
    if wrong.any():
        k, l = want[wrong, 0], want[wrong, 1]
        g = f[wrong]
        skin = np.isin(k, list(LOOKS))
        for c in range(3):
            g[skin, c] = (g[skin, c] & 254) | (l[skin] >> c & 1)
        g[:, 3] = np.where(k == 16, 18, k)
        f[wrong] = g
    if source is not ob:
        source.to_mesh_clear()
    # Corners with the same place, normal and finish are one again.
    table = np.c_[np.round(p*5000), np.round(n*500), f].astype(np.int64)
    _, first, back = np.unique(table, axis=0, return_index=True, return_inverse=True)
    return dict(xyz=to_web(p[first]).astype('f4'), n=to_web(n[first]).astype('f4'), finish=f[first], tri=back.reshape(-1)[tri].astype('i4'))


def digest(o):
    """Changes with any corner, colour or kind, not with the order of things."""
    if o is None or not len(o['tri']):
        return 'empty'
    c = np.c_[np.round(o['xyz'].astype('f8')*1000), o['finish']].astype(np.int64)[o['tri']]
    # Each triangle starts at its smallest corner.
    code = (c*np.array([1, 7919, 104729, 1299709, 15485863, 32452843, 49979687], np.int64)).sum(2)
    turn = code.argmin(1)
    c = np.stack([c[np.arange(len(c)), (turn+k) % 3] for k in range(3)], 1).reshape(len(c), -1)
    return hashlib.sha1(c[np.lexsort(c.T)].tobytes()).hexdigest()


def read(path):
    with np.load(path) as d:
        return tuple({k: d[f'{key}_{k}'] for k in ('xyz', 'n', 'finish', 'tri')} for key in ('near', 'far'))


def write(path, near, far):
    data = {f'{key}_{k}': o[k] for key, o in (('near', near), ('far', far)) for k in ('xyz', 'n', 'finish', 'tri')}
    np.savez_compressed(path+'.part.npz', **data)
    os.replace(path+'.part.npz', path)


# ---------------------------------------------------------------- street things
def things(folder, group):
    """Instances of the page as objects that share a mesh, in the nearest of their levels."""
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'shore', 'load'))
    import codec
    from mathutils import Matrix, Quaternion
    with open(os.path.join(folder, 'manifest.json')) as f:
        manifest = json.load(f)
    raw, rows = codec.load(os.path.join(folder, 'meshes.bin')), codec.read_rows(codec.load(os.path.join(folder, 'rows.bin')))
    meshes = {}
    for part in manifest['parts']:
        o = codec.read_mesh(raw, part['levels'][0]['record'][0])
        name = 'OUTER thing '+part['name']
        m = bpy.data.meshes.new(name)
        m.from_pydata(to_blender(o['position']).tolist(), [], o['index'].reshape(-1, 3).tolist())
        ink = o['ink']
        colour = m.color_attributes.new('finish', 'BYTE_COLOR', 'POINT')
        c = np.ones((len(ink), 4), 'f4')
        c[:, :3] = ink[:, :3]/255.
        colour.data.foreach_set('color_srgb', c.ravel())
        kinds = ink[o['index'][::3], 3] & 15
        used = np.unique(kinds)
        for k in used:
            m.materials.append(thing_material(codec.MATERIALS[k]))
        m.polygons.foreach_set('material_index', np.searchsorted(used, kinds).astype('i4'))
        m.polygons.foreach_set('use_smooth', np.ones(len(m.polygons), bool))
        m.normals_split_custom_set_from_vertices(to_blender(o['normal']).tolist())
        meshes[part['id']] = m
    turn = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    for i, part in enumerate(rows['part']):
        x, y, z, w = rows['quaternion'][i]
        place = Matrix.LocRotScale((rows['x'][i], rows['y'][i], rows['z'][i]), Quaternion((w, x, y, z)).normalized(), rows['scale'][i])
        ob = bpy.data.objects.new(f"{meshes[int(part)].name} {i:03d}", meshes[int(part)])
        ob.matrix_world = turn @ place @ turn.inverted()
        ob['outer_thing'] = i
        group.objects.link(ob)
    return len(rows['part'])


def thing_material(name):
    m = bpy.data.materials.get('OUTER thing '+name)
    if m:
        return m
    m = bpy.data.materials.new('OUTER thing '+name)
    m.use_nodes = True
    t = m.node_tree
    p, a = t.nodes['Principled BSDF'], t.nodes.new('ShaderNodeVertexColor')
    a.layer_name = 'finish'
    t.links.new(a.outputs[0], p.inputs['Base Color'])
    p.inputs['Metallic'].default_value = .8 if name == 'metal' else 0.
    p.inputs['Roughness'].default_value = {'metal': .4, 'painted': .45, 'lamp': .2}.get(name, .8)
    if name == 'lamp':
        p.inputs['Emission Color'].default_value = (1, .72, .42, 1)
        p.inputs['Emission Strength'].default_value = 0.
    return m


# ---------------------------------------------------------------- the three jobs
def build(package, parts, out, props=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = 'OUTER_'+package.upper()
    scene = bpy.context.scene
    group, far_group = bpy.data.collections.new(name), bpy.data.collections.new(name+'_FAR')
    scene.collection.children.link(group)
    scene.collection.children.link(far_group)
    files = [f for f in sorted(glob.glob(os.path.join(parts, package, '*.npz'))) if not f.endswith('.part.npz')]
    if not files:
        raise SystemExit('No object files in '+os.path.join(parts, package))
    faces = 0
    for path in files:
        ident = os.path.basename(path)[:-4]
        for o, where, end in zip(read(path), (group, far_group), ('', ' far')):
            if not len(o['tri']):
                continue
            m = build_mesh('OUTER '+package+' '+ident+end, o)
            ob = bpy.data.objects.new(m.name, m)
            ob['outer_id'] = ident
            where.objects.link(ob)
            ob['outer_digest'] = digest(arrays(ob))
            faces += len(m.polygons)
    placed = things(props, group) if props else 0
    far_group.hide_render = True
    bpy.context.view_layer.layer_collection.children[far_group.name].hide_viewport = True
    scene.unit_settings.system = 'METRIC'
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, PACKAGES[package]+'.blend')
    bpy.context.preferences.filepaths.save_version = 0
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print(f'{path}: {len(files)} object files, {placed} street things, {len(bpy.data.objects)} objects, {faces:,} faces, {len(bpy.data.materials)} materials, {os.path.getsize(path):,} bytes', flush=True)


def pairs(package):
    out = {}
    name = 'OUTER_'+package.upper()
    for group, key in ((name, 'near'), (name+'_FAR', 'far')):
        for ob in sorted(bpy.data.collections[group].all_objects, key=lambda ob: (len(ob.name), ob.name)):
            if ob.type != 'MESH' or 'outer_thing' in ob:
                continue
            ident = ob.get('outer_id')
            # A copy made with shift D carries the number of its original.
            if ident is None or key in out.get(ident, {}):
                ident = 'new-'+'-'.join(''.join(c if c.isalnum() else ' ' for c in ob.name.lower().removesuffix(' far').removeprefix(f'outer {package} ')).split())
            out.setdefault(ident, {})[key] = ob
    return out


def export(package, parts, prune):
    graph = bpy.context.evaluated_depsgraph_get()
    folder = os.path.join(parts, package)
    found, same, wrote = pairs(package), 0, []
    empty = dict(xyz=np.zeros((0, 3), 'f4'), n=np.zeros((0, 3), 'f4'), finish=np.zeros((0, 4), 'u1'), tri=np.zeros((0, 3), 'i4'))
    for ident, two in sorted(found.items()):
        path = os.path.join(folder, ident+'.npz')
        if 'near' not in two and os.path.exists(path) and len(read(path)[0]['tri']):
            del found[ident]       # deleted, only its shape for the distance is left
            continue
        new = {k: arrays(ob, graph) for k, ob in two.items()}
        changed = {k for k, o in new.items() if digest(o) != two[k].get('outer_digest') or ident != two[k].get('outer_id')}
        if not changed:
            same += 1
            continue
        old = dict(zip(('near', 'far'), read(path))) if os.path.exists(path) else dict(near=empty, far=empty)
        for k in changed:
            old[k] = new[k] or empty
        if changed == {'near'} and len(old['far']['tri']):
            span = [np.r_[old[k]['xyz'].min(0), old[k]['xyz'].max(0)] for k in ('near', 'far')]
            if np.abs(span[0]-span[1]).max() > .5:
                print(f'{ident}: the shape for the distance is still the old one, change "OUTER {package} {ident} far" as well', flush=True)
        if not len(old['far']['tri']):
            old['far'] = old['near']
        write(path, old['near'], old['far'])
        wrote.append(ident)
        print(f'{ident}: {" and ".join(sorted(changed))} written, {len(old["near"]["tri"])} triangles', flush=True)
        for k in changed:
            two[k]['outer_id'], two[k]['outer_digest'] = ident, digest(new[k])
    gone = [i for i in (os.path.basename(f)[:-4] for f in glob.glob(os.path.join(folder, '*.npz'))) if i not in found and not i.endswith('.part')]
    for ident in gone:
        print(f'{ident} is not in the library'+(', file set aside' if prune else ', its file stays (--prune sets it aside)'), flush=True)
        if prune:
            os.replace(os.path.join(folder, ident+'.npz'), os.path.join(folder, ident+'.npz.removed'))
    print(f'{package}: {same} unchanged, {len(wrote)} written, {len(gone)} without an object', flush=True)
    if wrote:
        bpy.ops.wm.save_mainfile(compress=True)


def check(package, parts):
    """Every corner of the object files is where the library has it."""
    worst, count, bad = 0., 0, []
    for ident, two in pairs(package).items():
        old = dict(zip(('near', 'far'), read(os.path.join(parts, package, ident+'.npz'))))
        for k, ob in two.items():
            a, b = arrays(ob), old[k]
            count += 1
            area = lambda o: np.linalg.norm(np.cross(o['xyz'][o['tri'][:, 1]]-o['xyz'][o['tri'][:, 0]], o['xyz'][o['tri'][:, 2]]-o['xyz'][o['tri'][:, 0]]), axis=1).sum()/2
            if abs(area(a)-area(b)) > .002*area(b)+1e-3 or sorted(map(tuple, np.unique(a['finish'], axis=0))) != sorted(map(tuple, np.unique(b['finish'][b['tri']].reshape(-1, 4), axis=0))):
                bad.append(ident+' '+k)
                continue
            p, q = (np.unique(np.round(o['xyz'][o['tri']].reshape(-1, 3).astype('f8'), 3), axis=0) for o in (a, b))
            for u, v in ((p, q), (q, p)):
                for i in range(0, len(u), 2000):
                    worst = max(worst, float(np.sqrt(((u[i:i+2000, None]-v[None])**2).sum(2).min(1)).max()))
    print(f'{package}: {count} meshes compared, corners at most {worst*1000:.1f} mm apart, {len(bad)} with other area or colours {bad[:10]}', flush=True)
    assert not bad and worst < .003


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    package = args[0]
    assert package in PACKAGES, 'Name one of '+', '.join(PACKAGES)
    parts = os.path.abspath(argument(args, '--parts', os.environ.get('OUTER_PARTS', os.path.join(HERE, '..', '..', '..', '..', 'parts'))))
    if '--export' in args:
        export(package, parts, '--prune' in args)
    elif '--check' in args:
        check(package, parts)
    else:
        props = os.path.abspath(argument(args, '--props', os.path.join(HERE, '..', '..', '..', 'public', 'outer', 'props')))
        build(package, parts, os.path.abspath(argument(args, '--out', '.')), props if package == 'edges' and os.path.exists(props) else None)
