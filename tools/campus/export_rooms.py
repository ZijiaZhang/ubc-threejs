"""Pack a ground floor built by GroundRooms.py, with its light, for src/rooms.js.

blender -b --factory-startup GroundESB.blend --python-exit-code 1 \
  -P tools/campus/export_rooms.py -- --code ESB --python /path/to/env/python

The second pass runs in the Embree environment of the campus baker. It needs
test-results/gpu-bake/scene (bake_campus.py) for the surroundings, and
Build/Post/GroundShell/<CODE>/faces.npz (OpenGroundShell.py) for the glass.

public/rooms/<code>/ receives
  index.json     draw groups, palettes, walking data
  *.bin          delta-coded meshes, the same layout as the museum
  *Light.bin     sun, evening and night light per vertex (VGI1)
  shell.bin      one byte per triangle of the building: 1 pane, 2 hidden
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
SAMPLES = 96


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
        rows.append((np.full(len(material), part in FABRIC), points[vi], normals, np.rint(np.clip(rgb, 0, 1)*255).astype('u1'), material))
    fabric, points, normals, color, material = (np.concatenate(c) for c in zip(*rows))
    np.savez(directory/'soup.npz', fabric=fabric, points=points, normals=normals, color=color, material=material, centre=centre)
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
    out.update(fabric=soup['fabric'], material=soup['material'])
    while True:
        p = out['points']
        edge = np.linalg.norm(p[:, [1, 2, 0]]-p, axis=2)
        longest = edge.max(1)
        height = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1)/np.maximum(longest, 1e-9)
        big = (longest > np.where(height > .15, limit, thin)*np.where(out['fabric'], 1, 1.8)) & (out['material'] != 3)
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
    color = soup['color'][corners]
    key = np.column_stack((pos.view('u1').reshape(-1, 12), n.view('u1'), color))
    key = np.ascontiguousarray(key).view('V18').ravel()
    _, first, inverse = np.unique(key, return_index=True, return_inverse=True)
    order = np.argsort(first)
    take = first[order]
    tri = np.argsort(order)[inverse].reshape(-1, 3).astype('i4')
    keep = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])
    assert keep.mean() > .99, 'Most triangles lost their corners'
    palette, slot = np.unique(color[take], axis=0, return_inverse=True)
    assert len(palette) <= 256
    return dict(pos=pos[take], normal=n[take], tri=tri[keep], palette=palette, slot=slot.ravel().astype('u1'),
                color=color[take], keep=keep)


def panes(soup, tri, walk):
    """The building's own glass, drawn with the room and facing the street."""
    a = np.radians(walk['turn'])
    across = np.array([np.cos(a), 0, -np.sin(a)])
    along = np.array([-np.sin(a), 0, -np.cos(a)])
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    size = np.linalg.norm(n, axis=1, keepdims=True)
    tri, n = tri[size[:, 0] > 1e-7], (n/np.maximum(size, 1e-9))[size[:, 0] > 1e-7]
    mid = tri.mean(1)
    u0, v0, u1, v1 = walk['zones'][0]
    for axis, middle in ((across, (u0+u1)/2), (along, (v0+v1)/2)):
        # Whichever facade the sheet belongs to, its front is outside.
        side = np.sign(mid @ axis-middle)
        flip = (abs(n @ axis) > .7) & (n @ axis*side < 0)
        tri[flip], n[flip] = tri[flip][:, ::-1], -n[flip]
    count = len(tri)
    soup['points'] = np.concatenate((soup['points'], tri.reshape(-1, 3)))
    soup['normals'] = np.concatenate((soup['normals'], np.repeat(n, 3, 0)))
    soup['color'] = np.concatenate((soup['color'], np.tile(np.array([[142, 163, 160]], 'u1'), (3*count, 1))))
    soup['fabric'] = np.concatenate((soup['fabric'], np.zeros(count, bool)))
    soup['material'] = np.concatenate((soup['material'], np.full(count, 3, soup['material'].dtype)))


def surroundings(centre, radius, drop):
    """Campus faces near the building from the stored bake scene, without drop."""
    from scipy.spatial import cKDTree
    base = ROOT/'test-results/gpu-bake/scene'
    stamp = hashlib.sha256(np.round(drop, 3).tobytes()+repr((radius, centre.tolist(), [(base/(n+'.npy')).stat().st_mtime for n in ('faces', 'xyz', 'palette')])).encode()).hexdigest()[:16]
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
    dist, _ = cKDTree(drop.mean(1)).query(mid, distance_upper_bound=.004)
    keep = ~(dist < .004)
    print('Surroundings', len(f), 'faces, opened', int((~keep).sum()), 'of', len(drop), flush=True)
    saved.parent.mkdir(parents=True, exist_ok=True)
    np.savez(saved, p=p, f=f[keep], tint=tint[keep])
    return p, f[keep], tint[keep]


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


