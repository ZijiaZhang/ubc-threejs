"""The ground of the Point Grey beaches as a Blender module: SHORE_GROUND in ShoreGround.blend.

Blender 4.5 --background --factory-startup -t 4 -P tools/shore/ground/ShoreGround.py -- <public/shore/ground> <ShoreGround.blend> [picture.png]

Reads the tiles of the page (level 0, and level 1 where there is only sea), so both worlds have the same surface.
One mesh per 128 m tile, in campus metres (x east, y north, z up). Under water the mesh is the sea bed; the sea is
a plane of its own at 0, with a dark floor below the last tiles. Colour attribute `Shore`: on land forest floor, cobble, bare bank, litter; in the sea depth/4,
cobble, bank, litter. `Trod` is the trodden share (trail in the wood, bare earth in the lawn), `Sky` the baked daylight."""
from pathlib import Path
import gzip, struct, sys
import bpy, numpy as np

TILE = 128
KIND = {9: 'Shore Beach and bank', 19: 'Shore Sea bed', 0: 'Shore Rough grass', 1: 'Shore Wood grass', 5: 'Shore Lawn', 2: 'Shore Meadow', 10: 'Shore Gravel path', 15: 'Shore Asphalt'}


def piece(b, start=0):
    """One piece of pack.py: corners, normals, kinds, weights, sky light and faces."""
    magic, n, m, far, exact, i, j = struct.unpack_from('<5I2h', b, start)
    assert magic == 0x31474853
    at = start+24
    def plane(k=1, wide=False):
        nonlocal at
        raw = np.frombuffer(b, 'u1', n*(2 if wide else 1), at); at += len(raw)
        if wide:
            z = raw[:n].astype('i4') | raw[n:].astype('i4') << 8
            return np.cumsum((z >> 1) ^ -(z & 1))
        return np.cumsum(raw, dtype='i8').astype('u1')
    x, y, z = (plane(wide=True) for _ in range(3))
    xyz = np.stack([x*.01+i*TILE, y*.005, z*.01+j*TILE], 1)
    at += 2*n
    finish = np.stack([plane(), plane()], 1); shore = np.stack([plane() for _ in range(4)], 1); sky = plane()
    at += 13*n; at += (start-at) & 3
    num = np.frombuffer(b, '<u4', exact, at); at += 4*exact
    xyz[num] = np.frombuffer(b, '<f4', 3*exact, at).reshape(-1, 3); at += 12*exact
    code = np.frombuffer(b, 'u1', m, at).reshape(3, -1).T.ravel(); at += m
    back = np.frombuffer(b, 'u1', 2*far, at); back = back[:far].astype('i4') | back[far:].astype('i4') << 8
    index = np.zeros(m, 'i4'); top = out = 0
    for c, v in enumerate(code.tolist()):
        if v == 0: index[c] = top; top += 1
        elif v < 255: index[c] = index[c-v]
        else: index[c] = top-back[out]; out += 1
    return i, j, xyz, finish, shore, sky, index.reshape(-1, 3)


def tiles(folder):
    have = set()
    for f in sorted((folder/'0').glob('*.bin')):
        q = piece(gzip.decompress(f.read_bytes())); have.add(q[:2]); yield q
    for f in sorted((folder/'1').glob('*.bin')):
        b = gzip.decompress(f.read_bytes()); k = struct.unpack_from('<I', b)[0]
        for a in range(k):
            q = piece(b, struct.unpack_from('<I', b, 4+8*a)[0])
            if q[:2] not in have: yield q


