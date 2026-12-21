"""Bake downward street-lamp depth layers after lamps.py and the modular export.

python -B tools/campus/lamp_depth.py
The gzip stream contains one tightly packed R8 layer per street-lamps.json
row, in list order. In Three set flipY=false and sample with lamp-to-point.
"""
import gzip
from hashlib import sha256
import json
import struct

import numpy as np
from scipy.spatial import cKDTree

if __package__:
    from . import bounce, oak_occluders as oak
else:
    import bounce
    import oak_occluders as oak


RAW = bounce.RAW
INVENTORY = RAW / 'finishes/street-lamps.json'
OUT = RAW / 'finishes/lamp-depth.bin'
SIZE, FAR = 128, 24.
TYPES = ('globe', 'disc', 'flat', 'path')


def directions():
    # Invert the rotated, lower-hemisphere octahedral projection at texel
    # centres. First row is v near 0, first column is u near 0.
    v, u = (np.indices((SIZE, SIZE), dtype='f4') + .5) * (2 / SIZE) - 1
    x, z = .5 * (u - v), .5 * (u + v)
    y = np.abs(x) + np.abs(z) - 1
    rays = np.stack((x, y, z), axis=-1).reshape(-1, 3)
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    projected = np.stack((rays[:, 0] + rays[:, 2], rays[:, 2] - rays[:, 0]), axis=1)
    projected /= np.sum(np.abs(rays), axis=1)[:, None]
    if not np.allclose(projected, np.stack((u.ravel(), v.ravel()), axis=1), atol=2e-7):
        raise ValueError('Lamp projection mismatch')
    return rays


def ceiling(lights, lo, hi):
    # Discard boxes outside every light's lower hemisphere before decoding.
    d = np.maximum(0., np.maximum(lo - lights, lights - hi))
    near = (np.einsum('ij,ij->i', d, d) <= FAR**2) & (lights[:, 1] >= lo[1])
    return lights[near, 1].max() if near.any() else None


def buildings(lights):
    for b in json.loads((RAW / 'buildings/index.json').read_bytes()):
        origin = np.float32(b['origin'])
        top = ceiling(lights, *(np.float32(b['bounds']).reshape(2, 3) + origin))
        if top is not None:
            xyz, faces, _ = bounce.opaque_building(b, detailed=True)
            yield xyz + origin, faces, top


def furniture(lights):
    folder = RAW / 'props'
    for tier, i, j, x0, z0, x1, z1, *_ in json.loads((folder / 'index.json').read_bytes()):
        if tier > 1:
            continue
        if ceiling(lights, [x0, -np.inf, z0], [x1, np.inf, z1]) is None:
            continue
        buf = gzip.decompress((folder / f'{tier}_{i}_{j}.bin').read_bytes())
        n, count = struct.unpack_from('<II', buf)
        v = np.frombuffer(buf, '<f4', 3*n, 8).reshape(-1, 3)
        top = ceiling(lights, v.min(axis=0), v.max(axis=0))
        if top is None:
            continue
        offset = 8 + 16*n + (3*n+3)//4*4
        faces = np.frombuffer(buf, '<u2' if n < 65536 else '<u4', count, offset).reshape(-1, 3)
        kind = np.frombuffer(buf, 'u1', 4*n, 8+12*n)[3::4][faces[:, 0]]
        # Pass through glass, water and spray. Retain benches, low walls,
        # railings, planters, hedge silhouettes and even adjacent standards.
        yield v, faces[((kind & 15) != 1) & (kind != 6) & (kind != 7)], top


