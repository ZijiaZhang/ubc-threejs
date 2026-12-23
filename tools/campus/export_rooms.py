"""Pack a ground floor built by GroundRooms.py, with its light, for src/rooms.js.

blender -b --factory-startup GroundESB.blend --python-exit-code 1 \
  -P tools/campus/export_rooms.py -- --code ESB --python /path/to/env/python

The second pass runs in the Embree environment of the campus baker. It needs
test-results/gpu-bake/scene (bake_campus.py) for the surroundings, and
Build/Post/GroundShell/<CODE>/faces.npz (OpenGroundShell.py) for the glass.

public/rooms/<code>/ receives
  index.json     draw groups, palettes with material and grain, walking data
  *.bin          delta-coded meshes, the same layout as the museum
  *Sky.bin       sun, evening and night light per vertex (VGI2)
  Views.bin      a small panorama of each space for floors, metal and glass
  Floor.bin      how open the ground floor is just above it, seen from above
  shell.bin      one byte per triangle of the building: 1 pane, 2 hidden
  Shade.bin      what casts the sun's shadows on a phone, see room_casters.py
With --shade only the last one is made, for a package that has its light.
--out takes another folder, for a trial beside the published package.
The byte after each vertex colour holds the light of the lamps, which burn at
any time of day.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SHELL = ROOT.parent/'ubc-blender/UBC_Campus/Build/Post/GroundShell'
FINISHES = ('Surface', 'Alloy', 'Lamp', 'Glass')
FABRIC = ('Structure', 'Backing', 'Stair', 'Core')
UNITS = 4096
LAMP_MAX = 2.
VIEW, VIEW_MAX = 128, 4.    # panoramas: width, brightest stored radiance
STEP = .04          # metres per pixel of the shadows on the ground floor
PANE = 142, 163, 160
SAMPLES = 1536    # an adapted eye sees the noise of a few hundred


def array(data, name, width, dtype='f4'):
    out = np.empty((len(data), width), dtype)
    data.foreach_get(name, out.ravel())
    return out


def extract(code, directory):
    import bpy
    group = bpy.data.collections['GROUND_'+code]
    walk = json.loads(group['walk'])
    x, y = walk['origin']
    centre = np.array([x, walk['floor'], -y])
    rows = []
    for obj in sorted((o for o in group.objects if o.type == 'MESH'), key=lambda o: o.name):
        part, mesh = obj.name.rsplit('_', 1)[1], obj.data
        mesh.calc_loop_triangles()
        matrix = np.array(obj.matrix_world)[[0, 2, 1]]
        matrix[2] *= -1
        axes = matrix[:, :3]
        points = array(mesh.vertices, 'co', 3) @ axes.T+(matrix[:, 3]-centre)
        corner = array(mesh.loop_triangles, 'loops', 3, 'i4')
        assert np.linalg.det(axes) > 0
        finish = [FINISHES.index(m.name.split('| ')[1].split('.')[0]) for m in mesh.materials]
        material = np.array(finish)[array(mesh.loop_triangles, 'material_index', 1, 'i4').ravel()]
        loops = corner.ravel()
        vi = array(mesh.loops, 'vertex_index', 1, 'i4').ravel()[loops]
        normals = array(mesh.corner_normals, 'vector', 3)[loops] @ axes.T
        rgb = array(mesh.color_attributes['Paint'].data, 'color_srgb', 4)[loops, :3]
        # Material number and direction of the grain, see KINDS in RoomKit.py
        kind = array(mesh.attributes['Kind'].data, 'value', 1, 'i4').ravel()[array(mesh.loop_triangles, 'polygon_index', 1, 'i4').ravel()].astype('u1')
        # Furniture and what is above the ground floor take light at fewer points,
        # the sheets behind the shell only at their corners.
        high = points[vi].reshape(-1, 3, 3)[:, :, 1].min(1) > 4.9
        coarse = np.where(high | (part not in FABRIC), 1.8, 1.)*(1e4 if part == 'Backing' else 1)
        rows.append((np.full(len(material), part in FABRIC), coarse, points[vi], normals, np.rint(np.clip(rgb, 0, 1)*255).astype('u1'), material, kind))
    fabric, coarse, points, normals, color, material, kind = (np.concatenate(c) for c in zip(*rows))
    np.savez(directory/'soup.npz', fabric=fabric, coarse=coarse, points=points, normals=normals, color=color, material=material, kind=kind, centre=centre)
    c, s = np.cos(np.radians(walk['turn'])), np.sin(np.radians(walk['turn']))
    lamps = [[c*u-s*v, z, -(s*u+c*v), watts, reach] for u, v, z, watts, reach in json.loads(group['lights'])]
    (directory/'data.json').write_text(json.dumps(dict(walk=walk, lamps=lamps)), encoding='utf8')


def deltas(values):
    delta = np.diff(values.astype('i4').ravel(), prepend=np.int32(0))
    assert delta.min() >= -8388608 and delta.max() <= 8388607
    return delta.astype('<i4').view('u1').reshape(-1, 4)[:, :3].T.tobytes()


def subdivide(soup, limit, thin):
    """Halve long edges until the light at the corners can follow the room.

    Always halving the longest edge at its middle leaves no open joints
    between neighbours. Slender faces only need points along their length.
    """
    out = {k: soup[k].reshape(-1, 3, 3) for k in ('points', 'normals', 'color')}
    out.update({k: soup[k] for k in ('fabric', 'coarse', 'material', 'kind')})
    while True:
        p = out['points']
        edge = np.linalg.norm(p[:, [1, 2, 0]]-p, axis=2)
        longest = edge.max(1)
        height = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1)/np.maximum(longest, 1e-9)
        big = (longest > np.where(height > .15, limit, thin)*out['coarse']) & (out['material'] != 3)
        # Light does not show on what is nearly black.
        big &= out['color'].max((1, 2)) > 32
        if not big.any():
            break
        k, r = edge[big].argmax(1), np.arange(int(big.sum()))
        for name, v in out.items():
            old = v[big]
            if v.ndim == 1:
                out[name] = np.concatenate((v[~big], old, old))
                continue
            a, b, c = (old[r, (k+i) % 3] for i in range(3))
            m = (a.astype('f8')+b)/2
            if name == 'normals':
                m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
            m = m.astype(v.dtype)
            out[name] = np.concatenate((v[~big], np.stack((a, m, c), 1), np.stack((m, b, c), 1)))
    return dict(soup, **{k: v.reshape(-1, 3) if v.ndim == 3 else v for k, v in out.items()})


def index(soup, sel):
    """Unique corners in triangle order. Hard edges and colours stay split."""
    corners = (3*sel[:, None]+[0, 1, 2]).ravel()
    pos = np.rint(soup['points'][corners]*UNITS).astype('i4')
    n = np.rint(soup['normals'][corners]*127).astype('i1')
    color = np.column_stack((soup['color'][corners], np.repeat(soup['kind'][sel], 3)))
    key = np.column_stack((pos.view('u1').reshape(-1, 12), n.view('u1'), color))
    key = np.ascontiguousarray(key).view('V19').ravel()
    _, first, inverse = np.unique(key, return_index=True, return_inverse=True)
    order = np.argsort(first)
    take = first[order]
    tri = np.argsort(order)[inverse].reshape(-1, 3).astype('i4')
    keep = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])
    # Strokes of small print can be finer than the grid of 1/4096 m.
    assert keep.mean() > .97, 'Many triangles lost their corners'
    palette, slot = np.unique(color[take], axis=0, return_inverse=True)
    slot = slot.ravel()
    if len(palette) > 256:
        # One byte holds the colour of a corner. Let the closest neighbours of
        # the same material share one, the rarer takes over the more common.
        use, tone = np.bincount(slot), palette.astype('f8')
        gap = np.sqrt(((tone[:, None, :3]-tone[None, :, :3])**2).sum(2))
        gap[tone[:, None, 3] != tone[None, :, 3]] = np.inf
        np.fill_diagonal(gap, np.inf)
        to, spare, worst = np.arange(len(palette)), len(palette)-256, 0
        for _ in range(spare):
            i, j = np.unravel_index(gap.argmin(), gap.shape)
            worst = max(worst, gap[i, j])
            i, j = (i, j) if use[i] < use[j] else (j, i)
            to[to == i] = j
            use[j] += use[i]
            gap[i], gap[:, i] = np.inf, np.inf
        print(spare, 'colours joined with a neighbour, at most', round(float(worst), 1), 'of 255 apart', flush=True)
        assert worst < 12, 'Too many colours'
        kept, slot = np.unique(to[slot], return_inverse=True)
        palette = palette[kept]
    return dict(pos=pos[take], normal=n[take], tri=tri[keep], palette=palette, slot=slot.ravel().astype('u1'),
                color=palette[slot.ravel(), :3], keep=keep)


def panes(soup, tri, walk, out=None):
    """The building's own glass, drawn with the room and facing the street: out
    has the way out of the building for each pane."""
    a = np.radians(walk['turn'])
    across = np.array([np.cos(a), 0, -np.sin(a)])
    along = np.array([-np.sin(a), 0, -np.cos(a)])
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    size = np.linalg.norm(n, axis=1, keepdims=True)
    tri, n = tri[size[:, 0] > 1e-7], (n/np.maximum(size, 1e-9))[size[:, 0] > 1e-7]
    mid = tri.mean(1)
    if out is not None:
        out = out[size[:, 0] > 1e-7]
        flip = n[:, 0]*out[:, 0]-n[:, 2]*out[:, 1] < -.2
        tri[flip], n[flip] = tri[flip][:, ::-1], -n[flip]
    u0, v0, u1, v1 = walk['zones'][0] if out is None else (0, 0, 0, 0)
    for axis, middle in () if out is not None else ((across, (u0+u1)/2), (along, (v0+v1)/2)):
        # Whichever facade the sheet belongs to, its front is outside.
        side = np.sign(mid @ axis-middle)
        flip = (abs(n @ axis) > .7) & (n @ axis*side < 0)
        tri[flip], n[flip] = tri[flip][:, ::-1], -n[flip]
    count = len(tri)
    soup['points'] = np.concatenate((soup['points'], tri.reshape(-1, 3)))
    soup['normals'] = np.concatenate((soup['normals'], np.repeat(n, 3, 0)))
    soup['color'] = np.concatenate((soup['color'], np.tile(np.array([PANE], 'u1'), (3*count, 1))))
    soup['fabric'] = np.concatenate((soup['fabric'], np.zeros(count, bool)))
    soup['material'] = np.concatenate((soup['material'], np.full(count, 3, soup['material'].dtype)))
    soup['kind'] = np.concatenate((soup['kind'], np.zeros(count, 'u1')))


def replant(p, f, building, trees):
    """Move the faces of campus trees along with their trunks. Whatever stands
    in the crown and is not the building or low on the ground belongs to it."""
    from scipy.spatial import cKDTree
    mid = p[f].mean(1)
    for (x, y, z), root, scale, reach in trees:
        d = np.hypot(mid[:, 0]-x, mid[:, 2]-z)
        ids = np.flatnonzero((d < reach) & (mid[:, 1] > y+np.where(d < .8, .15, 1.6)))
        ids = ids[cKDTree(building.mean(1)).query(mid[ids])[0] > .004]
        used, own = np.unique(f[ids], return_inverse=True)
        f[ids] = len(p)+own.reshape(-1, 3)
        p = np.concatenate((p, ((p[used]-[x, y, z])*scale+root).astype(p.dtype)))
        print('Tree at', round(float(x), 1), round(float(z), 1), len(ids), 'faces moved', flush=True)
    return p, f


def surroundings(centre, radius, drop, new=None, parent=None):
    """Campus faces near the building from the stored bake scene, without drop.
    The triangles new take the colours of the dropped ones they are parts of."""
    from scipy.spatial import cKDTree
    base = ROOT/'test-results/gpu-bake/scene'
    stamp = hashlib.sha256(np.round(drop, 3).tobytes()+(b'' if new is None else np.round(new, 3).tobytes())+repr((radius, centre.tolist(), [(base/(n+'.npy')).stat().st_mtime for n in ('faces', 'xyz', 'palette')])).encode()).hexdigest()[:16]
    saved = ROOT/'test-results/rooms'/f'near-{stamp}.npz'
    if saved.exists():
        d = np.load(saved)
        return d['p'], d['f'], d['tint']
    faces, xyz, palette = (np.load(base/(n+'.npy'), mmap_mode='r') for n in ('faces', 'xyz', 'palette'))
    near = np.hypot(xyz[:, 0]-centre[0], xyz[:, 2]-centre[2]) < radius
    chosen = []
    for i in range(0, len(faces), 8_000_000):
        f = np.asarray(faces[i:i+8_000_000])
        chosen.append(i+np.flatnonzero(near[f].any(1)))
    ids = np.concatenate(chosen)
    f, tint = np.asarray(faces[ids]), np.asarray(palette[ids])
    used, f = np.unique(f, return_inverse=True)
    p, f = np.asarray(xyz[used]), f.reshape(-1, 3)
    mid = p[f].mean(1)
    dist, which = cKDTree(drop.mean(1)).query(mid, distance_upper_bound=.004)
    keep = ~(dist < .004)
    print('Surroundings', len(f), 'faces, opened', int((~keep).sum()), 'of', len(drop), flush=True)
    f, tint, old = f[keep], tint[keep], (tint[~keep], which[~keep])
    if new is not None and len(new):
        colour = np.zeros((len(drop), tint.shape[1]), tint.dtype)
        colour[old[1]] = old[0]
        f = np.concatenate((f, len(p)+np.arange(3*len(new), dtype=f.dtype).reshape(-1, 3)))
        p = np.concatenate((p, new.reshape(-1, 3).astype(p.dtype)))
        tint = np.concatenate((tint, colour[parent]))
    saved.parent.mkdir(parents=True, exist_ok=True)
    np.savez(saved, p=p, f=f, tint=tint)
    return p, f, tint


def sides(world, first, meshes, code, walk, centre, rng):
    """Turn what visitors only ever see from behind, for instance a curved wall
    with its faces listed the wrong way round. It would take the light of the
    dark space behind it. Needs the places found by room-check.mjs."""
    a = np.radians(walk['turn'])
    c, s = np.cos(a), np.sin(a)
    inside = np.array(json.loads((SHELL/code/'stand.json').read_text(encoding='utf8')))+[0, 0, 1.6]
    lo, hi = inside[:, :2].min(0), inside[:, :2].max(0)
    ring = np.stack(np.meshgrid(*(np.arange(l-16, h+16, 2) for l, h in zip(lo, hi))), -1).reshape(-1, 2)
    ring = ring[((ring < lo-3) | (ring > hi+3)).any(1)]
    u, v, z = np.concatenate([inside]+[np.column_stack((ring, np.full(len(ring), h))) for h in (1.6, 4.)]).T
    eyes = (np.column_stack((walk['origin'][0]+c*u-s*v, walk['floor']+z, -walk['origin'][1]-s*u-c*v))-centre).astype('f4')
    # Outside is where the sky is overhead, not the rest of the building.
    sky = world.run(eyes, np.tile(np.array([0, 1, 0], 'f4'), (len(eyes), 1)), output=1)['primID'].astype('i8') < 0
    sky[:len(inside)] = True
    eyes = eyes[sky]
    tri = np.concatenate([m['tri']+o for m, o in zip(meshes, np.cumsum([0]+[len(m['at']) for m in meshes]))])
    normal = np.concatenate([m['facing'] for m in meshes])
    face = normal[tri].mean(1)
    front, back = np.zeros(len(tri)), np.zeros(len(tri))
    for i in range(0, len(eyes), 100):
        p = np.repeat(eyes[i:i+100], 20000, 0)
        d = rng.normal(size=p.shape).astype('f4')
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        hit = world.run(p, d, output=1)['primID'].astype('i8')-first
        d, hit = d[hit >= 0], hit[hit >= 0]
        away = np.einsum('ij,ij->i', d, face[hit]) > 0
        front += np.bincount(hit[~away], minlength=len(tri))
        back += np.bincount(hit[away], minlength=len(tri))
    f, b = (np.bincount(tri.ravel(), np.repeat(q, 3), len(normal)) for q in (front, back))
    turn, at = (b > 5) & (f < .15*b), 0
    for m in meshes:
        t = turn[at:at+len(m['at'])]
        at += len(t)
        m['at'][t] -= .008*m['facing'][t]
        m['facing'][t] = -m['facing'][t]
        print(m['name'], int(t.sum()), 'of', len(t), 'corners seen only from behind', flush=True)


def clear(world, m):
    """Lift points from under mats, inlays and labels, which would leave a dark
    halo around themselves, and turn sheets whose front lies against a wall."""
    gap = world.run(m['at'], m['facing'], query='DISTANCE')
    thin = gap < .035
    m['at'][thin] += m['facing'][thin]*(gap[thin, None]+.004)
    blocked = world.run(m['at'], m['facing'], query='DISTANCE') < .02
    behind = m['at']-.01*m['facing']
    free = blocked & (world.run(behind, -m['facing'], query='DISTANCE') > .3)
    m['at'][free], m['facing'][free] = behind[free], -m['facing'][free]
    print(m['name'], 'lifted', int(thin.sum()), 'turned', int(free.sum()), 'of', len(gap), flush=True)


def lamplight(world, first, meshes, lamps, rng, rays=48):
    """Direct light of the lamps with soft shadows, and three bounces inside."""
    p = np.concatenate([m['at'] for m in meshes])
    n = np.concatenate([m['facing'] for m in meshes])
    direct = np.zeros(len(p), 'f4')
    for x, y, z, watts, reach in lamps:
        d = np.array([x, y, z], 'f4')-p
        d2 = np.einsum('ij,ij->i', d, d)
        ids = np.flatnonzero((d2 < reach*reach) & (np.einsum('ij,ij->i', d, n) > 0))
        soft = 6
        for k in range(soft):
            to = d[ids]+rng.normal(size=(len(ids), 3)).astype('f4')*.07
            size = np.linalg.norm(to, axis=1, keepdims=True)
            to /= size
            hit = world.run(p[ids], to, query='DISTANCE')
            clear = hit > size[:, 0]-.16            # the lamp's own housing
            q = (size[:, 0]**2)
            light = watts/(4*np.pi**2)*np.maximum(0, 1-q/reach**2)**2/(q+1.25)
            down = .3+.7*np.maximum(0, to[:, 1])
            direct[ids] += clear*light*down*np.maximum(0, np.einsum('ij,ij->i', to, n[ids]))/soft
    # Rays from every corner find the faces that pass light on.
    import atlas_trace
    tri = np.concatenate([m['tri']+o for m, o in zip(meshes, np.cumsum([0]+[len(m['at']) for m in meshes]))])
    albedo = np.concatenate([((m['color']/255.)**2.2).mean(1) for m in meshes]).astype('f4')
    prim = np.empty((len(p), rays), 'i4')
    for i in range(0, len(p), 40000):
        s = slice(i, i+40000)
        d = atlas_trace._directions(n[s].astype('f4'), rays, rng).astype('f4')
        hit = world.run(np.repeat(p[s], rays, 0), d, output=1)['primID'].reshape(-1, rays)
        prim[s] = np.where(hit >= first, hit-first, -1)
    total = direct
    for _ in range(3):
        out = np.append((total*albedo)[tri].mean(1), 0)
        total = direct+out[prim].mean(1)
    return total


def footprint(world, walk, rays=96, reach=.75):
    """Seen from above, how open the ground floor is within a hand's breadth of
    its walls and furniture: 252 in the open. The light per vertex is too coarse
    to show where a table leg or a wall meets the floor."""
    corners = np.concatenate([np.reshape(z, (-1, 2)) for z in walk['zones']])
    u0, v0, u1, v1 = *corners.min(0), *corners.max(0)
    wide, deep = int(np.ceil((u1-u0)/STEP)), int(np.ceil((v1-v0)/STEP))
    c, s = np.cos(np.radians(walk['turn'])), np.sin(np.radians(walk['turn']))
    u = u0+(np.arange(wide)+.5)*STEP

    def row(j):
        rng = np.random.default_rng([7, j])
        v = v0+(j+.5)*STEP
        start = np.column_stack((c*u-s*v, np.full(wide, .018), -(s*u+c*v))).astype('f4')
        # Cosine weighted, with a different turn of the same pattern per pixel
        k = (np.arange(rays)+rng.random((wide, 1)))/rays
        a = 2*np.pi*(np.arange(rays)*.61803399+rng.random((wide, 1)))
        r = np.sqrt(k)
        d = np.stack((r*np.cos(a), np.sqrt(1-k), r*np.sin(a)), -1).astype('f4').reshape(-1, 3)
        hit = world.run(np.repeat(start, rays, 0), d, query='DISTANCE').reshape(wide, rays)
        return 1-.8*np.maximum(0, 1-hit/reach).mean(1)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(12) as pool:
        plan = np.stack(list(pool.map(row, range(deep))))
    # Half of the sky is gone beside any wall. The vertices know that already.
    plan = np.clip(plan/.86, 0, 1)
    return [u0, v0, wide, deep, STEP], np.rint(plan*63).astype('u1')*4


def panoramas(tracer, first, meshes, own, walk, rays):
    """What a polished floor or a handrail sees from the middle of each space.

    Four RGBA layers per space, fourth roots of radiance in scene units: day,
    evening, night, and the lamps' light on surfaces. The alpha of the first
    three marks the lenses of the lamps, which have a brightness of their own.
    """
    c, s = np.cos(np.radians(walk['turn'])), np.sin(np.radians(walk['turn']))
    w, h = VIEW, VIEW//2
    colour = np.concatenate([m['color'][m['tri'][:, 0]] for m in meshes])
    albedo = np.where(colour <= 10, colour/255/12.92, ((colour/255+.055)/1.055)**2.4)
    lens = np.concatenate([m['material'] == FINISHES.index('Lamp') for m in meshes])
    offset = np.cumsum([0]+[len(m['pos']) for m in meshes])
    glow = np.concatenate([((own[m['tri']+o]/255.)**2).mean(1) for m, o in zip(meshes, offset)])[:, None]*albedo*[1, .8, .6]
    # src/light.js: colour and strength of the sun, and the sky behind the walls
    key = np.array([[1, .768, .491], [1, .361, .104], [.38, .60, 1.]])*[[6.6], [7.6], [.145]]/np.pi
    sky = np.array([[.30, .46, .70], [.58, .36, .21], [.02, .03, .05]])
    layers = []
    for number, space in enumerate(walk['spaces']):
        u, v, z = space['eye']
        eye = np.array([c*u-s*v, z, -(s*u+c*v)], 'f4')
        y, x = np.mgrid[:h, :w]

        def look(k):
            rng = np.random.default_rng([31, number, k])
            a = ((x+rng.random((h, w)))/w-.5)*2*np.pi
            t = ((y+rng.random((h, w)))/h-.5)*np.pi
            # Panoramas turn with the building: u to the right of the image's middle.
            du, dv, dz = np.cos(t)*np.cos(a), np.cos(t)*np.sin(a), np.sin(t)
            d = np.stack((c*du-s*dv, dz, -(s*du+c*dv)), -1).reshape(-1, 3).astype('f4')
            start = np.repeat(eye[None], len(d), 0)
            dist, energy = tracer.transport.trace(start, d, rng, 400.)
            ids = tracer.world.run(start, d, output=1)['primID']
            image = energy*key
            miss = ids < 0
            image[miss] = sky*np.where(d[miss, 1] > -.02, 1, .2)[:, None, None]
            room = np.flatnonzero(ids >= first)
            lamp, lit = np.zeros((len(d), 3)), np.zeros(len(d))
            lamp[room], lit[room] = glow[ids[room]-first], lens[ids[room]-first]
            image[lit > 0], lamp[lit > 0] = 0, 0
            return image, lamp, lit
        total = [sum(q)/rays for q in zip(*tracer.pool.map(look, range(rays)))]
        code = lambda q: np.rint(np.clip(q/VIEW_MAX, 0, 1)**.25*255).astype('u1')
        mark = np.rint(total[2]*255).astype('u1')
        for k in range(3):
            layers.append(np.column_stack((code(total[0][:, k]), mark)))
        layers.append(np.column_stack((code(total[1]), mark*0)))
        print('View of', space['name'], [np.round(np.median(total[0][:, k], 0), 4).tolist() for k in range(3)], flush=True)
    return b''.join(q.tobytes() for q in layers)


def bake(code, directory, out, samples):
    import atlas_meshes
    import atlas_trace
    from scipy.spatial import cKDTree
    data = json.loads((directory/'data.json').read_text(encoding='utf8'))
    soup = subdivide(dict(np.load(directory/'soup.npz')), 1.3, 4.)
    centre = soup['centre']
    shell = np.load(SHELL/code/'faces.npz')
    theirs = shell['tri'].astype('f8')[:, :, [0, 2, 1]]*[1, 1, -1]
    panes(soup, theirs[shell['panes']]-centre, data['walk'], shell['out'] if 'out' in shell.files else None)
    glass = soup['material'] == 3
    meshes = []
    for name, sel in (('Fabric', soup['fabric'] & ~glass), ('Contents', ~soup['fabric'] & ~glass), ('Glazing', glass)):
        ids = np.flatnonzero(sel)
        ids = ids[np.argsort(soup['material'][ids], kind='stable')]
        m = index(soup, ids)
        m.update(name=name, material=soup['material'][ids][m['keep']])
        xyz, normal, tri = m['pos']/UNITS, m['normal']/127., m['tri']
        # Look from just inside each face. A corner in the angle of a wall and
        # floor would otherwise see neither the room nor the lamps.
        mid, inward, count = xyz[tri].mean(1), np.zeros_like(xyz), np.zeros(len(xyz))
        for i in range(3):
            np.add.at(inward, tri[:, i], mid-xyz[tri[:, i]])
            np.add.at(count, tri[:, i], 1)
        inward /= np.maximum(count, 1)[:, None]
        size = np.linalg.norm(inward, axis=1, keepdims=True)
        m['at'] = (xyz+.004*normal+inward*np.minimum(.4, .05/np.maximum(size, 1e-6))).astype('f4')
        length = np.linalg.norm(normal, axis=1, keepdims=True)
        m['facing'] = np.where(length > .1, normal/np.maximum(length, .1), [0, 1, 0]).astype('f4')
        meshes.append(m)

    # Match the opened faces of the Blender shell with the published building.
    row = next(r for r in atlas_meshes.list_meshes() if r['kind'] == 'building' and r['code'] == code)
    xyz, faces, *_ = atlas_meshes._read(row, False)
    ours = xyz[faces].astype('f8')
    tag = np.zeros(len(faces), 'u1')
    assert len(theirs) == len(ours), 'The shell has changed since the web export'
    state = np.zeros(len(theirs), 'u1')
    state[shell['panes']], state[shell['hidden']] = 1, 2
    # Same corners within a millimetre and the same winding. Both sides of a
    # thin sheet share a centre, so compare several neighbours.
    chosen = np.flatnonzero(state)
    _, near = cKDTree(ours.mean(1)).query(theirs[chosen].mean(1), k=6)
    error = np.stack([np.min([np.abs(ours[near[:, k]][:, turn]-theirs[chosen]).max((1, 2)) for turn in ([0, 1, 2], [1, 2, 0], [2, 0, 1])], 0)
                      for k in range(6)], 1)
    dist, near = error.min(1), near[np.arange(len(near)), error.argmin(1)]
    print('Shell match, worst', round(float(dist.max()), 5), 'm; unique', len(np.unique(near)), 'of', len(chosen), flush=True)
    assert dist.max() < .001 and len(np.unique(near)) == len(chosen)
    tag[near] = state[chosen]
    opened = ours[tag > 0]

    # Terrain and garden walls that give way to the room, see open_ground.py
    import open_ground
    ground = json.loads((SHELL/code/'ground.json').read_text(encoding='utf8'))
    old, new, parent = open_ground.changes(ground)
    p, f, tint = surroundings(centre, 170, np.concatenate((opened, old)), new, len(opened)+parent)
    p, f = replant(p, f, ours, open_ground.crowns(ground))
    solid = [m for m in meshes if m['name'] != 'Glazing']
    lots = [(p, f, tint[:, :4] if tint.shape[1] == 4 else np.column_stack((tint[:, :3], tint[:, 6])))]
    lots[0] = (p-centre.astype('f4'), f, lots[0][2].astype('u1'))
    for m in solid:
        lots.append(((m['pos']/UNITS).astype('f4'), m['tri'], np.column_stack((m['color'][m['tri'][:, 0]], np.zeros(len(m['tri']), 'u1')))))
    first = len(f)
    rng = np.random.default_rng(20)
    out.mkdir(parents=True, exist_ok=True)
    records = []
    with atlas_trace.AtlasTracer(workers=12, meshes=lots) as tracer:
        sides(tracer.world, first, solid, code, data['walk'], centre, rng)
        for m in solid:
            clear(tracer.world, m)
        lamp = lamplight(tracer.world, first, solid, data['lamps'], rng, max(48, min(384, samples//4)))
        floor = np.concatenate([(m['facing'][:, 1] > .9) & (abs(m['pos'][:, 1]) < 40) & ((m['pos'][:, 0] > -22*UNITS) | (code != 'ESB')) for m in solid[:1]]+[np.zeros(len(solid[1]['at']), bool)])
        print('Lamps on the floor', np.round(np.percentile(lamp[floor], [5, 25, 50, 75, 95]), 3), flush=True)
        gain = .5/np.percentile(lamp[floor], 80)
        encoded = np.rint(np.sqrt(np.clip(lamp*gain/LAMP_MAX, 0, 1))*255).astype('u1')
        contact, plan = footprint(tracer.world, data['walk'])
        print('Floor', plan.shape, 'shade', np.percentile(plan, [5, 25, 50]).tolist(), flush=True)
        pictures = panoramas(tracer, first, solid, encoded, data['walk'], max(96, samples*2//3))
        at = 0
        for m in meshes:
            count = len(m['at'])
            if m['name'] == 'Glazing':
                # Panes of the facade mirror the campus outside, partitions the room.
                own = np.where((m['color'] == PANE).all(1), 255, 0).astype('u1')
            else:
                own = encoded[at:at+count]
                at += count
                light = tracer.sample(m['at'], m['facing'], 7, samples)
                relax(light, m)
                # Finer steps in the dark than the atlas has: fourth and square roots.
                sky = np.rint(np.clip(light[:, :1], 0, 1)**.5*255).astype('u1')
                views = [np.column_stack((np.rint(np.clip(light[:, 1+3*k:4+3*k], 0, 1)**.25*255).astype('u1'), sky)) for k in range(3)]
                print(m['name'], 'light', [np.round(np.percentile(light[:, c], [50, 95]), 3).tolist() for c in (0, 1, 4, 7)], flush=True)
            raw = b''.join(deltas(axis) for axis in m['pos'].T)+m['normal'].T.tobytes()+m['slot'].tobytes()+own.tobytes()+deltas(m['tri'])
            digest = hashlib.sha256(raw).digest()
            packets = {m['name']+'.bin': raw}
            record = dict(name=m['name'], file=m['name']+'.bin', triangles=len(m['tri']), vertices=count, palette=m['palette'].tolist(),
                          groups=[[name, int((m['material'] == i).sum())*3] for i, name in enumerate(FINISHES) if (m['material'] == i).any()])
            if m['name'] != 'Glazing':
                record['light'] = m['name']+'Sky.bin'
                packets[record['light']] = b'VGI2'+struct.pack('<II', count, len(m['tri']))+digest+b''.join(v.tobytes() for v in views)
            for name, body in packets.items():
                body = gzip.compress(body, compresslevel=9, mtime=0)
                (out/name).write_bytes(body)
                print(name, len(m['tri']), 'triangles', count, 'vertices', len(body), 'bytes', flush=True)
            records.append(record)
    (out/'Views.bin').write_bytes(gzip.compress(pictures, compresslevel=9, mtime=0))
    (out/'Floor.bin').write_bytes(gzip.compress(plan.tobytes(), compresslevel=9, mtime=0))
    (out/'shell.bin').write_bytes(gzip.compress(tag.tobytes(), compresslevel=9, mtime=0))
    shadows = shade(code, directory, out)
    lo, hi = soup['points'].min(0), soup['points'].max(0)
    (out/'index.json').write_text(json.dumps(dict(
        code=code, uid=row['id'].split('/')[1], origin=centre.tolist(), units=UNITS, lamp=LAMP_MAX, view=[VIEW, VIEW_MAX], contact=contact, triangles=len(tag),
        bounds=np.round([*lo, *hi], 2).tolist(), walk=data['walk'], meshes=records, shade=shadows), separators=(',', ':'))+'\n', encoding='utf8')


def shade(code, directory, out):
    """Pack the shadow casters of a phone, one draw range for each time of day.

    The far mesh of export_buildings.py has the faces above a certain size.
    Its indices follow in that order, so the choice can be repeated here.
    """
    import atlas_meshes
    import atlas_trace
    import room_casters
    soup = np.load(directory/'soup.npz')
    row = next(r for r in atlas_meshes.list_meshes() if r['kind'] == 'building' and r['code'] == code)
    xyz, faces, *_ = atlas_meshes._read(row, False)
    ink = atlas_meshes._vertex_tile(atlas_meshes._data(row))[2][faces[:, 0]]
    shell = xyz[faces].astype('f8')-soup['centre']
    listed = next(r for r in json.loads((ROOT/'public/buildings/index.json').read_text(encoding='utf8')) if r['code'] == code)
    _, area = room_casters.normals(shell)
    coarse = area >= np.minimum(np.where(ink[:, 3] == 1, .09, .32), area.max()*.025)
    assert len(shell) == listed['triangles'] and coarse.sum() == listed['proxy'], 'The distant shell was made differently'
    # Neither opened panes nor clear glass cast a shadow.
    keep = np.frombuffer(gzip.decompress((out/'shell.bin').read_bytes()), 'u1') == 0
    keep[len(keep)-sum(q[1] for q in listed.get('glazing', [])):] = False
    clear = json.loads((ROOT/'src/open-glazing.json').read_text(encoding='utf8')).get(code)
    if clear:
        see = np.isin(ink[:, :3] @ [65536, 256, 1], [int(c, 16) for c in clear['colours']])
        if 'ranges' in clear:
            number = np.arange(len(see))
            see &= np.any([(number >= a) & (number < b) for a, b in clear['ranges'][0]], 0)
        keep &= ~see
    b = atlas_trace.b
    room = soup['points'].reshape(-1, 3, 3)[soup['material'] != 3]
    lists = room_casters.choose(shell[keep], coarse[keep], room, [b.sunlight(*b.LIGHTS[k]) for k in ('sun', 'gold', 'night')])
    pos = np.rint(np.concatenate(lists).reshape(-1, 3)*UNITS).astype('i4')
    pos, tri = np.unique(pos, axis=0, return_inverse=True)
    raw = b''.join(deltas(axis) for axis in pos.T)+bytes(5*len(pos))+deltas(tri.ravel())
    body = gzip.compress(raw, compresslevel=9, mtime=0)
    (out/'Shade.bin').write_bytes(body)
    print('Shade.bin', [len(q) for q in lists], 'triangles', len(pos), 'vertices', len(body), 'bytes', flush=True)
    return dict(file='Shade.bin', triangles=sum(map(len, lists)), vertices=len(pos), palette=[[0, 0, 0]],
                groups=[[k, 3*len(q)] for k, q in zip(('sun', 'gold', 'night'), lists)])


def relax(light, m):
    """Average the noise over connected corners of the same surface.

    The eye forgives soft edges of colour more than of brightness, and few rays
    find the bright garden outside. So the colour is averaged much further.
    """
    tri, corners = m['tri'], m['tri'].ravel()
    degree = np.maximum(np.bincount(corners, minlength=len(light)), 1)
    for k in (1, 4, 7):
        grey = light[:, k:k+3].mean(1)
        tone = light[:, k:k+3].copy()
        for _ in range(12):
            for c in range(3):
                tone[:, c] = np.bincount(corners, np.repeat(tone[tri, c].mean(1), 3), minlength=len(light))/degree
        light[:, k:k+3] = tone*(grey/np.maximum(tone.mean(1), 1e-9))[:, None]
    tri = m['tri']
    corners = tri.ravel()
    degree = np.maximum(np.bincount(corners, minlength=len(light)), 1)
    for _ in range(1):
        for c in range(light.shape[1]):
            mean = light[tri, c].mean(1)
            light[:, c] = .6*light[:, c]+.4*np.bincount(corners, np.repeat(mean, 3), minlength=len(light))/degree


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--code', required=True)
    parser.add_argument('--python', type=Path)
    parser.add_argument('--bake', type=Path)
    parser.add_argument('--shade', action='store_true', help='only the shadow casters of phones')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--samples', type=int, default=SAMPLES, help='fewer for a quick look')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    out = args.out.resolve() if args.out else ROOT/'public/rooms'/args.code.lower()
    if args.bake and args.shade:
        meta = json.loads((out/'index.json').read_text(encoding='utf8'))
        meta['shade'] = shade(args.code, args.bake, out)
        (out/'index.json').write_text(json.dumps(meta, separators=(',', ':'))+'\n', encoding='utf8', newline='\n')
        return
    if args.bake:
        bake(args.code, args.bake, out, args.samples)
        return
    if not args.python:
        parser.error('Use --python to select the Python environment with embreex')
    with tempfile.TemporaryDirectory(prefix='rooms-') as tmp:
        extract(args.code, Path(tmp))
        subprocess.run([str(args.python), '-B', '-X', 'utf8', str(Path(__file__).resolve()), '--code', args.code, '--bake', tmp, '--out', str(out), '--samples', str(args.samples)]+['--shade']*args.shade, check=True)


if __name__ == '__main__':
    main()