# ---- materials: procedural, in the colours of the page
class Nodes:
    def __init__(s, name, rough=.9):
        s.m = bpy.data.materials.get(name) or bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear()
        s.out = s.t.nodes.new('ShaderNodeOutputMaterial'); s.b = s.t.nodes.new('ShaderNodeBsdfPrincipled'); s.b.inputs['Roughness'].default_value = rough
        s.b.inputs['Specular IOR Level'].default_value = .25; s.t.links.new(s.b.outputs[0], s.out.inputs[0]); s.p = s.t.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    def put(s, socket, v):
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, socket)
        else: socket.default_value = v
    def attr(s, name, part='Color'):
        a = s.t.nodes.new('ShaderNodeAttribute'); a.attribute_name = name; return a.outputs[part]
    def split(s, c): q = s.t.nodes.new('ShaderNodeSeparateColor'); s.put(q.inputs[0], c); return q.outputs
    def math(s, op, a, b=0., c=0.):
        q = s.t.nodes.new('ShaderNodeMath'); q.operation = op
        for k, v in enumerate((a, b, c)): s.put(q.inputs[k], v)
        return q.outputs[0]
    def ramp(s, v, lo, hi):
        q = s.t.nodes.new('ShaderNodeMapRange'); q.interpolation_type = 'SMOOTHSTEP'
        for k, w in enumerate((v, lo, hi)): s.put(q.inputs[k], w)
        return q.outputs[0]
    def stretch(s, scale):
        q = s.t.nodes.new('ShaderNodeVectorMath'); q.operation = 'MULTIPLY'; s.put(q.inputs[0], s.p); q.inputs[1].default_value = scale; return q.outputs[0]
    def noise(s, scale, detail=4., at=None):
        q = s.t.nodes.new('ShaderNodeTexNoise'); s.put(q.inputs['Vector'], at or s.p); q.inputs['Scale'].default_value = scale; q.inputs['Detail'].default_value = detail; return q.outputs[0]
    def mix(s, f, a, b):
        q = s.t.nodes.new('ShaderNodeMix'); q.data_type = 'RGBA'; s.put(q.inputs[0], f)
        for k, v in ((6, a), (7, b)): s.put(q.inputs[k], (*v, 1.) if isinstance(v, tuple) else v)
        return q.outputs[2]
    def bump(s, h, dist=.03, strength=.6):
        q = s.t.nodes.new('ShaderNodeBump'); q.inputs['Strength'].default_value = strength; q.inputs['Distance'].default_value = dist; s.put(q.inputs['Height'], h); s.t.links.new(q.outputs[0], s.b.inputs['Normal'])
    def stones(s, scale):
        """Cobbles: (colour, gap 0..1, dome)."""
        q = s.t.nodes.new('ShaderNodeTexVoronoi'); s.put(q.inputs['Vector'], s.p); q.inputs['Scale'].default_value = scale; e = s.t.nodes.new('ShaderNodeTexVoronoi'); e.feature = 'DISTANCE_TO_EDGE'; s.put(e.inputs['Vector'], s.p); e.inputs['Scale'].default_value = scale
        r = s.split(q.outputs['Color']); c = s.mix(r[0], (.075, .078, .082), (.33, .32, .29)); c = s.mix(s.ramp(r[1], .78, .82), c, (.30, .17, .11)); return c, s.ramp(e.outputs[0], .03, .10), s.math('MULTIPLY', q.outputs['Distance'], -1.)
    def colour(s, c): s.put(s.b.inputs['Base Color'], c); return s.m


def beach(name, sea):
    n = Nodes(name); q = n.split(n.attr('Shore')); litter = n.attr('Shore', 'Alpha'); z = n.t.nodes.new('ShaderNodeSeparateXYZ'); n.put(z.inputs[0], n.p); h = z.outputs[2]
    grain, patch, big = n.noise(38., 6.), n.noise(1.7), n.noise(.21)
    sand = n.mix(grain, (.235, .185, .130), (.42, .345, .255)); sand = n.mix(n.ramp(h, 2.1, .3), sand, (.115, .088, .062))                # wet towards the water
    stone, gap, dome = n.stones(8.5); cob = n.ramp(n.math('ADD', q[1], n.math('MULTIPLY_ADD', patch, .5, -.25)), .38, .62); c = n.mix(n.math('MULTIPLY', cob, gap), sand, stone)
    # beds of the bank: thin, nearly level, brown and grey over cream
    bed = n.noise(1., 5., n.stretch((.035, .05, 7.))); streak = n.noise(1., 4., n.stretch((2.2, 2.2, .12))); bank = n.mix(bed, (.20, .150, .095), (.43, .355, .255)); bank = n.mix(n.math('MULTIPLY', n.ramp(n.noise(1., 3., n.stretch((.012, .015, .75))), .47, .60), .55), bank, (.150, .105, .066)); bank = n.mix(n.ramp(streak, .56, .74), bank, (.27, .155, .070))
    c = n.mix(n.ramp(q[2], .32, .6), c, bank)
    if not sea:
        leaf = n.mix(n.noise(16., 5.), (.012, .008, .005), (.070, .043, .022)); leaf = n.mix(n.ramp(n.noise(2.1, 6.), .56, .68), leaf, (.022, .040, .010)); trail = n.mix(grain, (.085, .062, .042), (.19, .145, .10))
        leaf = n.mix(n.ramp(n.math('ADD', n.attr('Trod', 'Fac'), n.math('MULTIPLY_ADD', patch, .3, -.15)), .42, .66), leaf, trail); c = n.mix(n.ramp(n.math('ADD', q[0], n.math('MULTIPLY_ADD', patch, .5, -.25)), .38, .60), c, leaf)
    else: c = n.mix(n.ramp(q[0], .04, .80), n.mix(.3, c, (.045, .06, .055)), (.012, .030, .034))        # the deeper, the less comes back
    c = n.mix(n.math('MULTIPLY', n.ramp(litter, .35, .8), n.ramp(n.noise(9., 5., n.stretch((1., 2.4, 1.))), .56, .66)), c, (.035, .026, .015))
    n.bump(n.math('ADD', n.math('MULTIPLY', n.math('MULTIPLY', cob, gap), n.math('MULTIPLY_ADD', dome, 1., 1.)), n.math('MULTIPLY', n.math('ADD', grain, patch), .35)), .04); return n.colour(c)