def mall_wood(sites, roots):
    # The same static stem warp as src/oaks.js, without any leaf cards.
    info = json.loads((oak.OAK / 'oak.json').read_bytes())
    wood, faces, _ = oak._surface(oak.model_bytes(), info['branches'][2])
    x, y, z = wood.T
    stem = (1 - oak._smooth(.23, .65, np.hypot(x, z))) * (1 - oak._smooth(2.6, 4.3, y))
    base = 1 - oak._smooth(-.1, 1.15, y)
    ridge = 5 * np.arctan2(z, x + 1e-6)
    lift = oak._smooth(1.8, 9.7, y)
    lean = .21 * oak._smooth(0, 3, y) * (1 - lift)
    for index, height, width, yaw, *_ in sites:
        root = roots[index]
        phase = root[0]*.714 + root[2]*1.439
        gain = 1 + stem*(.34 + .10*np.cos(phase) + base*(.72 + .23*np.sin(ridge + phase)))
        a = x*gain + np.cos(phase)*lean + np.sin(y*.75 + phase)*.26*lift
        b = z*gain + np.sin(phase*.7)*lean + np.cos(phase*.5)*.26*lift
        up = y + .042*(x*np.sin(phase) + z*np.cos(phase))*(1 - lift)
        c, s = np.float32([np.cos(yaw), np.sin(yaw)]) * (width/info['width'])
        yield np.column_stack((c*a + s*b, up*(height/info['height']), c*b - s*a)) + root, faces


def trees(lights):
    folder = RAW / 'trees'
    meta = json.loads((folder / 'canopy.json').read_bytes())
    buf = gzip.decompress((folder / 'canopy.bin').read_bytes())
    n = meta['trees']
    species = np.frombuffer(buf, 'u1', n, meta['species']) & 127
    roots = np.frombuffer(buf, '<f4', 3*n, meta['roots']).reshape(n, 3)
    axes = np.frombuffer(buf, '<i2', 9*n, meta['axes']).reshape(n, 3, 3).astype('f4') / 2048
    # The real woody meshes leave gaps between limbs. Solid proxy crowns
    # would enclose some lamp heads and extinguish the light below them.
    nearest = cKDTree(lights[:, ::2]).query(roots[:, ::2])[0]
    for code in np.unique(species[species != 127]):
        for mesh in meta['models'][code]['meshes']:
            if mesh['cut']:
                continue
            points, faces, _ = oak._surface(buf, mesh)
            extent = np.abs(points).max(axis=0)
            half = np.abs(axes) @ extent
            candidates = (species == code) & (nearest <= FAR + np.hypot(half[:, 0], half[:, 2]))
            for i in np.flatnonzero(candidates):
                v = points @ axes[i].T + roots[i]
                top = ceiling(lights, v.min(axis=0), v.max(axis=0))
                if top is not None:
                    yield v, faces, top
    sites = json.loads((folder / 'mall.json').read_bytes())
    if sorted(row[0] for row in sites) != np.flatnonzero(species == 127).tolist():
        raise ValueError('Mismatched Main Mall planting indices')
    for v, faces in mall_wood(sites, roots):
        top = ceiling(lights, v.min(axis=0), v.max(axis=0))
        if top is not None:
            yield v, faces, top


def scene(items):
    # No terrain or painted roads. Discard triangles entirely above the
    # highest relevant lamp and compact the vertex buffers before BVH build.
    pos, idx, offset = [], [], 0
    for vertices, faces, top in items:
        below = vertices[:, 1] <= top
        faces = faces[below[faces[:, 0]] | below[faces[:, 1]] | below[faces[:, 2]]]
        if not len(faces):
            continue
        used = np.zeros(len(vertices), bool)
        used[faces] = True
        pos.append(vertices[used])
        idx.append((np.cumsum(used, dtype='i4') + offset - 1)[faces])
        offset += len(pos[-1])
    bounce.log('BVH', len(pos), 'parts,', sum(map(len, idx)), 'faces')
    world = bounce.EmbreeScene()
    geometry = bounce.TriangleMesh(world, np.ascontiguousarray(np.concatenate(pos), 'f4'),
                                   np.concatenate(idx))
    return world, geometry


