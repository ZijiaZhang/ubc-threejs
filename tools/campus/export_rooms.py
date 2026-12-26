"""Pack a ground floor built by GroundRooms.py, with its light, for src/rooms.js.

blender -b --factory-startup GroundESB.blend --python-exit-code 1 \
  -P tools/campus/export_rooms.py -- --code ESB --python /path/to/env/python

The second pass runs in the Embree environment of the campus baker, and on the
graphics card if NVIDIA Warp is there too. It needs test-results/gpu-bake/scene
(bake_campus.py) for the surroundings, and Build/Post/GroundShell/<CODE>/ for
the glass and the places where visitors stand (OpenGroundShell.py).

public/rooms/<code>/ receives
  index.json     draw groups, palettes with material and grain, walking data
  *.bin          delta-coded meshes, the same layout as the museum. Plain has
                 page, gain and place of its flat faces on the light pages
  Light*.bin     sun, evening, night and lamps on these pages, *S.bin at half the
                 size for phones: WebP, per page the light and then the share of
                 the sky or the contact, with the tilt of the light
  Fabric*.bin    sun, evening and night light at the corners of all else (VGI3),
  Contents*.bin  a visitor loads one of the three
  Views.bin      a small panorama of each space for floors, metal and glass
  shell.bin      one byte per triangle of the building: 1 pane, 2 hidden
  Shade.bin      what casts the sun's shadows on a phone, see room_casters.py
  Outlook.bin    where one sees the outdoors from, see room_outlook.py
The byte after each vertex colour holds the light of the lamps, which burn at
any time of day.

--pages renews only the light pages of a finished package, --shade only the
shadow casters, --outlook only the views outdoors. --out takes another folder,
for a trial beside the published package, and --samples fewer paths for a quick
look. room_view.py draws it.
"""
import argparse
import gzip
import hashlib
import inspect
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SHELL = ROOT.parent/'ubc-blender/UBC_Campus/Build/Post/GroundShell'
FINISHES = ('Surface', 'Alloy', 'Lamp', 'Glass')
FABRIC = ('Structure', 'Backing', 'Stair', 'Core')
UNITS = 4096
LAMP_MAX = 2.
VIEW, VIEW_MAX = 256, 4.    # panoramas: width, brightest stored radiance
# WebP of the light, and of sky, tilt and contact. By day white walls showed the
# blocks of WebP in pink and green below 94. At night the lamps outshine what
# comes in from the street.
QUALITY = {'sun': (94, 75), 'gold': (95, 75), 'night': (72, 60), 'lamps': (86, 65)}
PANE = 142, 163, 160
SAMPLES = 1024      # paths per texel, an adapted eye sees the noise of a few hundred
WARM = 128          # of the first pass, whose noise the second averages
HIDDEN = 1e6        # coarseness of a face that nobody can see
START = perf_counter()


def log(*args):
    print(f'{perf_counter()-START:.1f}s', *args, flush=True)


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


def index(soup, sel, chart=None):
    """Unique corners in triangle order. Hard edges, colours and charts stay split."""
    corners = (3*sel[:, None]+[0, 1, 2]).ravel()
    pos = np.rint(soup['points'][corners]*UNITS).astype('i4')
    n = np.rint(soup['normals'][corners]*127).astype('i1')
    color = np.column_stack((soup['color'][corners], np.repeat(soup['kind'][sel], 3)))
    key = np.column_stack((pos.view('u1').reshape(-1, 12), n.view('u1'), color)+(() if chart is None else (np.repeat(chart[sel].astype('i4'), 3).view('u1').reshape(-1, 4),)))
    key = np.ascontiguousarray(key).view(f'V{key.shape[1]}').ravel()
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
                color=palette[slot.ravel(), :3], keep=keep, corner=corners[take])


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
    np.savez(saved, p=p, f=f.astype('i4'), tint=tint)
    return p, f, tint


