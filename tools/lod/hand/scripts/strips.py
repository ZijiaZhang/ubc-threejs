# Far versions by hand: what the scripts of the single buildings have in common.
#
# A script starts from the automatic far mesh, takes out what does not fit and puts
# in few clean faces made after the near version: window frames as long strips, one
# bar or mullion through all windows of a facade instead of a piece for each window.
#
#   blender --background --factory-startup --python hand/<CODE>/<CODE>.py -- <near.glb> <far.glb> <out.glb>
#
# Coordinates are those of the game: metres, y up.
import os, re, sys
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

CLASSES = ['plaster', 'glass', 'metal', 'roof', 'masonry', 'timber', 'granite', 'brick']


def arguments():
    return sys.argv[sys.argv.index('--') + 1:]


def linear(byte):
    return (byte / 255) ** 2.2


class Mesh:
    """Triangles with shared corners: points (n,3), corners (t,3), normals (t,3,3), look (t) into names."""

    def __init__(self, points, corners, normals, look, names):
        self.points, self.corners, self.normals, self.look, self.names = points, corners, normals, look, names
        self.refresh()

    def refresh(self):
        p = self.points[self.corners]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        length = np.linalg.norm(n, axis=1)
        self.area = length / 2
        n /= np.maximum(length, 1e-12)[:, None]
        turn = np.einsum('ij,ij->i', n, self.normals.mean(axis=1))
        self.face = np.where(turn[:, None] < 0, -n, n)
        self.p = p
        kind, ink, tag = [], [], []
        for name in self.names:
            word, tone, rest = re.match(r'(\w+) ([0-9a-f]{6})(.*)', name).groups()
            kind.append(CLASSES.index(word))
            ink.append([int(tone[k:k + 2], 16) for k in (0, 2, 4)])
            tag.append(rest.strip())
        self.kinds, self.inks, self.tags = np.array(kind), np.array(ink, float), tag
        self.kind = self.kinds[self.look]
        self.ink = self.inks[self.look]

    def keep(self, mask):
        self.corners, self.normals, self.look = self.corners[mask], self.normals[mask], self.look[mask]
        self.refresh()

    def name(self, word):
        if word not in self.names:
            self.names.append(word)
        return self.names.index(word)

    def paint(self, mask, ink=None, kind=None):
        """Another colour or class for some triangles."""
        for t in np.nonzero(mask)[0]:
            k = CLASSES[self.kind[t]] if kind is None else kind
            c = self.ink[t] if ink is None else ink
            self.look[t] = self.name('%s %02x%02x%02x' % (k, *[int(round(x)) for x in c]))
        self.refresh()

    def add(self, polygons):
        """Flat polygons (points, normal, 'class rrggbb') as fans."""
        points, corners, normals, look = [self.points], [self.corners], [self.normals], [self.look]
        at = len(self.points)
        for q, n, word in polygons:
            q, n = np.asarray(q, float), np.asarray(n, float)
            n = n / np.linalg.norm(n)
            if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), n) < 0:
                q = q[::-1]
            c = [[at, at + i - 1, at + i] for i in range(2, len(q))]
            points.append(q)
            corners.append(np.array(c))
            normals.append(np.tile(n, (len(c), 3, 1)))
            look.append(np.full(len(c), self.name(word)))
            at += len(q)
        self.points, self.corners = np.concatenate(points), np.concatenate(corners)
        self.normals, self.look = np.concatenate(normals), np.concatenate(look)
        self.refresh()

    def tree(self, mask=None):
        corners = self.corners if mask is None else self.corners[mask]
        return BVHTree.FromPolygons([Vector(q) for q in self.points], [tuple(int(k) for k in c) for c in corners], all_triangles=True)