def lamplight(world, first, meshes, lamps, rng):
    """Direct light of the lamps with soft shadows, and three bounces inside."""
    p = np.concatenate([m['at'] for m in meshes])
    n = np.concatenate([m['facing'] for m in meshes])
    direct = np.zeros(len(p), 'f4')
    for x, y, z, watts, reach in lamps:
        d = np.array([x, y, z], 'f4')-p
        d2 = np.einsum('ij,ij->i', d, d)
        ids = np.flatnonzero((d2 < reach*reach) & (np.einsum('ij,ij->i', d, n) > 0))
        for k in range(3):
            to = d[ids]+rng.normal(size=(len(ids), 3)).astype('f4')*.07
            size = np.linalg.norm(to, axis=1, keepdims=True)
            to /= size
            hit = world.run(p[ids], to, query='DISTANCE')
            clear = hit > size[:, 0]-.16            # the lamp's own housing
            q = (size[:, 0]**2)
            light = watts/(4*np.pi**2)*np.maximum(0, 1-q/reach**2)**2/(q+1.25)
            down = .3+.7*np.maximum(0, to[:, 1])
            direct[ids] += clear*light*down*np.maximum(0, np.einsum('ij,ij->i', to, n[ids]))/3
    # Rays from every corner find the faces that pass light on.
    import atlas_trace
    rays = 48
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


def bake(code, directory, out):
    import atlas_meshes
    import atlas_trace
    from scipy.spatial import cKDTree
    data = json.loads((directory/'data.json').read_text(encoding='utf8'))
    soup = subdivide(dict(np.load(directory/'soup.npz')), 1.3, 4.)
    centre = soup['centre']
    shell = np.load(SHELL/code/'faces.npz')
    theirs = shell['tri'].astype('f8')[:, :, [0, 2, 1]]*[1, 1, -1]
    panes(soup, theirs[shell['panes']]-centre, data['walk'])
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

    p, f, tint = surroundings(centre, 170, opened)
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
        for m in solid:
            clear(tracer.world, m)
        lamp = lamplight(tracer.world, first, solid, data['lamps'], rng)
        floor = np.concatenate([(m['facing'][:, 1] > .9) & (abs(m['pos'][:, 1]) < 40) & (m['pos'][:, 0] > -22*UNITS) for m in solid[:1]]+[np.zeros(len(solid[1]['at']), bool)])
        print('Lamps on the floor', np.round(np.percentile(lamp[floor], [5, 25, 50, 75, 95]), 3), flush=True)
        gain = .5/np.percentile(lamp[floor], 80)
        encoded = np.rint(np.sqrt(np.clip(lamp*gain/LAMP_MAX, 0, 1))*255).astype('u1')
        at = 0
        for m in meshes:
            count = len(m['at'])
            if m['name'] == 'Glazing':
                own = np.full(count, 255, 'u1')
            else:
                own = encoded[at:at+count]
                at += count
                light = tracer.sample(m['at'], m['facing'], 7, SAMPLES)
                relax(light, m)
                sky = np.rint(np.clip(light[:, :1], 0, 1)*255).astype('u1')
                views = [np.column_stack((np.rint(np.sqrt(np.clip(light[:, 1+3*k:4+3*k], 0, 1))*255).astype('u1'), sky)) for k in range(3)]
                print(m['name'], 'light', [np.round(np.percentile(light[:, c], [50, 95]), 3).tolist() for c in (0, 1, 4, 7)], flush=True)
            raw = b''.join(deltas(axis) for axis in m['pos'].T)+m['normal'].T.tobytes()+m['slot'].tobytes()+own.tobytes()+deltas(m['tri'])
            digest = hashlib.sha256(raw).digest()
            packets = {m['name']+'.bin': raw}
            record = dict(name=m['name'], file=m['name']+'.bin', triangles=len(m['tri']), vertices=count, palette=m['palette'].tolist(),
                          groups=[[name, int((m['material'] == i).sum())*3] for i, name in enumerate(FINISHES) if (m['material'] == i).any()])
            if m['name'] != 'Glazing':
                record['light'] = m['name']+'Light.bin'
                packets[record['light']] = b'VGI1'+struct.pack('<II', count, len(m['tri']))+digest+b''.join(v.tobytes() for v in views)
            for name, body in packets.items():
                body = gzip.compress(body, compresslevel=9, mtime=0)
                (out/name).write_bytes(body)
                print(name, len(m['tri']), 'triangles', count, 'vertices', len(body), 'bytes', flush=True)
            records.append(record)
    (out/'shell.bin').write_bytes(gzip.compress(tag.tobytes(), compresslevel=9, mtime=0))
    lo, hi = soup['points'].min(0), soup['points'].max(0)
    (out/'index.json').write_text(json.dumps(dict(
        code=code, uid=row['id'].split('/')[1], origin=centre.tolist(), units=UNITS, lamp=LAMP_MAX, triangles=len(tag),
        bounds=np.round([*lo, *hi], 2).tolist(), walk=data['walk'], meshes=records), separators=(',', ':'))+'\n', encoding='utf8')


def relax(light, m):
    """Average the noise over connected corners of the same surface."""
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
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    out = ROOT/'public/rooms'/args.code.lower()
    if args.bake:
        bake(args.code, args.bake, out)
        return
    if not args.python:
        parser.error('Use --python to select the Python environment with embreex')
    with tempfile.TemporaryDirectory(prefix='rooms-') as tmp:
        extract(args.code, Path(tmp))
        subprocess.run([str(args.python), '-B', '-X', 'utf8', str(Path(__file__).resolve()), '--code', args.code, '--bake', tmp], check=True)


if __name__ == '__main__':
    main()