def corners(tracer, m, samples, shown, spots=8):
    """Light at the corners of the small things, averaged over a hand's breadth
    of the faces around each. Points inside a wall or behind a poster, a screen
    or a door casing do not count, or they would darken everything beside them.
    Corners that are not shown repeat the one before and cost no bytes."""
    from scipy.spatial import cKDTree
    xyz, tri, count = m['pos']/UNITS, m['tri'], len(m['pos'])
    normal = m['normal']/127.
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    normal = np.where(length > .1, normal/np.maximum(length, .1), [0, 1, 0])
    order = np.argsort(tri.ravel(), kind='stable')
    degree = np.bincount(tri.ravel(), minlength=count)
    start = np.cumsum(degree)-degree
    v = np.repeat(np.flatnonzero(shown), spots)
    k = np.arange(len(v)) % spots
    face = order[np.minimum(start[v]+k % np.maximum(degree[v], 1), len(order)-1)]//3
    rng = np.random.default_rng(5)
    r, s = np.sqrt(rng.random(len(v))), rng.random(len(v))
    inside = np.einsum('ij,ijk->ik', np.stack((1-r, r*(1-s), r*s), 1), xyz[tri[face]])
    away = inside-xyz[v]
    size = np.linalg.norm(away, axis=1)
    p = xyz[v]+away*np.minimum(.35, .12*(k+1)/spots/np.maximum(size, 1e-6))[:, None]+.002*normal[v]
    frame = np.zeros((len(v), 6, 3), 'f4')
    frame[:, 0], frame[:, 3] = p, normal[v]
    ids, texel = np.arange(len(v)), np.zeros((len(v), 2), 'f4')
    good = np.flatnonzero(tracer.buried(frame, ids, texel, np.ones(len(v), 'i4'), cover=.12, share=.8))
    light, _ = tracer.light(frame, good, texel[good], np.ones(len(good), 'i4'), max(32, samples//spots))
    seen = np.bincount(v[good], minlength=count)
    out = np.stack([np.bincount(v[good], light[:, c], count) for c in range(light.shape[1])], 1)/np.maximum(seen, 1)[:, None]
    # A corner that is covered altogether takes the light of its neighbours.
    edges = np.concatenate((tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]))
    a, b = np.concatenate((edges, edges[:, ::-1])).T
    known = seen > 0
    for _ in range(24):
        near = np.bincount(b[known[a]], minlength=count)
        new = ~known & (near > 0)
        if not new.any():
            break
        for c in range(out.shape[1]):
            total = np.bincount(b[known[a]], out[a[known[a]], c], count)
            out[new, c] = total[new]/near[new]
        known |= new
    # A small thing covered as a whole, a strip of stone or a card on a wall, had
    # no such neighbour and stayed black. The nearest corner that faces its way lends its light.
    alone, lent = np.flatnonzero(shown & ~known), np.flatnonzero(shown & known)
    if len(alone) and len(lent):
        dist, near = cKDTree(xyz[lent]).query(xyz[alone], k=min(24, len(lent)), distance_upper_bound=1.)
        near = lent[np.minimum(near, len(lent)-1)].reshape(len(alone), -1)
        fits = np.isfinite(dist).reshape(near.shape) & (np.einsum('ijk,ik->ij', normal[near], normal[alone]) > .5)
        out[alone] = np.where(fits.any(1)[:, None], out[near[np.arange(len(alone)), fits.argmax(1)]], out[alone])
        alone = alone[~fits.any(1)]
    print(m['name'], count, 'corners,', int((~shown).sum()), 'of them out of sight,', int((shown & (seen == 0)).sum()), 'covered,', len(alone), 'left dark', flush=True)
    return out[np.maximum.accumulate(np.where(shown, np.arange(count), 0))]


def level(tracer, walk, stand):
    """The lamps' light on four fifths of the floor stays below .5 after this
    gain, whatever the plan calls watts. The floor is where visitors stand."""
    p = room_light.place(walk, np.asarray(stand)+[0, 0, .02])
    frame = np.zeros((len(p), 6, 3), 'f4')
    frame[:, 0], frame[:, 3] = p, [0, 1, 0]
    ids, texel = np.arange(len(p)), np.zeros((len(p), 2), 'f4')
    good = np.flatnonzero(tracer.buried(frame, ids, texel, np.ones(len(p), 'i4')))
    light = tracer.light(frame, good, texel[good], np.ones(len(good), 'i4'), 512)[0]
    lamp = light[:, room_trace.LAMP:room_trace.LAMP+3] @ room_trace.LUMA
    print('Lamps on the floor', np.round(np.percentile(lamp, [5, 25, 50, 75, 95]), 3), 'sky', np.round(np.percentile(light[:, 0], [5, 50, 95]), 3), flush=True)
    top = np.percentile(lamp, 80)
    return .5/top if top > 0 else 1.


def panoramas(tracer, walk, gain, samples):
    """What a polished floor or a handrail sees from the middle of each space.

    Five images per space, fourth roots of radiance in scene units: day,
    evening, night, the lamps' light on surfaces, and where the lenses of the
    lamps are, which have a brightness of their own. The first row looks down.
    """
    u, v, _ = room_light.axes(walk)
    # src/light.js: colour and strength of the sun, and the sky behind the walls
    key = np.array([[1, .768, .491], [1, .361, .104], [.38, .60, 1.]])*[[6.6], [7.6], [.145]]/np.pi
    sky = np.array([[.30, .46, .70], [.58, .36, .21], [.02, .03, .05]])
    code = lambda q: np.rint(np.clip(q/VIEW_MAX, 0, 1)**.25*255).astype('u1').reshape(VIEW//2, VIEW, -1)
    images = []
    for number, space in enumerate(walk['spaces']):
        got = tracer.panorama(room_light.place(walk, space['eye']), u, v, VIEW, VIEW//2, samples, number)
        for k in range(3):
            images.append(code(got[:, 3*k:3*k+3]*key[k]+(got[:, 13:14]+.2*got[:, 14:15])*sky[k]))
        images.append(code(got[:, 9:12]*gain/LAMP_MAX*[1, .8, .6]))
        images.append(np.repeat(np.rint(got[:, 12]*255).astype('u1').reshape(VIEW//2, VIEW, 1), 3, 2))
        print('View of', space['name'], [np.round(np.median(got[:, 3*k:3*k+3]*key[k], 0), 4).tolist() for k in range(3)], flush=True)
    return room_light.container(images, (90, 90, 90, 90, 80))


def bake(code, directory, out, samples, only_pages=False, gpu=None):
    import atlas_meshes
    import open_ground
    data = json.loads((directory/'data.json').read_text(encoding='utf8'))
    walk = data['walk']
    soup = dict(np.load(directory/'soup.npz'))
    centre = soup['centre']
    shell = np.load(SHELL/code/'faces.npz')
    theirs = shell['tri'].astype('f8')[:, :, [0, 2, 1]]*[1, 1, -1]

    # Match the opened faces of the Blender shell with the published building.
    row = next(r for r in atlas_meshes.list_meshes() if r['kind'] == 'building' and r['code'] == code)
    xyz, faces, *_ = atlas_meshes._read(row, False)
    ours = xyz[faces].astype('f8')
    tag = match(ours, theirs, shell)

    # Terrain and garden walls that give way to the room, see open_ground.py
    ground = json.loads((SHELL/code/'ground.json').read_text(encoding='utf8'))
    old, new, parent = open_ground.changes(ground)
    opened = ours[tag > 0]
    p, f, tint = surroundings(centre, 170, np.concatenate((opened, old)), new, len(opened)+parent)
    p, f = replant(p, f, ours, open_ground.crowns(ground))

    solid = soup['material'] != 3
    room = soup['points'].reshape(-1, 3, 3)[solid]
    lens = soup['material'][solid] == FINISHES.index('Lamp')
    # Slats that the page draws on one flat face hide a dark ground between them.
    ink = soup['color'][::3][solid].astype('f4')
    for name, part in (('laths', .7), ('battens', .33), ('palings', .42)):
        if name in walk['kinds']:
            ink[(soup['kind'][solid] & 31) == walk['kinds'].index(name)] *= part**(1/2.2)
    paint = np.column_stack((np.rint(ink).astype('u1'), np.where(lens, 2, 0)))
    street = np.column_stack((tint[:, :3], (tint[:, 6 if tint.shape[1] > 4 else 3] > 0).astype('u1')))
    tracer = room_trace.tracer(np.concatenate(((p-centre).astype('f4'), room.reshape(-1, 3).astype('f4'))),
                               np.concatenate((f.astype('i4'), len(p)+np.arange(3*len(room), dtype='i4').reshape(-1, 3))),
                               np.concatenate((street, paint)).astype('u1'), room_light.axes(walk)[0], gpu=gpu)
    log('Scene of', len(f), 'and', len(room), 'triangles')
    tracer.lamps(room_trace.lenses(tracer, room[lens], data['lamps']), room.min((0, 1))-.5, room.max((0, 1))+.5)
    stand = json.loads((SHELL/code/'stand.json').read_text(encoding='utf8'))
    log('Lamps')

    # What visitors see only or mostly from behind, for instance a curved wall
    # with its faces listed the wrong way round, is turned over.
    # Faces that touch make two runs differ in a few triangles. The result is
    # kept, so that --pages meets the charts of the run before.
    how = [inspect.getsource(q) for q in (room_light.eyes, room_light.visibility)]
    stamp = hashlib.sha256(room.tobytes()+json.dumps([walk, stand, len(f), how]).encode()).hexdigest()[:16]
    kept = ROOT/'test-results/rooms'/f'seen-{stamp}.npz'
    if kept.exists():
        number, at, view = (np.load(kept)[k] for k in ('number', 'at', 'view'))
    else:
        number, at, view = room_light.visibility(tracer, room, *room_light.eyes(tracer, walk, stand, code))
        at, view = at.astype('f4'), view.astype('f4')
        kept.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(kept, number=number, at=at, view=view)
    front, back = np.full(len(room), 1e6), np.full(len(room), 1e6)
    np.minimum.at(front, number, view[:, 0])
    np.minimum.at(back, number, view[:, 1])
    # The page draws both sides with the light of the front. One glimpse of it
    # through a crack must not leave the side that everybody sees black.
    share = [np.bincount(number, 1/np.maximum(view[:, k], 1.)**2, len(room)) for k in (0, 1)]
    turn = (back < 1e5) & ((front > 1e5) | (share[1] > 4*share[0]))
    ids = np.flatnonzero(solid)[turn]
    for name in ('points', 'normals', 'color'):
        q = soup[name].reshape(-1, 3, 3)
        q[ids] = q[ids][:, ::-1]*(-1 if name == 'normals' else 1)
    view[turn[number]] = view[turn[number]][:, ::-1]
    seen = np.minimum(front, back) < 1e5
    log('Seen by visitors', int(seen.sum()), 'of', len(room), 'triangles,', int(turn.sum()), 'of them from behind')

    # Flat faces get pages, everything else light at its corners.
    flat = {k: v.reshape(-1, 3, 3)[solid].reshape(-1, 3) if len(v) == 3*len(solid) else v[solid] for k, v in soup.items() if k != 'centre'}
    tri = flat['points'].reshape(-1, 3, 3)
    patch = room_light.planes(tri, seen & (flat['material'] < 2))
    found, taken, packed = room_light.layout(flat, tri, patch, room_light.axes(walk)[0], (number, at, view))
    board = room_light.Board(tracer, found, packed)
    log('Charts')
    room_light.warm(tracer, board, len(f), tri, patch, taken, seen, turn, min(samples, WARM))
    log('First light')
    gain = level(tracer, walk, stand)
    steps, images = room_light.pages(tracer, board, samples, gain/LAMP_MAX, walk, code)
    log('Pages')

    rest = {k: v.reshape(-1, 3, 3)[~taken].reshape(-1, 3) if len(v) == 3*len(tri) else v[~taken] for k, v in flat.items()}
    rest['coarse'] = np.where(seen[~taken], rest['coarse'], HIDDEN)
    rest = subdivide(rest, 1.3, 4.)
    plain = room_light.mesh(board, flat)
    room_light.stitch((plain, rest), flat['points'])
    panes(rest, theirs[shell['panes']]-centre, walk, shell['out'] if 'out' in shell.files else None)
    glass = soup['material'] == 3
    for name in ('points', 'normals', 'color'):
        rest[name] = np.concatenate((rest[name], soup[name].reshape(-1, 3, 3)[glass].reshape(-1, 3)))
    for name in ('fabric', 'coarse', 'material', 'kind'):
        rest[name] = np.concatenate((rest[name], soup[name][glass]))
    glass = rest['material'] == 3
    out.mkdir(parents=True, exist_ok=True)
    before = json.loads((out/'index.json').read_text(encoding='utf8')) if only_pages else None
    records = []

    def write(m, name, middle, **more):
        raw = b''.join(deltas(axis) for axis in m['pos'].T)+m['normal'].T.tobytes()+m['slot'].tobytes()+middle+deltas(m['tri'])
        save(out/(name+'.bin'), raw, f'{len(m["tri"])} triangles {len(m["pos"])} vertices')
        records.append(dict(name=name, file=name+'.bin', triangles=len(m['tri']), vertices=len(m['pos']), palette=m['palette'].tolist(),
                            groups=[[kind, int((m['material'] == i).sum())*3] for i, kind in enumerate(FINISHES) if (m['material'] == i).any()], **more))
        return raw

    def mesh(source, sel, chart=None):
        ids = np.flatnonzero(sel)
        ids = ids[np.argsort(source['material'][ids], kind='stable')]
        m = index(source, ids, chart)
        m['material'] = source['material'][ids][m['keep']]
        return m
    m = mesh(plain, np.ones(len(plain['material']), bool), plain['chart'])
    uv = plain['uv'][m['corner']]
    chart = plain['chart'][m['corner']//3]
    write(m, 'Plain', board.page[chart].astype('u1').tobytes()+steps[chart].astype('u1').T.tobytes()+deltas(uv[:, 0])+deltas(uv[:, 1]), paged=True)
    for name, sel in (('Fabric', rest['fabric'] & ~glass), ('Contents', ~rest['fabric'] & ~glass), ('Glazing', glass)):
        m = mesh(rest, sel)
        m['name'] = name
        if only_pages:
            old = next(r for r in before['meshes'] if r['name'] == name)
            if (old['triangles'], old['vertices'], old['palette']) != (len(m['tri']), len(m['pos']), m['palette'].tolist()):
                raise SystemExit(f'{name}.bin in {out} was made from another model. Bake everything, without --pages')
            records.append(old)
            continue
        if name == 'Glazing':
            # Panes of the facade mirror the campus outside, partitions the room.
            write(m, name, np.where((m['color'] == PANE).all(1), 255, 0).astype('u1').tobytes())
            continue
        light = corners(tracer, m, samples, rest['coarse'][m['corner']//3] < HIDDEN)
        lamp = light[:, room_trace.LAMP:room_trace.LAMP+3] @ (room_trace.LUMA*[1, .8, .6]/(room_trace.LUMA @ [1, .8, .6]))*gain
        # Finer steps in the dark than the atlas has: fourth and square roots.
        # Even codes only, one step more or less saves a quarter of the bytes.
        even = lambda q, power: (np.rint(np.clip(q, 0, 1)**power*127)*2).astype('u1')
        views = [room_light.times(light, tracer.sky*np.reshape(tracer.gain, (3, 3)), k) for k in range(3)]
        views = [np.column_stack((even(day, .25), even(share, .5))) for day, share in views]
        files = {key: name+key.capitalize()+'.bin' for key in ('sun', 'gold', 'night')}
        raw = write(m, name, np.rint(np.sqrt(np.clip(lamp/LAMP_MAX, 0, 1))*255).astype('u1').tobytes(), light=files)
        for file, view in zip(files.values(), views):
            save(out/file, b'VGI3'+struct.pack('<II', len(m['pos']), len(m['tri']))+hashlib.sha256(raw).digest()+view.tobytes())
    log('Corners')
    pages = dict(size=room_light.PAGE, count=len(images['sun'])//2, lean=room_light.LEAN, files={}, small=dict(size=room_light.PAGE//2, files={}))
    for key, pair in images.items():
        # Phones skip the tilt, and from afar nobody sees its work.
        halves = [room_light.half(q) for q in pair]
        for q in halves[1::2]:
            q[..., ::2] = 128
        for name, sheets, target in (('Light'+key.capitalize(), pair, pages), ('Light'+key.capitalize()+'S', halves, pages['small'])):
            body = room_light.container(sheets, QUALITY[key], charts=True)
            (out/(name+'.bin')).write_bytes(body)
            target['files'][key] = name+'.bin'
            print(name, len(body), 'bytes', flush=True)
    if only_pages:
        (out/'index.json').write_text(json.dumps({**before, 'pages': pages, 'meshes': records}, separators=(',', ':'))+'\n', encoding='utf8', newline='\n')
        return log('Pages renewed')
    body = panoramas(tracer, walk, gain, samples)
    (out/'Views.bin').write_bytes(body)
    print('Views.bin', len(body), 'bytes', flush=True)
    log('Views, GPU memory', round(tracer.memory()), 'MB')
    save(out/'shell.bin', tag.tobytes())
    shadows, views = shade(code, directory, out), outlook(code, directory, out)
    lo, hi = soup['points'].min(0), soup['points'].max(0)
    (out/'index.json').write_text(json.dumps(dict(
        code=code, uid=row['id'].split('/')[1], origin=centre.tolist(), units=UNITS, lamp=LAMP_MAX, view=[VIEW, VIEW_MAX], views='webp', triangles=len(tag),
        bounds=np.round([*lo, *hi], 2).tolist(), walk=walk, pages=pages, meshes=records, shade=shadows, outlook=views), separators=(',', ':'))+'\n', encoding='utf8', newline='\n')
    log('Done,', sum(q.stat().st_size for q in out.iterdir()), 'bytes')


def save(path, body, note=''):
    body = gzip.compress(body, compresslevel=9, mtime=0)
    path.write_bytes(body)
    print(path.name, note, len(body), 'bytes', flush=True)


def match(ours, theirs, shell):
    """The opened faces of the Blender shell in the published building: same
    corners within a millimetre and the same winding."""
    from scipy.spatial import cKDTree
    assert len(theirs) == len(ours), 'The shell has changed since the web export'
    tag, state = np.zeros(len(ours), 'u1'), np.zeros(len(theirs), 'u1')
    state[shell['panes']], state[shell['hidden']] = 1, 2
    chosen = np.flatnonzero(state)
    # Both sides of a thin sheet share a centre, so compare several neighbours.
    _, near = cKDTree(ours.mean(1)).query(theirs[chosen].mean(1), k=6)
    error = np.stack([np.min([np.abs(ours[near[:, k]][:, turn]-theirs[chosen]).max((1, 2)) for turn in ([0, 1, 2], [1, 2, 0], [2, 0, 1])], 0)
                      for k in range(6)], 1)
    dist, near = error.min(1), near[np.arange(len(near)), error.argmin(1)]
    print('Shell match, worst', round(float(dist.max()), 5), 'm; unique', len(np.unique(near)), 'of', len(chosen), flush=True)
    assert dist.max() < .001 and len(np.unique(near)) == len(chosen)
    tag[near] = state[chosen]
    return tag

def walls(code, centre, out):
    """The building around a finished room: its triangles, which of them stand
    in its distant mesh too, and which stop the light.

    The far mesh of export_buildings.py has the faces above a certain size.
    Its indices follow in that order, so the choice can be repeated here.
    """
    import atlas_meshes
    import room_casters
    row = next(r for r in atlas_meshes.list_meshes() if r['kind'] == 'building' and r['code'] == code)
    xyz, faces, *_ = atlas_meshes._read(row, False)
    ink = atlas_meshes._vertex_tile(atlas_meshes._data(row))[2][faces[:, 0]]
    shell = xyz[faces].astype('f8')-centre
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
    return shell, coarse, keep


def outlook(code, directory, out):
    """Pack how much of each direction is outdoors, all over the rooms."""
    import room_outlook
    soup, walk = np.load(directory/'soup.npz'), json.loads((directory/'data.json').read_text(encoding='utf8'))['walk']
    shell, _, keep = walls(code, soup['centre'], out)
    body, rows = room_outlook.table(walk, np.concatenate((shell[keep], soup['points'].reshape(-1, 3, 3)[soup['material'] != 3])))
    save(out/'Outlook.bin', body)
    return dict(file='Outlook.bin', turns=room_outlook.TURNS, tilts=room_outlook.TILTS, spaces=rows)


def shade(code, directory, out):
    """Pack the shadow casters of a phone, one draw range for each time of day."""
    import atlas_trace
    import room_casters
    soup = np.load(directory/'soup.npz')
    shell, coarse, keep = walls(code, soup['centre'], out)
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--code', required=True)
    parser.add_argument('--python', type=Path)
    parser.add_argument('--bake', type=Path)
    parser.add_argument('--shade', action='store_true', help='only the shadow casters of phones')
    parser.add_argument('--outlook', action='store_true', help='only how much of each direction is outdoors')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--samples', type=int, default=SAMPLES, help='paths per texel, fewer for a quick look')
    parser.add_argument('--pages', action='store_true', help='only the light of the flat faces, in a finished folder')
    parser.add_argument('--most', type=int, help='pages of light at most, fewer make coarser texels and a smaller package')
    parser.add_argument('--cpu', action='store_true', help='Embree even if there is a GPU')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    out = args.out.resolve() if args.out else ROOT/'public/rooms'/args.code.lower()
    if args.bake and (args.shade or args.outlook):
        meta = json.loads((out/'index.json').read_text(encoding='utf8'))
        if args.shade:
            meta['shade'] = shade(args.code, args.bake, out)
        if args.outlook:
            meta['outlook'] = outlook(args.code, args.bake, out)
        (out/'index.json').write_text(json.dumps(meta, separators=(',', ':'))+'\n', encoding='utf8', newline='\n')
        return
    if args.bake:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        global room_light, room_trace
        import room_light
        import room_trace
        room_light.MOST = args.most or room_light.MOST
        bake(args.code, args.bake, out, args.samples, args.pages, False if args.cpu else None)
        return
    if not args.python:
        parser.error('Use --python to select the Python environment with embreex')
    with tempfile.TemporaryDirectory(prefix='rooms-') as tmp:
        extract(args.code, Path(tmp))
        subprocess.run([str(args.python), '-B', '-X', 'utf8', str(Path(__file__).resolve()), '--code', args.code, '--bake', tmp, '--out', str(out), '--samples', str(args.samples)]+
                       ['--shade']*args.shade+['--outlook']*args.outlook+['--pages']*args.pages+['--cpu']*args.cpu+(['--most', str(args.most)] if args.most else []), check=True)


if __name__ == '__main__':
    main()