def grass(name, a, b, dry):
    n = Nodes(name); f = n.noise(46., 6.); c = n.mix(f, a, b); c = n.mix(n.math('MULTIPLY', n.ramp(n.math('MULTIPLY_ADD', f, .25, n.math('MULTIPLY', n.noise(.33, 5.), .75)), .44, .84), .6), c, dry); c = n.mix(n.ramp(n.math('ADD', n.attr('Trod', 'Fac'), n.math('MULTIPLY_ADD', f, .4, -.2)), .5, .8), c, (.105, .075, .045)); n.bump(f, .05, .8); return n.colour(c)


def flat(name, a, b, scale, rough):
    n = Nodes(name, rough); f = n.noise(scale, 6.); c = n.mix(f, a, b); c = n.mix(n.math('MULTIPLY', n.ramp(n.noise(.4, 5.), .5, .7), .5), c, tuple(.72*v for v in a)); n.bump(f, .015, .5); return n.colour(c)


def sea():
    n = Nodes('Shore Sea', .06); n.b.inputs['Transmission Weight'].default_value = 1.; n.b.inputs['IOR'].default_value = 1.333; n.put(n.b.inputs['Base Color'], (.55, .72, .70, 1.)); n.bump(n.math('ADD', n.noise(.9, 5.), n.math('MULTIPLY', n.noise(.13, 3.), 2.)), .10, .5)
    # shadows and light pass to the bed
    t = n.t.nodes.new('ShaderNodeBsdfTransparent'); p = n.t.nodes.new('ShaderNodeLightPath'); m = n.t.nodes.new('ShaderNodeMixShader'); n.t.links.new(p.outputs['Is Shadow Ray'], m.inputs[0]); n.t.links.new(n.b.outputs[0], m.inputs[1]); n.t.links.new(t.outputs[0], m.inputs[2]); n.t.links.new(m.outputs[0], n.out.inputs[0]); return n.m


