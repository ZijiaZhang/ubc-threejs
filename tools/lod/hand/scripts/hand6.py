# Tools for the far versions made by hand. A script of its own per building starts
# from the automatic far version, takes out what fell apart and puts in few clean faces.
#
#   blender --background --factory-startup --python <CODE>/<CODE>.py -- <far.glb> <near.glb> <out.glb>
#
# All places are those of the site: x, y up, z.
import bpy, bmesh, sys
from mathutils import Vector

args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []


class Face:
    __slots__ = ('p', 'n', 'look', 'ids')

    def __init__(self, p, look, n=None, ids=None):
        self.p, self.look, self.ids = [Vector(q) for q in p], look, ids
        c = (self.p[1]-self.p[0]).cross(self.p[2]-self.p[0])
        flat = c.normalized() if c.length > 0 else Vector((0, 1, 0))
        self.n = [Vector(q) for q in n] if n else [flat]*len(self.p)

    @property
    def flat(self):
        return (self.p[1]-self.p[0]).cross(self.p[2]-self.p[0]).normalized()

    @property
    def area(self):
        return sum((self.p[i]-self.p[0]).cross(self.p[i+1]-self.p[0]).length/2 for i in range(1, len(self.p)-1))

    @property
    def lo(self):
        return Vector([min(q[k] for q in self.p) for k in range(3)])

    @property
    def hi(self):
        return Vector([max(q[k] for q in self.p) for k in range(3)])

    @property
    def middle(self):
        return sum(self.p, Vector((0, 0, 0)))/len(self.p)

    @property
    def kind(self):
        return self.look.split()[0]

    @property
    def ink(self):
        return self.look.split()[1]

    def within(self, box, near=.01):
        return all(box[k]-near <= q[k] <= box[k+3]+near for q in self.p for k in range(3))


