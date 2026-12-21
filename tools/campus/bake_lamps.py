"""Bake the fixed lamp diffuse field after the terrain and lamp-depth passes.

python -B tools/campus/bake_lamps.py
Outputs are gzip-compressed RGBA8 atlases for src/baked-lamps.js. Only
the small west portal chart is needed at dusk. At night the same chart
shares the street volume's texture and sampler.
"""
import gzip
import json
import re
import struct

import numpy as np
from scipy.ndimage import distance_transform_edt

if __package__:
    from . import bounce
else:
    import bounce

OUT = bounce.ROOT / 'test-results/baked-lamps'
GRID = (576, 512)
WIDTH, HEIGHT = 4096, 3968
PORTAL_W, PORTAL_H = 69*33, 97
GROUND, VOLUME = 169, 1744
LAYERS = 10
STEPS = np.arange(1, LAYERS+1, dtype='f4')
HEIGHTS = STEPS*(.28 + .058*STEPS)
ORIGIN = np.float32([-640, -720])


def smooth(a, b, x):
    q = np.clip((x-a)/(b-a), 0, 1)
    return q*q*(3-2*q)


def encode(moment, up, lateral):
    # The positive part of a cosine averages to 1/pi over horizontal
    # azimuths. Restore the mean wall illumination lost by summing lights
    # from opposite sides, keeping the original floor response intact.
    vertical = moment[..., 1]
    ambient = np.maximum(0, up - np.maximum(0, vertical))
    loss = np.maximum(0, lateral - np.hypot(moment[..., 0], moment[..., 2])) / np.pi
    correction = np.minimum(loss, np.abs(vertical))
    vertical -= correction*np.sign(vertical)
    ambient += correction
    # Signed first moment, with a separate diffuse floor for occluded
    # surfaces and opposed light. Log coding preserves the falloff tails.
    rgb = 128 + 10*np.sign(moment)*np.log2(1+128*np.abs(moment))
    a = 25*np.log2(1+1024*ambient)
    return np.rint(np.concatenate([rgb, a[..., None]], axis=-1)).clip(0, 255).astype('u1')