def load(file):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=file)
    points, corners, normals, look, names, at = [], [], [], [], [], 0
    for thing in bpy.context.scene.objects:
        if thing.type != 'MESH':
            continue
        m, n = thing.data, len(thing.data.vertices)
        co, idx, nor, mat = np.empty(3 * n), np.empty(len(m.loops), int), np.empty(3 * len(m.loops)), np.empty(len(m.polygons), int)
        m.vertices.foreach_get('co', co)
        m.loops.foreach_get('vertex_index', idx)
        m.corner_normals.foreach_get('vector', nor)
        m.polygons.foreach_get('material_index', mat)
        co, nor = co.reshape(-1, 3), nor.reshape(-1, 3, 3)
        points.append(np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1))
        normals.append(np.stack([nor[..., 0], nor[..., 2], -nor[..., 1]], 2))
        corners.append(idx.reshape(-1, 3) + at)
        own = []
        for slot in thing.material_slots:
            word = re.sub(r'\.\d+$', '', slot.material.name)
            if word not in names:
                names.append(word)
            own.append(names.index(word))
        look.append(np.array(own)[mat])
        at += n
    mesh = Mesh(np.concatenate(points), np.concatenate(corners), np.concatenate(normals), np.concatenate(look), names)
    # The GLB has the triangles by colour. In their old order they take a third less room when packed.
    side = file[:-4] + '.order'
    if os.path.exists(side):
        old = np.fromfile(side, np.uint32)
        if len(old) == len(mesh.corners):
            mesh.keep(np.argsort(old))
    return mesh