def build(folder, target, picture=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    group = bpy.data.collections.new('SHORE_GROUND'); bpy.context.scene.collection.children.link(group)
    mats = {9: beach(KIND[9], False), 19: beach(KIND[19], True), 0: grass(KIND[0], (.055, .068, .022), (.17, .155, .062), (.27, .20, .095)), 1: grass(KIND[1], (.030, .050, .014), (.095, .115, .038), (.12, .095, .045)), 5: grass(KIND[5], (.028, .060, .014), (.095, .145, .040), (.165, .160, .062)), 2: grass(KIND[2], (.035, .055, .016), (.13, .125, .045), (.20, .165, .075)),
            10: flat(KIND[10], (.30, .275, .24), (.47, .44, .395), 60., .95), 15: flat(KIND[15], (.052, .052, .054), (.11, .108, .104), 90., .85)}
    slots = list(mats); total = 0; area = 0.
    for i, j, xyz, finish, shore, sky, tri in tiles(folder):
        kind = finish[tri[:, 0], 0]; y = np.where(finish[:, 0] == 19, -4*shore[:, 0]/255., xyz[:, 1]); shore = shore.copy()
        me = bpy.data.meshes.new(f'Shore {i} {j}'); me.vertices.add(len(xyz)); me.vertices.foreach_set('co', np.stack([xyz[:, 0], -xyz[:, 2], y], 1).astype('f4').ravel())
        me.loops.add(tri.size); me.loops.foreach_set('vertex_index', tri.ravel()); me.polygons.add(len(tri)); me.polygons.foreach_set('loop_start', np.arange(0, tri.size, 3)); me.polygons.foreach_set('loop_total', np.full(len(tri), 3))
        used = [k for k in slots if (kind == k).any()]
        for k in used: me.materials.append(mats[k])
        me.polygons.foreach_set('material_index', np.array([used.index(k) for k in kind], 'i4')); me.polygons.foreach_set('use_smooth', np.ones(len(tri), bool))
        me.color_attributes.new('Shore', 'BYTE_COLOR', 'POINT')
        lin = shore/255.; me.color_attributes['Shore'].data.foreach_set('color', lin.astype('f4').ravel())
        a = me.attributes.new('Trod', 'FLOAT', 'POINT'); a.data.foreach_set('value', (finish[:, 1]/255.).astype('f4')); a = me.attributes.new('Sky', 'FLOAT', 'POINT'); a.data.foreach_set('value', (sky/255.).astype('f4'))
        me.update(calc_edges=True); me.validate(); ob = bpy.data.objects.new(me.name, me); group.objects.link(ob); total += len(tri)
    # corners two tiles share: join the normals by marking nothing, they are close enough; the sea is one sheet
    co = np.concatenate([np.array([v.co[:] for v in (o.data.vertices[0], o.data.vertices[-1])]) for o in group.objects]); x0, y0 = co.min(0)[:2]-90; x1, y1 = co.max(0)[:2]+90
    me = bpy.data.meshes.new('Shore Sea'); me.from_pydata([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [], [(0, 1, 2, 3)]); me.materials.append(sea()); group.objects.link(bpy.data.objects.new('Shore Sea', me))
    # below the last tiles, so that the clear water does not end over nothing
    n = Nodes('Shore Sea floor'); me = bpy.data.meshes.new('Shore Sea floor'); me.from_pydata([(x0, y0, -3.7), (x1, y0, -3.7), (x1, y1, -3.7), (x0, y1, -3.7)], [], [(0, 1, 2, 3)]); me.materials.append(n.colour((.012, .030, .034, 1.))); group.objects.link(bpy.data.objects.new('Shore Sea floor', me))
    bpy.data.orphans_purge(do_recursive=True); bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    print('SHORE_GROUND', len(group.objects), 'objects', total, 'triangles', round(Path(target).stat().st_size/1e6, 1), 'MB', flush=True)
    if picture: look(picture)


def look(picture):
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 16; s.cycles.use_denoising = True; s.render.resolution_x, s.render.resolution_y = 800, 450; s.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('Sky'); s.world = w; w.use_nodes = True; k = w.node_tree.nodes.new('ShaderNodeTexSky'); k.sun_elevation = .75; k.sun_rotation = -2.2; k.sun_intensity = .45; w.node_tree.links.new(k.outputs[0], w.node_tree.nodes['Background'].inputs[0]); w.node_tree.nodes['Background'].inputs[1].default_value = .13
    for name, at, to in (('cliff', (-812, -175, 3.2), (-715, -110, 17)), ('banks', (1480, 1390, 26), (1700, 1290, 2)), ('wreck', (-900, -330, 90), (-640, -560, 0))):
        c = bpy.data.cameras.new(name); c.lens = 24; c.clip_end = 6000; o = bpy.data.objects.new(name, c); s.collection.objects.link(o); import mathutils; o.location = at; o.rotation_euler = (mathutils.Vector(to)-mathutils.Vector(at)).to_track_quat('-Z', 'Y').to_euler(); s.camera = o; s.render.filepath = str(Path(picture).with_name(Path(picture).stem+'-'+name+'.png')); bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; build(Path(a[0]), a[1], a[2] if len(a) > 2 else None)