def read(file):
    """All triangles of a GLB that tools/lod/glb.mjs wrote."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=file, merge_vertices=False)
    out = []
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        m = o.data
        looks = [x.name for x in m.materials]
        at = [Vector((v.co.x, v.co.z, -v.co.y)) for v in m.vertices]
        normal = [Vector((c.vector.x, c.vector.z, -c.vector.y)) for c in m.corner_normals]
        for f in m.polygons:
            out.append(Face([at[v] for v in f.vertices], looks[f.material_index], [normal[i] for i in f.loop_indices], list(f.vertices)))
    return out


def quad(a, b, c, d, look):
    """Corners against the clock, seen from the front."""
    return [Face([a, b, c, d], look)]


def facing(points, look, towards):
    """A flat face that looks towards a direction, whatever the order of its corners."""
    f = Face(points, look)
    return f if f.flat.dot(Vector(towards)) > 0 else Face(points[::-1], look)


def box(lo, hi, look, leave=''):
    """A box along the axes; leave: sides to leave out, such as '-x+y'."""
    (a, b, c), (d, e, f) = lo, hi
    sides = {'-x': [(a, b, c), (a, b, f), (a, e, f), (a, e, c)], '+x': [(d, b, f), (d, b, c), (d, e, c), (d, e, f)],
             '-y': [(a, b, c), (d, b, c), (d, b, f), (a, b, f)], '+y': [(a, e, f), (d, e, f), (d, e, c), (a, e, c)],
             '-z': [(d, b, c), (a, b, c), (a, e, c), (d, e, c)], '+z': [(a, b, f), (d, b, f), (d, e, f), (a, e, f)]}
    skip = [leave[i:i+2] for i in range(0, len(leave), 2)]
    return [Face(p, look) for k, p in sides.items() if k not in skip]


def beam(a, b, side, up, look, ends=True):
    """A box from a to b; side and up are half its other two edges."""
    a, b, s, u = Vector(a), Vector(b), Vector(side), Vector(up)
    if (b-a).cross(s).dot(u) < 0:
        s = -s
    r = lambda q: [q-s-u, q+s-u, q+s+u, q-s+u]
    A, B = r(a), r(b)
    out = [Face([A[i], A[(i+1) % 4], B[(i+1) % 4], B[i]], look) for i in range(4)]
    if ends:
        out += [Face(A[::-1], look), Face(B, look)]
    middle = (a+b)/2
    return [f if (f.middle-middle).dot(f.flat) > 0 else Face(f.p[::-1], look) for f in out]


def flatten(faces, towards, off=0, count=None, share=None, near=.0015, look=None):
    """The front faces of letters and signs, each cleaned and thinned out: only what
    looks towards the direction, in one plane, off metres before the foremost of it."""
    t = Vector(towards).normalized()
    front = [f for f in faces if f.flat.dot(t) > .95]
    if not front:
        return []
    out = []
    for colour in sorted({f.look for f in front}):
        some = [f for f in front if f.look == colour]
        b = bmesh.new()
        for f in some:
            try:
                b.faces.new([b.verts.new(q) for q in f.p])
            except ValueError:
                pass
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=near)
        bmesh.ops.dissolve_limit(b, angle_limit=.03, verts=b.verts, edges=b.edges, use_dissolve_boundaries=False)
        bmesh.ops.triangulate(b, faces=b.faces)
        m = bpy.data.meshes.new('sign')
        b.to_mesh(m)
        b.free()
        have = len(m.polygons)
        want = count if count else have*share if share else have
        if want < have:
            o = bpy.data.objects.new('sign', m)
            bpy.context.scene.collection.objects.link(o)
            d = o.modifiers.new('less', 'DECIMATE')
            d.ratio = want/have
            m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(o)
        most = max(v.co.dot(t) for v in m.vertices)
        for f in m.polygons:
            p = [m.vertices[v].co.copy() for v in f.vertices]
            p = [q+t*(most+off-q.dot(t)) for q in p]
            if (p[1]-p[0]).cross(p[2]-p[0]).length > 1e-7:
                out.append(facing(p, look or colour, t))
    return out


def linear(c):
    return c**2.2


def save(file, faces, name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    looks, places, points, polygons, normals, of = [], {}, [], [], [], []
    for f in faces:
        if f.look not in looks:
            looks.append(f.look)
        ids = []
        for i, q in enumerate(f.p):
            # Panes keep the corners they had, the rooms behind them ask for that.
            key = ('pane', f.ids[i]) if f.ids and f.kind == 'glass' else (*[round(x, 5) for x in q], f.look, *[round(x, 2) for x in f.n[i]])
            if key not in places:
                places[key] = len(points)
                points.append((q.x, -q.z, q.y))
            ids.append(places[key])
        if len(set(ids)) < len(ids):
            continue
        polygons.append(ids)
        of.append(looks.index(f.look))
        normals += [(n.x, -n.z, n.y) for n in f.n]
    m = bpy.data.meshes.new(name)
    m.from_pydata(points, [], polygons)
    for look in looks:
        a = bpy.data.materials.new(look)
        a.use_nodes = True
        n = a.node_tree.nodes['Principled BSDF']
        ink = [linear(int(look.split()[1][i:i+2], 16)/255) for i in (0, 2, 4)]
        n.inputs['Base Color'].default_value = (*ink, 1)
        n.inputs['Roughness'].default_value = .1 if look.startswith('glass') else .8
        m.materials.append(a)
    m.polygons.foreach_set('material_index', of)
    m.normals_split_custom_set(normals)
    m.update()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    bpy.ops.export_scene.gltf(filepath=file, export_format='GLB', export_yup=True, export_normals=True, export_materials='EXPORT',
                              export_texcoords=False, export_animations=False, export_skins=False, export_morph=False)
    print(name, sum(len(f.p)-2 for f in faces), 'triangles in', file)


def inside(f, q):
    """Whether a point lies in a triangle, seen along its normal."""
    n = f.flat
    return min((f.p[(i+1) % 3]-f.p[i]).cross(q-f.p[i]).dot(n) for i in range(3)) >= -1e-6


class Near:
    """The near version, asked for what lies at a place."""

    def __init__(self, faces, cell=2):
        self.cell, self.grid = cell, {}
        for f in faces:
            lo, hi = f.lo, f.hi
            for x in range(int(lo.x//cell), int(hi.x//cell)+1):
                for z in range(int(lo.z//cell), int(hi.z//cell)+1):
                    self.grid.setdefault((x, z), []).append(f)

    def at(self, q, n, before=.06, after=.12, turn=.97):
        """The foremost of the faces that look the way n does and lie at the place q."""
        best, most = None, -1e9
        for f in self.grid.get((int(q.x//self.cell), int(q.z//self.cell)), []):
            m = f.flat
            if m.dot(n) < turn:
                continue
            h = (f.p[0]-q).dot(m)
            if h > before or h < -after or h < most or not inside(f, q):
                continue
            best, most = f, h
        return best


def run(name, work):
    far, near, out = read(args[0]), read(args[1]), args[2]
    before = len(far)
    done = work(far, near)
    print(name, before, '->', sum(len(f.p)-2 for f in done))
    save(out, done, name)


def pieces(faces, near=500):
    """Faces that hang together by their corners and have one finish."""
    up = list(range(len(faces)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    seen = {}
    for i, f in enumerate(faces):
        for q in f.p:
            k = (round(q.x*near), round(q.y*near), round(q.z*near), f.look)
            if k in seen:
                up[root(i)] = root(seen[k])
            else:
                seen[k] = i
    out = {}
    for i, f in enumerate(faces):
        out.setdefault(root(i), []).append(f)
    return list(out.values())


def span(piece, e):
    d = [q.dot(e) for f in piece for q in f.p]
    return min(d), max(d)


def plate(piece, n, off=0, look=None, wide=0, most=None):
    """One flat face for a bar, a frame or a slat: as large as the piece is, seen along
    n, off metres before the foremost of it. wide: at least so wide and high."""
    n = Vector(n).normalized()
    u = Vector((n.z, 0, -n.x)).normalized() if abs(n.y) < .9 else Vector((1, 0, 0))
    v = n.cross(u)
    (a, b), (c, d), (_, h) = span(piece, u), span(piece, v), span(piece, n)
    if b-a < wide:
        a, b = (a+b-wide)/2, (a+b+wide)/2
    if d-c < wide:
        c, d = (c+d-wide)/2, (c+d+wide)/2
    h = (h if most is None else most)+off
    at = lambda x, y: u*x+v*y+n*h
    return facing([at(a, c), at(b, c), at(b, d), at(a, d)], look or piece[0].look, n)


def slat(piece, n, off=0, look=None, wide=None):
    """The same for a bar that lies aslant: along its longest edge."""
    n = Vector(n).normalized()
    e = max(((f.p[i]-f.p[i-1]) for f in piece for i in range(len(f.p))), key=lambda e: (e-n*e.dot(n)).length)
    e = (e-n*e.dot(n)).normalized()
    v = n.cross(e)
    (a, b), (c, d), (_, h) = span(piece, e), span(piece, v), span(piece, n)
    if wide is not None:
        c, d = (c+d-wide)/2, (c+d+wide)/2
    at = lambda x, y: e*x+v*y+n*(h+off)
    return facing([at(a, c), at(b, c), at(b, d), at(a, d)], look or piece[0].look, n)


def among(faces, box, look=None, near=.02):
    """The faces wholly in a box, of one finish if that is asked for."""
    lo, hi = box[:3], box[3:]
    return [f for f in faces if (look is None or f.look == look) and all(lo[k]-near <= q[k] <= hi[k]+near for q in f.p for k in range(3))]


def letters(near, box, look, n, each=16, off=.02, ink=None):
    """Lettering: of each letter its front, thinned out to so many triangles, in one plane."""
    n, some = Vector(n).normalized(), among(near, box, look)
    parts = [p for p in pieces(some) if len(p) > 3]
    if not parts:
        print('no letters of', look)
        return []
    most, out = max(span(p, n)[1] for p in parts), []
    for p in parts:
        for f in flatten(p, n, 0, each, look=ink):
            h = most+off-f.p[0].dot(n)
            out.append(Face([q+n*h for q in f.p], f.look))
    print(len(parts), 'letters of', look, '->', len(out), 'triangles')
    return out


def thin(faces, count, angle=.12, near=.002):
    """A solid thing with fewer faces: flat parts joined, then thinned out to a number."""
    out = []
    for look in sorted({f.look for f in faces}):
        some, b = [f for f in faces if f.look == look], bmesh.new()
        for f in some:
            b.faces.new([b.verts.new(q) for q in f.p])
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=near)
        bmesh.ops.dissolve_limit(b, angle_limit=angle, verts=b.verts, edges=b.edges, use_dissolve_boundaries=False)
        bmesh.ops.triangulate(b, faces=b.faces)
        m = bpy.data.meshes.new('thing')
        b.to_mesh(m)
        b.free()
        want = count*len(some)/len(faces)
        if want < len(m.polygons):
            o = bpy.data.objects.new('thing', m)
            bpy.context.scene.collection.objects.link(o)
            d = o.modifiers.new('less', 'DECIMATE')
            d.ratio = want/len(m.polygons)
            m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(o)
        out += [Face([m.vertices[v].co.copy() for v in f.vertices], look) for f in m.polygons if f.area > 1e-6]
    return out


def tubes(far, near, box, look, less=.9, wide=None, centre=None, least=0, few=8):
    """Posts and rails that the automatic version left out: each a strip with two sides
    in the plane of its railing. centre: only the side away from there, for the bars
    before a window; least: those at least so long."""
    up, some = Vector((0, 1, 0)), [p for p in pieces(among(near, box, look)) if len(p) >= few]
    have = [f for f in far if f.look.split()[0] == look.split()[0]]
    bars = []
    for p in some:
        e = max(((f.p[i]-f.p[i-1]) for f in ([f for f in p if abs(f.flat.y) < .1] or p) for i in range(len(f.p))), key=lambda e: e.length)
        lo, hi = Vector([min(f.lo[k] for f in p) for k in range(3)]), Vector([max(f.hi[k] for f in p) for k in range(3)])
        # Upright and level bars exactly so: their longest edge is a diagonal.
        e.normalize()
        if abs(e.y) > .98:
            e = Vector((0, 1, 0))
        elif abs(e.y) < .06:
            e = Vector((e.x, 0, e.z)).normalized()
        bars.append((p, e, (lo+hi)/2, lo, hi))
    rails, out, number = [b for b in bars if abs(b[1].y) < .8], [], 0
    for p, e, middle, lo, hi in bars:
        size = (hi-lo).length
        if any((g := f.middle-middle).length < .25*size+.05 and (f.hi-f.lo).length > .5*size and (g-e*g.dot(e)).length < .16
                and min((f.p[i]-f.p[i-1]).length for i in range(len(f.p))) < .25 for f in have):
            continue
        way = e
        if abs(e.y) >= .8 and rails:
            way = min(rails, key=lambda r: ((r[2]-middle).length-(r[4]-r[3]).length/2))[1]
        n = way.cross(up)
        if n.length < .1:
            continue
        n = (n-e*n.dot(e)).normalized()
        if (hi-lo).length < least:
            continue
        if centre and n.dot(middle-Vector(centre)) < 0:
            n = -n
        v = n.cross(e).normalized()
        c, d = span(p, v)
        if d-c > .25:
            print('too wide', round(d-c, 2), len(p), [round(x, 1) for x in (*lo, *hi)])
            continue
        w = max(wide or 0, (d-c)*less)/2
        a, b = span(p, e)
        h = span(p, n)[1] if centre else sum(span(p, n))/2
        at = lambda s, t, k: e*s+v*((c+d)/2+t*w)+n*(h+k)
        for s in (1,) if centre else (1, -1):
            out.append(facing([at(a, -1, s*.008), at(b, -1, s*.008), at(b, 1, s*.008), at(a, 1, s*.008)], look, n*s))
        number += 1
    print(number, 'of', len(some), 'bars of', look)
    return out


def solid(piece, n, count):
    """A thick letter: its front thinned out, the same behind, and one face for every
    edge between them."""
    n = Vector(n).normalized()
    a, b = span(piece, n)
    front, open_ = flatten(piece, n, 0, count), {}
    key = lambda q: tuple(round(x*500) for x in q)
    for f in front:
        for i in range(len(f.p)):
            p, q = f.p[i-1], f.p[i]
            if (key(q), key(p)) in open_:
                del open_[key(q), key(p)]
            else:
                open_[key(p), key(q)] = (p, q)
    out = list(front)+[Face([q-n*(b-a) for q in reversed(f.p)], f.look) for f in front]
    for p, q in open_.values():
        out.append(facing([p, q, q-n*(b-a), p-n*(b-a)], piece[0].look, (q-p).cross(n)))
    return out


def louvres(far, near, dark, bar, high=(.4, .8), wide=(.8, 1.6), old=()):
    """Vents: slats before a dark hole, which the automatic version mixed into one grey.
    The hole becomes dark again, each slat a strip before it. Gives back all faces."""
    bars, out, holes = [p for p in pieces([f for f in near if f.look == bar])], [], []
    up = Vector((0, 1, 0))
    for p in pieces([f for f in near if f.look == dark]):
        lo, hi = Vector([min(f.lo[k] for f in p) for k in range(3)]), Vector([max(f.hi[k] for f in p) for k in range(3)])
        long = Vector((hi.x-lo.x, 0, hi.z-lo.z))
        if len(p) != 12 or not high[0] < hi.y-lo.y < high[1] or not wide[0] < long.length < wide[1]:
            continue
        n = max(p, key=lambda f: f.area*(abs(f.flat.y) < .1)).flat
        mine = [b for b in bars if all(lo[k]-.12 < q[k] < hi[k]+.12 for f in b for q in f.p for k in range(3))]
        if not mine:
            continue
        middle = sum((f.middle for b in mine for f in b), Vector((0, 0, 0)))/sum(len(b) for b in mine)
        if n.dot(middle-(lo+hi)/2) < 0:
            n = -n
        holes.append((n, lo, hi, p, mine))
    gone = 0
    for f in far:
        if any(abs(f.flat.dot(n)) > .9 and all(lo[k]-.1 < f.lo[k] and f.hi[k] < hi[k]+.1 for k in range(3)) for n, lo, hi, _, _ in holes):
            gone += 1
            continue
        out.append(f)
    for n, _, _, p, mine in holes:
        front = max(span(b, n)[1] for b in mine)
        out.append(plate(p, n, max(.0, front-.03-span(p, n)[1]), 'plaster 181b1f' if dark != 'plaster 181b1f' else dark))
        out += [plate(b, n, front-span(b, n)[1]) for b in mine]
    print(len(holes), 'vents,', gone, 'old faces')
    return out
