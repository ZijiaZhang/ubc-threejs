"""Curbs, walks, drives, garden paths and verges of the outer map as a Blender library.

    blender -b --factory-startup -t 4 -P OuterGround.py -- [--work <folder with near.npz>] [--out <folder>]

Writes OuterGround.blend with the collection OUTER_GROUND: one object per 128 m, a material per kind of ground, colours by eye like in
the page (src/outer-paving.js draws joints, cracks, moss and leaves there; here the materials only have the base colour). `way` (UV map)
is metres along and across, `state` age, litter and moss. The library is for looking and for renders: the source is plan.py and
mesh.py, a hand edit here does not go back into the page. Web metres x east, y up, z south are x, -z, y here.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = {5: ('grass', (.105, .150, .046)), 30: ('street asphalt', (.225, .208, .182)), 31: ('curb', (.262, .238, .196)), 32: ('walk slabs', (.272, .244, .202)),
         33: ('tar drive', (.150, .140, .124)), 34: ('brick', (.310, .235, .180)), 35: ('exposed aggregate', (.300, .260, .205)), 36: ('flagstone', (.175, .186, .188)),
         37: ('soil and bark', (.135, .098, .064)), 38: ('concrete drive', (.315, .300, .272)), 39: ('stepping stones', (.200, .212, .214)), 40: ('iron cover', (.170, .152, .132)), 41: ('grate', (.080, .070, .058)), 42: ('meter lid', (.230, .212, .178)), 43: ('worn paint', (.420, .405, .365))}
TILE = 128


def argument(name, default):
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    return args[args.index(name)+1] if name in args else default


def material(kind):
    name, colour = KINDS[kind]
    m = bpy.data.materials.new('OUTER ground '+name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*colour, 1)
    b.inputs['Roughness'].default_value = .62 if kind == 40 else .88
    m.diffuse_color = (*colour, 1)
    return m


def curbs(d):
    """The runs of curb sections as strips, with the function the packer shares with the page."""
    sys.path[:0] = [HERE, HERE+'/../edges', HERE+'/../load']
    PRO = np.array([[-.004, -.035], [.004, -.020], [.020, -.002], [.135, 0.], [.150, -.07]])
    out, tri, way, n = [], [], [], 0
    for i in np.unique(d['runs'][:, 5]):
        r = d['runs'][d['runs'][:, 5] == i]
        q = r[:, :2]
        t = np.zeros_like(q)
        t[1:-1], t[0], t[-1] = q[2:]-q[:-2], q[1]-q[0], q[-1]-q[-2]
        t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
        side = np.stack([-t[:, 1], t[:, 0]], 1)
        for k, (a, b) in enumerate(PRO):
            y = r[:, 2]-.03 if k == 0 else np.maximum(r[:, 3]+b, r[:, 2]-.03) if k == 1 else r[:, 3]+b
            out.append(np.c_[q[:, 0]+side[:, 0]*a, y, q[:, 1]+side[:, 1]*a])
            way.append(np.c_[r[:, 4], np.full(len(r), k*.04)])
        m = len(r)
        s = (np.arange(m-1)[:, None]+np.arange(4)[None]*m).ravel()+n
        tri.append(np.concatenate([np.stack([s, s+m, s+1], 1), np.stack([s+m, s+m+1, s+1], 1)]))
        n += 5*m
    return np.concatenate(out), np.concatenate(tri), np.concatenate(way)


def main():
    work, out = argument('--work', HERE+'/../../../../c/work'), argument('--out', '.')
    d = dict(np.load(work+'/near.npz'))
    if os.path.exists(work+'/near_big.npz'):               # the big roads of highways.py
        b = dict(np.load(work+'/near_big.npz'))
        b['tri'] = b['tri']+len(d['xyz'])
        b['runs'][:, 5] += d['runs'][:, 5].max()+1
        d = {k: np.concatenate([d[k], b[k]]) for k in d}
    xyz, tri, way = curbs(d)
    p = np.concatenate([d['xyz'], xyz])
    t = np.concatenate([d['tri'], tri+len(d['xyz'])])
    way = np.concatenate([d['way'], way])
    state = np.concatenate([d['state'].astype(float), np.tile([128., 90., 107.], (len(xyz), 1))])/255
    kind = np.concatenate([d['finish'][:, 0], np.full(len(xyz), 31)])[t[:, 0]]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    group = bpy.data.collections.new('OUTER_GROUND')
    bpy.context.scene.collection.children.link(group)
    mats = {k: material(k) for k in KINDS}
    mid = p[t].mean(1)
    cell = np.stack([mid[:, 0]//TILE, mid[:, 2]//TILE], 1).astype(int)
    for i, j in np.unique(cell, axis=0):
        f = np.flatnonzero((cell == (i, j)).all(1))
        used, corner = np.unique(t[f], return_inverse=True)
        corner = corner.reshape(-1, 3)
        q = p[used]
        me = bpy.data.meshes.new(f'Streets {i} {j}')
        me.from_pydata(np.c_[q[:, 0], -q[:, 2], q[:, 1]].tolist(), [], corner.tolist())
        kinds = np.unique(kind[f])
        for k in kinds:
            me.materials.append(mats[int(k)])
        me.polygons.foreach_set('material_index', np.searchsorted(kinds, kind[f]).astype('i4'))
        me.uv_layers.new(name='way').data.foreach_set('uv', way[used][corner.ravel()].astype('f4').ravel())
        a = me.attributes.new('state', 'FLOAT_VECTOR', 'POINT')
        a.data.foreach_set('vector', state[used].astype('f4').ravel())
        me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
        me.update()
        up = np.empty(len(f)*3, 'f4')
        me.polygons.foreach_get('normal', up)
        if (up.reshape(-1, 3)[:, 2] < -.2).mean() > .02:
            print('faces look down in', i, j, (up.reshape(-1, 3)[:, 2] < -.2).mean())
        group.objects.link(bpy.data.objects.new(me.name, me))
    os.makedirs(out, exist_ok=True)
    path = os.path.abspath(os.path.join(out, 'OuterGround.blend'))
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print('OuterGround', len(group.objects), 'objects', len(t), 'faces', os.path.getsize(path), 'bytes', path)


main()