def trace(lamps, rays, source):
    lights = lamps[:, :3]
    world, geometry = scene(source(lights))
    result = np.empty((len(lamps), len(rays)), 'f4')
    horizontal = np.hypot(rays[:, 0], rays[:, 2])
    for i, (x, y, z, height, radius, kind) in enumerate(lamps):
        # Trace from outside the emitter volume, but always store the true
        # radial depth from the lamp centre. Short bollards sit on wider
        # drums than their lenses. Some (STJN) belong to the building mesh.
        if kind == 3 and source is not trees:
            drum = radius + .07
            near = np.minimum(height + .10, drum / horizontal)
        elif source is furniture:
            pole = np.clip(radius*.65, .10, .18)
            near = np.maximum(radius + .10, np.minimum(height, pole / horizontal))
        else:
            # Keep real walls directly behind a wall-mounted diffuser.
            near = np.full(len(rays), .03, 'f4')
        start = lights[i] + near[:, None] * rays
        result[i] = near + world.run(start, rays, query='DISTANCE')
        # A few globe housings are part of a building (e.g. RSCU). A close
        # wall covers at most half the directions. When the source is inside
        # a fitting, move to the outside of its shell and trace again.
        if source is buildings and (result[i] < radius + .08).mean() > .75:
            near = np.minimum(height + .10, (radius + .05) / horizontal)
            start = lights[i] + near[:, None] * rays
            result[i] = near + world.run(start, rays, query='DISTANCE')
            bounce.log('Cleared embedded housing at row', i)
    return result


def bake():
    inventory = INVENTORY.read_bytes()
    bounce.log('Inventory SHA256', sha256(inventory).hexdigest())
    lamps = np.float32(json.loads(inventory))
    if (lamps.ndim != 2 or lamps.shape[1] != 6 or not np.isfinite(lamps).all()
            or not np.isin(lamps[:, 5], np.arange(len(TYPES))).all()
            or np.any(lamps[:, 3:5] <= 0)):
        raise ValueError('Invalid lamp inventory')
    rays = directions()
    depth = np.full((len(lamps), len(rays)), FAR, 'f4')
    source_id = np.zeros_like(depth, 'u1')
    for i, source in enumerate((buildings, furniture, trees), 1):
        bounce.log('Tracing', source.__name__, len(lamps), 'lamps')
        d = trace(lamps, rays, source)
        source_id[d < depth] = i
        np.minimum(depth, d, out=depth)
    if not np.all(np.isfinite(depth)) or np.any(depth <= 0):
        raise ValueError('Invalid lamp depth')
    encoded = np.rint(255 * np.sqrt(np.clip(depth / FAR, 0, 1))).astype('u1')
    # Ignore fixtures below the beam's ground intersection for the audit.
    shadows = (depth < FAR) & (-rays[:, 1] * depth < lamps[:, 3:4] - .08)
    cover = shadows.mean(axis=1)
    for i, label in enumerate(TYPES):
        mask = lamps[:, 5] == i
        if not mask.any():
            continue
        worst = np.flatnonzero(mask)[cover[mask].argmax()]
        counts = np.bincount(source_id[mask][shadows[mask]], minlength=4)[1:]
        bounce.log(label, int(mask.sum()), 'lamps, building/furniture/tree shadows', counts,
                   'mean/worst', round(cover[mask].mean(), 3), round(cover[worst], 3), 'at', worst)
    close = (depth < .55).mean(axis=1)
    bounce.log('Peak coverage within 55 cm', round(close.max(), 3), 'at', close.argmax())
    if np.any(close > .60) or np.any(cover > .96):
        raise ValueError('Check for lamp self-occlusion at rows ' +
                         str(np.flatnonzero((close > .60) | (cover > .96))))
    if inventory != INVENTORY.read_bytes():
        raise ValueError('Lamp inventory changed mid-bake')
    payload = encoded.tobytes()
    OUT.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))
    published = OUT.read_bytes()
    if gzip.decompress(published) != payload:
        raise IOError('Lamp depth readback mismatch')
    bounce.log('Verified', len(payload), 'bytes, compressed to', len(published))
    bounce.log('Published SHA256', sha256(published).hexdigest())


if __name__ == '__main__':
    bake()