def portal():
    source = (bounce.ROOT/'src/entrances.js').read_text(encoding='utf8')
    block = re.search(r'const portal\s*=\s*\[(.*?)\];', source, re.S)[1]
    centers = [json.loads(s) for s in re.findall(r'\[[^\]]+\]', block)]
    if len(centers) != 7:
        raise ValueError('Check west portal light profiles')
    z, x = np.indices((PORTAL_H, PORTAL_W), dtype='f4')
    p = np.stack((42 + (x % 69)*.25, 83 + (x//69)*.3125, -69.5 + z*.25), axis=2)
    moment = np.zeros_like(p)
    up = np.zeros(p.shape[:2], 'f4')
    lateral = np.zeros_like(up)
    for i, center in enumerate(centers):
        power, reach, shade = (4, 6, .35) if not i else (3, 5.8, 1) if i < 3 else (1.35, 3.8, .12)
        d = np.float32(center) - p
        r2 = np.sum(d*d, axis=2)
        direction = d/np.sqrt(np.maximum(.01, r2))[..., None]
        edge = np.maximum(0, 1 - r2/reach**2)
        beam = 1 - shade + shade*smooth(.45, .94, direction[..., 1])
        energy = power*edge**2*beam/(.22+r2)*(1 - smooth(91.8, 93, p[..., 1]))
        moment += energy[..., None]*direction
        up += energy*np.maximum(0, direction[..., 1])
        lateral += energy*np.hypot(direction[..., 0], direction[..., 2])
    return encode(moment, up, lateral)


def lamp_grid(atlas, lamps):
    # Follow street-light.js: nearest four by squared separation / height².
    # The shader has no candidate list or per-lamp light calculations.
    grid, lenses = {}, {}
    packed = np.floor(lamps * [24, 512, 20, 28, 500, 1] + .5)
    packed[:, 0] += 640*24
    packed[:, 2] += 720*20
    for i, (x, y, z, h, r, kind) in enumerate(lamps):
        u, v = (np.array([x, z])-ORIGIN)/6-.5
        reach = min(24, 3*h + 3)
        radius = (reach + 4.25)/6
        for b in range(int(np.ceil(v-radius)), int(np.floor(v+radius))+1):
            for a in range(int(np.ceil(u-radius)), int(np.floor(u+radius))+1):
                d2 = (a-u)**2 + (b-v)**2
                if d2 > radius**2 or not (0 <= a < GRID[1] and 0 <= b < GRID[0]):
                    continue
                grid.setdefault((b, a), []).append((d2/max(1, h*h), i))
                if max(abs(a-u), abs(b-v)) <= .5 + (r+.08)/6:
                    lenses.setdefault((b, a), []).append(i)
        # Retain only the position and diffuser profile required for emission.
        px, py, pz, _, pr, t = map(int, packed[i])
        atlas[0, 2304+2*i:2306+2*i] = [
            [px & 255, px >> 8, py & 255, py >> 8], [pz & 255, pz >> 8, pr, t]]
    if len(lamps) > (WIDTH-2304)//2 or len(grid) > ((HEIGHT-VOLUME)//9*455)//11:
        raise ValueError('Lamp field exceeds the atlas')
    candidates = np.full((*GRID, 4), -1, 'i4')
    records = atlas[PORTAL_H:GROUND].reshape(*GRID, 4)
    cells = np.array(sorted(grid), 'i4')
    # Sorting by world coordinate improves coherence at neighbouring cells.
    decoded = packed / [24, 512, 20, 28, 500, 1]
    decoded[:, [0, 2]] += ORIGIN
    extra = 0
    for j, (b, a) in enumerate(cells):
        ids = [i for _, i in sorted(grid[b, a])[:4]]
        candidates[b, a, :len(ids)] = ids
        heads = lenses.get((b, a), [])
        lens = heads[0]+1 if heads else 0
        if len(heads) > 1:
            # Rare shared cells contain a tiny 12.5 cm nearest-lens map.
            # No runtime loop, even on the paired garden fittings.
            zz, xx = (np.indices((48, 48), dtype='f4')+.5)/8
            xx += 6*a + ORIGIN[0]
            zz += 6*b + ORIGIN[1]
            p = decoded[heads]
            best = ((xx[..., None]-p[:, 0])**2 + (zz[..., None]-p[:, 2])**2).argmin(axis=2)
            ix = np.array(heads)[best] + 1
            col, row = 2304 + 48*(extra % 37), 1 + 48*(extra//37)
            if row+48 > PORTAL_H:
                raise ValueError('Too many shared lens cells')
            atlas[row:row+48, col:col+48, 0] = ix & 255
            atlas[row:row+48, col:col+48, 1] = ix >> 8
            lens = 32768 + extra
            extra += 1
        records[b, a] = [(j+1) & 255, (j+1) >> 8, lens & 255, lens >> 8]
    bounce.log(len(cells), 'lit cells,', len(lenses), 'lens cells,', extra, 'shared')
    return np.float32(decoded), cells, candidates


def terrain_scene():
    folder = bounce.RAW/'ground'
    xyz, indices, start = [], [], 0
    for name in json.loads((folder/'tiles.json').read_bytes()):
        buf = gzip.decompress((folder/(name+'.ubg')).read_bytes())
        n, count, paint = struct.unpack_from('<III', buf)
        xyz.append(np.frombuffer(buf, '<f4', 3*n, 12).reshape(-1, 3))
        faces = np.frombuffer(buf, '<u2' if n < 65536 else '<u4', count-paint, 12+12*n)
        indices.append(faces.reshape(-1, 3).astype('i4') + start)
        start += n
    world = bounce.EmbreeScene()
    mesh = bounce.TriangleMesh(world, np.concatenate(xyz), np.concatenate(indices))
    return world, mesh


def shadow(maps, ids, d, distance, nl):
    # Lamp-to-receiver octahedral coordinates and the same four PCF taps
    # and slope-dependent depth bias used by the live shader.
    x, y, z = d.T
    scale = 64/np.maximum(.0001, np.abs(x)+np.abs(y)+np.abs(z))
    u, v = 63.5 - (x+z)*scale, 63.5 - (z-x)*scale
    a, b = np.floor(u).astype('i4'), np.floor(v).astype('i4')
    fu, fv = u - a, v - b
    bias = .09 + distance*(.012+.04*(1-nl))

    def tap(i, j):
        t = maps[ids, np.clip(j, 0, 127), np.clip(i, 0, 127)]
        return smooth(distance-bias, distance-.05*bias, t)

    value = ((1-fv)*((1-fu)*tap(a,b)+fu*tap(a+1,b))
             + fv*((1-fu)*tap(a,b+1)+fu*tap(a+1,b+1)))
    return np.where(y > .02, value, 1)


def irradiance(p, ids, lamps, maps, floor):
    moment = np.zeros_like(p)
    up, warm, total, lateral = np.zeros((4, len(p)), 'f4')
    for seq in ids.T:
        row = np.flatnonzero(seq >= 0)
        if not len(row):
            break
        light = lamps[seq[row]]
        d = light[:, :3] - p[row]
        d2 = np.einsum('ij,ij->i', d, d)
        reach = np.minimum(24, 3*light[:, 3]+3)
        active = (d2 < reach**2) & (d2 >= light[:, 4]**2)
        row, light, d, d2, reach = (q[active] for q in (row, light, d, d2, reach))
        dist = np.sqrt(d2)
        direction = d/dist[:, None]
        ly = direction[:, 1]
        post, globe = light[:, 5] == 3, light[:, 5] == 0
        beam = np.where(globe, .41+.59*np.maximum(0, ly),
                        np.where(post, .35+.65*smooth(-.2, .44, ly), smooth(.025, .49, ly)))
        power = np.where(globe, .55, np.where(post, .44, .82))*light[:, 3]**2
        energy = power*beam*(1-smooth(.4*reach, reach, dist))/(.24+d2)
        nl = np.maximum(0, ly) if floor else np.full_like(ly, .5)
        visible = energy*shadow(maps, seq[row], d, dist, nl)
        moment[row] += visible[:, None]*direction
        lateral[row] += visible*np.hypot(direction[:, 0], direction[:, 2])
        up[row] += visible*np.maximum(0, ly) + .034*energy
        weight = visible + .034*energy
        warm[row] += weight*(light[:, 5] > 1.5)
        total[row] += weight
    encoded = encode(moment, up, lateral)
    tint = np.rint(255*warm/np.maximum(total, 1e-10)).astype('u1')
    return encoded, tint


def bake_cells(world, atlas, lamps, cells, candidates, maps, start):
    # A 25 cm floor chart shares every third post with the elevated slices.
    # Sample the actual walking surface, including curbs and graded roads.
    n = len(cells)
    xz = cells[:, ::-1]*6 + ORIGIN
    def points(size):
        z, x = np.indices((size, size), dtype='f4') * (6/(size-1))
        p = np.empty((n, size, size, 3), 'f4')
        p[..., 0] = xz[:, None, None, 0] + x
        p[..., 2] = xz[:, None, None, 1] + z
        p[..., 1] = 220
        coord = cells[:, None, None] + np.stack((z == 6, x == 6), axis=-1)
        return p, candidates[coord[..., 0], coord[..., 1]]
    p, ids = points(25)
    p[..., 1] -= world.run(p.reshape(-1,3), np.float32([[0,-1,0]]), query='DISTANCE').reshape(n,25,25)
    # Some cells straddle cut-outs for stairs. Extend the nearest edge height
    # as a coordinate reference only. These points never change the mesh.
    missing = p[..., 1] < -5
    for i in np.flatnonzero(missing.any(axis=(1,2))):
        if missing[i].all():
            lamp = lamps[ids[i, 0, 0, 0]]
            p[i, :, :, 1] = lamp[1] - lamp[3]
        else:
            nearest = tuple(distance_transform_edt(missing[i], return_distances=False, return_indices=True))
            p[i, :, :, 1] = p[i, :, :, 1][nearest]
    encoded, tint = irradiance(p.reshape(-1,3), ids.reshape(-1,4), lamps, maps, True)
    ground = encoded.reshape(n,25,25,4)
    grid = np.empty((n, LAYERS+1, 9, 9, 4), 'u1')
    altitude = np.rint(p[:, ::3, ::3, 1]*256).astype('i4')
    grid[:, 0, ..., 0] = altitude >> 8
    grid[:, 0, ..., 1] = altitude & 255
    grid[:, 0, ..., 2] = tint.reshape(n,25,25)[:, ::3, ::3]
    upper = np.repeat(p[:, None, ::3, ::3], LAYERS, axis=1)
    upper[..., 1] += HEIGHTS[None, :, None, None]
    upper_ids = np.repeat(ids[:, None, ::3, ::3], LAYERS, axis=1)
    encoded, tint = irradiance(upper.reshape(-1,3), upper_ids.reshape(-1,4), lamps, maps, False)
    grid[:, 1:] = encoded.reshape(n,LAYERS,9,9,4)
    grid[:, 0, ..., 3] = tint.reshape(n,LAYERS,9,9)[:, 4]
    for i in range(n):
        k = start + i
        x, y = (k%163)*25, GROUND+(k//163)*25
        atlas[y:y+25, x:x+25] = ground[i]
        for j in range(LAYERS+1):
            unit = k*(LAYERS+1)+j
            x, y = (unit%455)*9, VOLUME+(unit//455)*9
            atlas[y:y+9, x:x+9] = grid[i, j]


def shared_edges(atlas, cells):
    # Inside a stair cut-out two adjacent tiles may have chosen different
    # valid edge heights. Canonicalize shared samples, including corners.
    for size, across, top, planes in ((25, 163, GROUND, 1), (9, 455, VOLUME, LAYERS+1)):
        z, x = np.indices((size, size), dtype='i4')
        edge = (x == 0) | (z == 0) | (x == size-1) | (z == size-1)
        x, z = x[edge], z[edge]
        key = (cells[:, 1] + cells[:, 0]*65536)[:, None]*(size-1) + x + z*65536
        _, first, group = np.unique(key.ravel(), return_index=True, return_inverse=True)
        ref = first[group]
        for plane in range(planes):
            slot = np.arange(len(cells), dtype='i4')[:, None]*planes + plane
            ix = ((slot % across)*size + x).ravel()
            iz = (top + (slot // across)*size + z).ravel()
            atlas[iz, ix] = atlas[iz[ref], ix[ref]]


def publish(name, data):
    raw = data.tobytes()
    file = OUT/(name+'.bin')
    file.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
    if gzip.decompress(file.read_bytes()) != raw:
        raise IOError('Atlas readback failed')
    bounce.log(name, len(raw), 'bytes, compressed to', file.stat().st_size)


def bake():
    OUT.mkdir(exist_ok=True, parents=True)
    chart = portal()
    publish('baked-portal', chart)
    atlas = np.zeros((HEIGHT, WIDTH, 4), 'u1')
    atlas[:PORTAL_H, :PORTAL_W] = chart
    folder = bounce.RAW / 'finishes'
    lamps = np.array(json.loads((folder/'street-lamps.json').read_bytes()))
    buf = gzip.decompress((folder/'lamp-depth.bin').read_bytes())
    maps = np.frombuffer(buf, 'u1').reshape(len(lamps), 128, 128)
    maps = (maps.astype('f4')/255)**2 * 24
    lights, cells, candidates = lamp_grid(atlas, lamps)
    world, mesh = terrain_scene()
    block = 192
    for j in range(0, len(cells), block):
        if j % (block*10) == 0:
            bounce.log('Baking lamp volumes', j, '/', len(cells))
        bake_cells(world, atlas, lights, cells[j:j+block], candidates, maps, j)
    shared_edges(atlas, cells)
    publish('baked-lamps', atlas)


if __name__ == '__main__':
    bake()