def save(mesh, file, name, grid=64):
    """grid: steps to the metre for everything but the panes; 1.6 cm save a tenth of the bytes."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    points = mesh.points.copy()
    loose = np.setdiff1d(np.unique(mesh.corners), mesh.corners[mesh.kind == 1])
    points[loose] = np.round(points[loose] * grid) / grid
    # Slivers that the grid presses flat or turns over go.
    p = points[mesh.corners]
    turn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    flat = np.linalg.norm(turn, axis=1) < 2e-4
    mesh.keep(~flat & ((turn * mesh.normals.mean(1)).sum(1) > 0) | (mesh.kind == 1))
    used, corners = np.unique(mesh.corners, return_inverse=True)
    corners = corners.reshape(-1, 3)
    p = points[used]
    m = bpy.data.meshes.new(name)
    m.from_pydata(np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).tolist(), [], corners.tolist())
    # One material for each class and the colours at the corners, so that the order stays.
    kinds = [CLASSES[mesh.kinds[k]] + ' ffffff' + (' ' + mesh.tags[k] if mesh.tags[k] else '') for k in range(len(mesh.names))]
    words = list(dict.fromkeys(kinds[k] for k in mesh.look))
    for word in words:
        kind = CLASSES.index(word.split()[0])
        mat = bpy.data.materials.new(word)
        mat.use_nodes = True
        node = mat.node_tree.nodes['Principled BSDF']
        node.inputs['Metallic'].default_value = .5 if kind == 2 else 0
        node.inputs['Roughness'].default_value = .1 if kind == 1 else .8
        tone = mat.node_tree.nodes.new('ShaderNodeVertexColor')
        tone.layer_name = 'Color'
        mat.node_tree.links.new(tone.outputs['Color'], node.inputs['Base Color'])
        m.materials.append(mat)
    slot = np.array([words.index(w) for w in kinds])[mesh.look]
    m.polygons.foreach_set('material_index', slot.astype(np.int32))
    tone = m.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER')
    ink = np.ones((3 * len(corners), 4))
    ink[:, :3] = np.repeat((mesh.ink / 255) ** 2.2, 3, axis=0)
    tone.data.foreach_set('color', ink.ravel())
    n = mesh.normals.reshape(-1, 3)
    n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    m.normals_split_custom_set(np.stack([n[:, 0], -n[:, 2], n[:, 1]], 1).tolist())
    m.update()
    thing = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(thing)
    bpy.ops.export_scene.gltf(filepath=file, export_format='GLB', export_yup=True, export_normals=True, export_texcoords=False,
                              export_materials='EXPORT', export_vertex_color='MATERIAL', export_animations=False, export_skins=False, export_morph=False)
    print(name, len(corners), 'triangles')


def level(values, step):
    """Numbers of groups of values no further than step from the next one."""
    order = np.argsort(values, kind='stable')
    group = np.zeros(len(values), int)
    if len(values):
        group[order] = np.concatenate([[0], np.cumsum(np.diff(values[order]) > step)])
    return group


def ways(turn, area, period, wide=.012, fine=.002):
    """Directions, the heaviest first: a number for each face, and the angle of each number.
    Small faces have rough normals and must not turn the plane of the large ones, and two
    fronts that are nearly parallel stay apart: over twelve metres that makes centimetres."""
    way, angles, size, left = np.full(len(turn), -1), [], [], np.ones(len(turn), bool)
    off = lambda a: abs((turn - a + period / 2) % period - period / 2)
    while left.any():
        i = np.nonzero(left)[0]
        bins, back = np.unique(np.round(turn[i] / fine), return_inverse=True)
        a = bins[np.argmax(np.bincount(back.ravel(), area[i]))] * fine
        close = left & (off(a) <= 1.5 * fine)
        a += np.average((turn[close] - a + period / 2) % period - period / 2, weights=area[close] ** 2)
        much = area[close].sum()
        beside = [k for k, b in enumerate(angles) if abs((a - b + period / 2) % period - period / 2) < wide and size[k] > 30 * much]
        own = left & (close | (off(a) <= 1.75 * fine))
        left &= ~own
        if beside:
            way[own] = min(beside, key=lambda k: abs((a - angles[k] + period / 2) % period - period / 2))
            continue
        way[own] = len(angles)
        angles.append(a)
        size.append(much)
    return way, angles


def rectangles(mesh, mask, thin=.4):
    """Thin flat rectangles by plane, upright ones and undersides: a list of
    (n, right, up, d, 'class rrggbb', [u0 v0 u1 v1] rows)."""
    out = []
    base = mask & (mesh.kind != 1) & (mesh.area > 1e-4)
    for under in (False, True):
        ok = np.nonzero(base & (mesh.face[:, 1] < -.995 if under else abs(mesh.face[:, 1]) < .1))[0]
        if not len(ok):
            continue
        if under:
            # The middle one of the three edges lies along the thing.
            edge = np.stack([mesh.p[ok, (k + 1) % 3] - mesh.p[ok, k] for k in range(3)], 1)
            size = np.linalg.norm(edge, axis=2)
            edge = edge[np.arange(len(ok)), np.argsort(size, axis=1)[:, 1]]
            turn = np.arctan2(edge[:, 0], edge[:, 2]) % (np.pi / 2)
            turn = np.where(turn > np.pi / 2 - .01, 0, turn)
        else:
            turn = np.arctan2(mesh.face[ok, 0], mesh.face[ok, 2])
        way, angles = ways(turn, mesh.area[ok], np.pi / 2 if under else 2 * np.pi)
        for w, t in enumerate(angles):
            some = ok[way == w]
            if under:
                n, right, up = np.array([0., -1, 0]), np.array([np.sin(t), 0, np.cos(t)]), np.array([np.cos(t), 0, -np.sin(t)])
            else:
                n = np.array([np.sin(t), 0, np.cos(t)])
                right, up = np.array([n[2], 0, -n[0]]), np.array([0., 1, 0])
            p = mesh.p[some]
            u, v, d = p @ right, p @ up, p @ n
            u0, u1, v0, v1 = u.min(1), u.max(1), v.min(1), v.max(1)
            # One half of a rectangle that is thin one way.
            half = (abs((u1 - u0) * (v1 - v0) / 2 - mesh.area[some]) < .03 * mesh.area[some] + 2e-4) & (np.minimum(u1 - u0, v1 - v0) < thin) & (np.ptp(d, axis=1) < .01 + .001 * np.hypot(u1 - u0, v1 - v0))
            d = d.mean(1)
            for look in np.unique(mesh.look[some]):
                here = np.nonzero(half & (mesh.look[some] == look))[0]
                if not len(here):
                    continue
                plane = level(d[here], .006)
                for q in range(plane.max() + 1):
                    i = here[plane == q]
                    rect = np.unique(np.round(np.stack([u0[i], v0[i], u1[i], v1[i]], 1), 3), axis=0)
                    out.append((n, right, up, float(d[i].mean()), mesh.names[look], rect))
    return out


def join(rects, covered, near=.02, same=.015):
    """Rectangles that follow each other in one line become one. covered(line, a, b) tells whether
    something stands before the gap from a to b, or the gap may not be closed."""
    out = []
    for along in (0, 1):
        across = 1 - along
        size = rects[:, 2:] - rects[:, :2]
        some = rects[(size[:, along] >= size[:, across]) if along == 0 else (size[:, along] > size[:, across])]
        if not len(some):
            continue
        # Two halves of a frame side by side.
        some = beside(some, along, near)
        line = level(some[:, across], same) * 100000 + level(some[:, across + 2], same)
        for k in np.unique(line):
            r = some[line == k]
            r = r[np.argsort(r[:, along])]
            low, high = np.average(r[:, across]), np.average(r[:, across + 2])
            a, b, seen = r[0, along], r[0, along + 2], r[0, along + 2] - r[0, along]
            for q in r[1:]:
                gap = q[along] - b
                if gap <= near or covered(along, (low + high) / 2, b, q[along]):
                    seen += max(0, q[along + 2] - max(b, q[along]))
                    b = max(b, q[along + 2])
                    continue
                out.append((along, a, b, low, high, seen))
                a, b, seen = q[along], q[along + 2], q[along + 2] - q[along]
            out.append((along, a, b, low, high, seen))
    return out


def beside(rects, along, near):
    across = 1 - along
    ends = level(rects[:, along], .02) * 100000 + level(rects[:, along + 2], .02)
    out = []
    for k in np.unique(ends):
        r = rects[ends == k]
        r = r[np.argsort(r[:, across])]
        now = r[0].copy()
        for q in r[1:]:
            if q[across] - now[across + 2] <= near:
                now[across + 2] = max(now[across + 2], q[across + 2])
                now[along], now[along + 2] = min(now[along], q[along]), max(now[along + 2], q[along + 2])
            else:
                out.append(now)
                now = q.copy()
        out.append(now)
    return np.array(out)


def crossings(tree, near, strips, room=.03):
    """Where a band and a mullion of another colour cross, the one that shows near by comes to the front."""
    groups, raised = {}, 0
    for i, s in enumerate(strips):
        groups.setdefault((tuple(np.round(s[0], 2)), round(s[3] * 4)), []).append(i)
    ink = {}
    for s in strips:
        ink[s[4]] = np.array([int(s[4].split()[1][k:k + 2], 16) for k in (0, 2, 4)])
    for (n, at), own in groups.items():
        near_by = own + groups.get((n, at + 1), []) + groups.get((n, at - 1), [])
        box = np.array([strips[i][5:9] for i in near_by])
        d = np.array([strips[i][3] for i in near_by])
        flat = box[:, 2] - box[:, 0] > box[:, 3] - box[:, 1]
        for i in own:
            s = strips[i]
            if s[7] - s[5] <= s[8] - s[6]:
                continue
            over = np.nonzero(~flat & (box[:, 0] < s[7] - .01) & (box[:, 2] > s[5] + .01) & (box[:, 1] < s[6] + .01) & (box[:, 3] > s[8] - .01) & (abs(d - s[3]) < room))[0]
            over = [k for k in over if abs(ink[strips[near_by[k]][4]] - ink[s[4]]).sum() > 60]
            mine = 0
            some = over[::max(1, len(over) // 4)]
            for k in some:
                u, v = (max(box[k, 0], s[5]) + min(box[k, 2], s[7])) / 2, (s[6] + s[8]) / 2
                hit = tree.ray_cast(Vector(s[1] * u + s[2] * v + s[0] * (s[3] + .25)), Vector(-s[0]), .4)
                mine += hit[0] is not None and abs(near.ink[hit[2]] - ink[s[4]]).sum() < 45
            if some and mine * 2 > len(some):
                strips[i] = s[:3] + (max(s[3], d[over].max() + room),) + s[4:]
                raised += 1
    return raised


def frames(near, far, least=.03, thin=.6, inside=None, before=.6, narrow=.02, looks=None, gap=30, short=.45, near_by=.15, alike=45, eye=60, beams=True, side=.035, cut=0, say=''):
    """Window frames and other thin faces of the near version as strips.
    least: square metres each triangle has to show at the height of the eye, or a function
    of the height; higher up, seen from eye metres away, it has to be larger. inside: a function of the middle and
    the normal of a strip. side: how far beside a strip a bar of the automatic version may lie
    that goes for it. cut: strips are cut where the near version hides them for so many metres
    and the far one does not."""
    mask = np.ones(len(near.area), bool) if looks is None else np.isin(near.look, [i for i, w in enumerate(near.names) if looks(w)])
    tree, strips, dropped = near.tree(), [], np.zeros(len(far.area), bool)
    price_at = least if callable(least) else lambda height: least
    for n, right, up, d, word, rects in rectangles(near, mask, thin):
        under = n[1] < -.5
        if under and not beams:
            continue
        def at(u, v, lift=0.):
            return Vector(right * u + up * v + n * (d + lift))

        ink = np.array([int(word.split()[1][k:k + 2], 16) for k in (0, 2, 4)])

        def covered(along, line, a, b):
            if b - a > gap:
                return False
            if b - a < short:
                return True
            for x in np.arange(a + .04, b, max(.08, (b - a) / 40)):
                u, v = (x, line) if along == 0 else (line, x)
                # Something before it, or something of the same look there: closing the gap does not show.
                hit = tree.ray_cast(at(u, v, before), Vector(-n), before + .5)
                if hit[0] is None or hit[3] < before - near_by or hit[3] > before - .003 and (near.kind[hit[2]] == 1 or abs(near.ink[hit[2]] - ink).sum() > alike):
                    return False
            return True

        for along, a, b, low, high, seen in join(rects, covered):
            wide = high - low
            u0, v0, u1, v1 = (a, low, b, high) if along == 0 else (low, a, high, b)
            middle = np.array(at((u0 + u1) / 2, (v0 + v1) / 2))
            foot = middle[1] if along == 0 or under else v0
            price = 2 * price_at(foot) * (1 + (max(0, foot - 1.6) / eye) ** 2)
            if under:
                price *= 1.5
            # The underside of a window bar is a dark line nobody misses, that of a beam is not.
            if wide < (.12 if under else narrow) or seen * wide < price or inside and not inside(middle, n):
                continue
            # Something else lies before most of it, near by already.
            free = [tree.ray_cast(at(u0 + (u1 - u0) * x, v0 + (v1 - v0) * y, .25), Vector(-n), .247)[0] is None for x, y in ([(k / 24 + .02, .5) for k in range(24)] if along == 0 else [(.5, k / 24 + .02) for k in range(24)])]
            if sum(free) / 24 * (b - a) * wide < price:
                continue
            strips.append((n, right, up, d, word, u0, v0, u1, v1, seen, price))
    raised = crossings(tree, near, strips)
    # What the automatic version has of them already goes.
    small = (far.kind != 1) & (far.area < 3)
    by = {}
    for s in strips:
        by.setdefault((tuple(np.round(s[0], 2)), round(s[3], 1)), []).append(s)
    for t in np.nonzero(small)[0]:
        f, p = far.face[t], far.p[t]
        for (n, d), list_ in by.items():
            if f @ n < .995 or abs((p @ np.array(n)).mean() - d) > .3:
                continue
            for n, right, up, d, word, u0, v0, u1, v1, _, _ in list_:
                e = p @ n
                if abs(e.mean() - d) > side or side > .035 and abs(far.ink[t] - near.inks[near.names.index(word)]).sum() > 90:
                    continue
                u, v, more = p @ right, p @ up, side - .01
                if u.min() > u0 - more and u.max() < u1 + more and v.min() > v0 - more and v.max() < v1 + more:
                    dropped[t] = True
                    break
            if dropped[t]:
                break
    # A strip behind a face of the far version is not to be seen.
    rest = far.tree(~dropped)
    show, lifted = [], 0
    if cut:
        whole, strips = strips, []
        for s in whole:
            n, right, up, d, word, u0, v0, u1, v1, seen, price = s
            along = 0 if u1 - u0 > v1 - v0 else 1
            a, b = (u0, u1) if along == 0 else (v0, v1)
            ink, xs, bad = near.inks[near.names.index(word)], np.arange(a + .02, b, .04), []
            for x in xs:
                u, v = (x, (v0 + v1) / 2) if along == 0 else ((u0 + u1) / 2, x)
                p = Vector(right * u + up * v + n * (d + before))
                hit = tree.ray_cast(p, Vector(-n), before - .004)
                bad.append(hit[0] is not None and abs(near.ink[hit[2]] - ink).sum() > alike and rest.ray_cast(p, Vector(-n), before - .012)[0] is None)
            edge = np.flatnonzero(np.diff(np.concatenate([[0], np.array(bad, int), [0]])))
            start = a
            for i, j in edge.reshape(-1, 2):
                if (j - i) * .04 < cut:
                    continue
                if xs[i] - start > .06:
                    strips.append((n, right, up, d, word, *((start, v0, xs[i] - .02, v1) if along == 0 else (u0, start, u1, xs[i] - .02)), seen, price / 3))
                start = min(b, xs[j - 1] + .02)
            if start == a:
                strips.append(s)
            elif b - start > .06:
                strips.append((n, right, up, d, word, *((start, v0, b, v1) if along == 0 else (u0, start, u1, b)), seen, price / 3))
        cuts = len(strips) - len(whole)
    for s in strips:
        n, right, up, d, word, u0, v0, u1, v1, seen, price = s
        hit = 0
        for k in range(16):
            x = k / 16 + .03
            u, v = (u0 + (u1 - u0) * x, (v0 + v1) / 2) if u1 - u0 > v1 - v0 else ((u0 + u1) / 2, v0 + (v1 - v0) * x)
            hit += rest.ray_cast(Vector(right * u + up * v + n * (d + .4)), Vector(-n), .398)[0] is not None
        if hit < 15 and (1 - hit / 16) * (u1 - u0) * (v1 - v0) >= price * .8:
            # Bars that lie on the pane come far enough before it for the grid of save().
            deep = []
            for k in range(8):
                x = k / 8 + .06
                u, v = (u0 + (u1 - u0) * x, (v0 + v1) / 2) if u1 - u0 > v1 - v0 else ((u0 + u1) / 2, v0 + (v1 - v0) * x)
                back = rest.ray_cast(Vector(right * u + up * v + n * (d + .001)), Vector(-n), .02)
                if back[0] is not None:
                    deep.append(back[3] - .001)
            if deep and min(deep) < .016:
                s = (n, right, up, d + .016 - min(deep), word, u0, v0, u1, v1, seen, price)
                lifted += 1
            show.append(s)
    print(say, len(strips), 'strips,', len(show), 'of them to be seen,', dropped.sum(), 'triangles less,', raised, 'raised,', lifted, 'lifted', *([cuts, 'cuts'] if cut else []))
    far.keep(~dropped)
    show.sort(key=lambda s: (round(s[0][1]), round(np.arctan2(s[0][0], s[0][2]), 2), round(s[7] - s[5], 1), round(s[8] - s[6], 1), round(s[3], 1), round(s[5], 1), s[6]))
    far.add([([right * u + up * v + n * d for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], n, word) for n, right, up, d, word, u0, v0, u1, v1, _, _ in show])
    return show


def repaint(near, far, least=6, reach=1.2, only=None, near_to=60, before=.15, say='repaint'):
    """Walls take the mean colour of what the near version shows where they are to be seen now.
    The automatic version had put the colour of the frames into them. One colour for each
    look and plane, so that no seam appears. before: metres before the wall from where it is
    looked at; larger where the walls of the near version stand before a skin."""
    a, b = near.tree(), far.tree()
    solid = np.nonzero((far.kind != 1) & (far.area > .02) & (np.ones(len(far.area), bool) if only is None else only))[0]
    groups = {}
    for t in solid:
        n = np.round(far.face[t], 1)
        groups.setdefault((far.look[t], *n, round(float(far.p[t].mean(0) @ far.face[t]), 1)), []).append(t)
    rng, change = np.random.default_rng(3), 0
    for key, list_ in groups.items():
        area = far.area[list_]
        total = min(400, max(least * 3, int(area.sum() * 12)))
        pick = rng.choice(len(list_), total, p=area / area.sum())
        r = np.sqrt(rng.random(total))
        s = rng.random(total)
        w = np.stack([1 - r, r * (1 - s), r * s], 1)
        shown = []
        for t, q in zip(np.array(list_)[pick], w):
            n = far.face[t]
            p = q @ far.p[t] + n * .5
            hit = b.ray_cast(Vector(p), Vector(-n), .6)
            if hit[0] is None or hit[3] < .495:
                continue
            # From close by: a window beside a narrow face does not count.
            hit = a.ray_cast(Vector(p + n * (before - .5)), Vector(-n), before + reach)
            if hit[0] is None or near.kind[hit[2]] == 1 or near.face[hit[2]] @ n < 0:
                continue
            shown.append(near.look[hit[2]])
        if len(shown) < least:
            continue
        # The colour most of it has and what is like it, so that trims do not tint the wall.
        looks, count = np.unique(shown, return_counts=True)
        tones, old = near.inks[looks], far.inks[key[0]]
        like = [count[abs(tones - c).sum(1) < near_to].sum() for c in tones]
        same = abs(tones - tones[int(np.argmax(like))]).sum(1) < near_to
        ink = np.round(255 * np.average((tones[same] / 255) ** 2.2, axis=0, weights=count[same]) ** (1 / 2.2))
        if abs(ink - old).sum() < 9:
            continue
        look = far.name('%s %02x%02x%02x%s' % (CLASSES[far.kinds[key[0]]], *[int(x) for x in ink], ' ' + far.tags[key[0]] if far.tags[key[0]] else ''))
        far.look[list_] = look
        change += len(list_)
        far.kinds = np.append(far.kinds, far.kinds[key[0]]) if look >= len(far.kinds) else far.kinds
        if look >= len(far.inks):
            far.inks = np.vstack([far.inks, ink])
            far.tags.append(far.tags[key[0]])
    far.refresh()
    print(say, len(groups), 'faces,', change, 'triangles with another colour')


def report(show):
    """What the strips are: colour, direction, width and length."""
    from collections import Counter
    c, a = Counter(), Counter()
    for n, right, up, d, word, u0, v0, u1, v1, seen, _ in show:
        flat = u1 - u0 > v1 - v0
        wide, long = (v1 - v0, u1 - u0) if flat else (u1 - u0, v1 - v0)
        key = (word, 'under' if n[1] < -.5 else 'flat' if flat else 'up', round(wide, 2), round(long, 1) if long < 3 else int(long))
        c[key] += 1
        a[key] += seen * wide
    for k, x in c.most_common(45):
        print(x, *k, 'area %.1f' % a[k])


def panes(far, gap=.15, say='panes'):
    """See-through panes of a railing that stand in one line become one pane. Those of
    windows stay as they are, each has its room and its light at night."""
    clear = np.array([bool(t) for t in far.tags])[far.look] & (far.kind == 1) & (abs(far.face[:, 1]) < .1)
    ok = np.nonzero(clear)[0]
    if not len(ok):
        return
    turn = np.arctan2(far.face[ok, 0], far.face[ok, 2])
    way, angles = ways(turn, far.area[ok], 2 * np.pi)
    gone, new = np.zeros(len(far.area), bool), []
    for w, t in enumerate(angles):
        some = ok[way == w]
        n = np.array([np.sin(t), 0, np.cos(t)])
        right, up = np.array([n[2], 0, -n[0]]), np.array([0., 1, 0])
        p = far.p[some]
        u, v, d = p @ right, p[..., 1], p @ n
        box = np.stack([u.min(1), v.min(1), u.max(1), v.max(1)], 1)
        half = (abs((box[:, 2] - box[:, 0]) * (box[:, 3] - box[:, 1]) / 2 - far.area[some]) < .03 * far.area[some] + 2e-4) & (np.ptp(d, axis=1) < .01)
        d = d.mean(1)
        for look in np.unique(far.look[some]):
            here = np.nonzero(half & (far.look[some] == look))[0]
            if not len(here):
                continue
            plane = level(d[here], .008)
            for q in range(plane.max() + 1):
                i = here[plane == q]
                rect, back = np.unique(np.round(box[i], 2), axis=0, return_inverse=True)
                line = level(rect[:, 1], .015) * 100000 + level(rect[:, 3], .015)
                for k in np.unique(line):
                    r = np.nonzero(line == k)[0]
                    r = r[np.argsort(rect[r, 0])]
                    runs = [[r[0]]]
                    for a in r[1:]:
                        if rect[a, 0] - max(rect[b, 2] for b in runs[-1]) <= gap:
                            runs[-1].append(a)
                        else:
                            runs.append([a])
                    for run in runs:
                        if len(run) < 2:
                            continue
                        gone[some[i[np.isin(back.ravel(), run)]]] = True
                        u0, v0, u1, v1 = *rect[run, :2].min(0), *rect[run, 2:].max(0)
                        at = d[i].mean()
                        new.append(([right * x + up * y + n * at for x, y in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], n, far.names[look]))
    far.keep(~gone)
    far.add(new)
    print(say, gone.sum(), 'triangles of railings in', len(new), 'panes')


def openings(near, far, ink, step=.05, say='openings'):
    """A dark skin behind a wall shows through its joints as black lines and slivers. It gets
    the colour of the wall, and the doors that it was seen through become faces of their own."""
    tree = near.tree()
    skin = np.nonzero((abs(far.ink - ink).sum(1) < 12) & (far.area > 8) & (abs(far.face[:, 1]) < .1))[0]
    planes, new, tones = {}, [], {}
    for t in skin:
        n = far.face[t]
        planes.setdefault((*np.round(n, 2), round(float(far.p[t].mean(0) @ n), 1)), []).append(t)
    for list_ in planes.values():
        n = far.face[list_[0]] * [1, 0, 1]
        n /= np.linalg.norm(n)
        right, p = np.array([n[2], 0, -n[0]]), far.p[list_]
        u, v, d = p @ right, p[..., 1], float((p @ n).mean())
        us, vs = np.arange(u.min() + step / 2, u.max(), step), np.arange(v.min() + step / 2, v.max(), step)
        dark, around = np.zeros((len(vs), len(us)), bool), []
        for j, y in enumerate(vs):
            for i, x in enumerate(us):
                hit = tree.ray_cast(Vector(right * x + n * (d + .5) + np.array([0, y, 0])), Vector(-n), .56)
                if hit[0] is None:
                    continue
                dark[j, i] = abs(near.ink[hit[2]] - ink).sum() < 12
                if not dark[j, i] and near.kind[hit[2]] != 1:
                    around.append(near.look[hit[2]])
        if not around:
            continue
        # Runs of dark columns are the doors.
        tall = dark.sum(0) * step > 1.2
        edge = np.flatnonzero(np.diff(np.concatenate([[0], tall.astype(int), [0]])))
        for a, b in edge.reshape(-1, 2):
            if (b - a) * step < .4:
                continue
            rows = np.flatnonzero(dark[:, a:b].mean(1) > .6)
            x0, x1, y0, y1 = us[a] - step / 2, us[b - 1] + step / 2, vs[rows[0]] - step / 2, vs[rows[-1]] + step / 2
            # In front of the skin, still behind the wall.
            new.append(([right * x + n * (d + .02) + np.array([0, y, 0]) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], n, 'plaster %02x%02x%02x' % tuple(int(x) for x in ink)))
        looks, count = np.unique(around, return_counts=True)
        tone = 255 * np.average((near.inks[looks] / 255) ** 2.2, axis=0, weights=count) ** (1 / 2.2)
        mask = np.zeros(len(far.area), bool)
        mask[list_] = True
        far.paint(mask, tone)
    far.add(new)
    print(say, len(planes), 'skins,', len(new), 'doors')
