"""Bake two hemispheres of multi-bounce irradiance. Requires embreex, numpy, scipy, Pillow."""
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from itertools import chain
from pathlib import Path
from time import perf_counter
import os
import gzip
import json
import struct

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
RAW = Path(os.environ.get('CAMPUS_RAW', ROOT / 'test-results/modular/raw')).resolve()
# Fit both axes to the surveyed campus, including the outlying residences
# and farm. Keep the same page and sampler budgets on mobile.
W, H, STEP, STEP_Z = 1536, 1792, 1.7, 1.9
X0, Z0 = -628, -726
# Three azimuth runs east to south. July 15 2026, 20:15 PDT at UBC:
# grid bearing 294.50202 minus 90 degrees, see the Blender July evening preset.
# The 22:30 direction is a night sky key, in the same Three axes.
LIGHTS = {'sun': (159, 32), 'gold': (204.50202, 7.54718), 'night': (212, 41)}
BOUNCES = 4
# Irradiance is stored relative to the directional key. After dark the
# sky can be much stronger than this key. Keep additional headroom in
# all three encoders and restore it once in the shader before lighting.
NIGHT_RANGE = 16
WINDOWS = json.loads((ROOT / 'src/window-finishes.json').read_bytes())
HARDWARE = np.array([int(key, 16) for key in WINDOWS['hardware']], dtype='u4')


def radiance_range(key):
    return NIGHT_RANGE if key == 'night' else 1


START = perf_counter()


def log(*args):
    print(f'{perf_counter()-START:.1f}s', *args, flush=True)


def unpack(path, ground=False, *, props=False, glazing=0, clear=(), ranges=None, building=None):
    data = gzip.decompress(path.read_bytes())
    n, count = struct.unpack_from('<II', data)
    vertices = np.frombuffer(data, '<f4', 3*n, 12 if ground else 8).reshape(-1, 3)
    offset = (12 + 12*n) if ground else (8 + 16*n + (3*n+3)//4*4)
    faces = np.frombuffer(data, '<u2' if n < 65536 else '<u4', count, offset).reshape(-1, 3)
    if ground:
        ids = np.frombuffer(data, 'u1', n*2, len(data)-2*n)[::2][faces[:, 0]]
        table = np.full((256, 3), [149, 137, 126], 'u1')
        table[[0, 2, 3, 4, 5, 7, 8]] = [102, 125, 64]
        table[[11, 13, 14, 15, 21, 22, 23]] = [84, 82, 81]
        table[[18, 19]] = [48, 68, 72]
        table[16] = [154, 119, 97]
        color = table[ids]
    else:
        # Legacy glazing occupies the final triangle groups. Remove it
        # before checking exact finish bytes so no panel is counted twice.
        if glazing:
            if glazing >= len(faces):
                raise ValueError(f'No opaque geometry left for {path}')
            faces = faces[:-glazing]
        finish = np.frombuffer(data, 'u1', 4*n, 8+12*n).reshape(-1, 4)[faces[:, 0]]
        opaque = None
        if props:
            opaque = finish[:, 3] != 0x81
        elif clear:
            panels = np.zeros(len(faces), dtype=bool)
            for swatch in clear:
                panels |= np.all(finish == [*bytes.fromhex(swatch), 1], axis=1)
            if ranges is not None:
                # Some spandrels share the same finish. Ranges refer to the
                # original triangle order, unaffected by trimming the tail.
                surveyed = np.zeros(len(faces), dtype=bool)
                for start, end in ranges:
                    surveyed[start:end] = True
                panels &= surveyed
            opaque = ~panels
        if opaque is not None and not opaque.all():
            faces, finish = faces[opaque], finish[opaque]
        color = finish[:, :3].copy()
        # Diffuse reflectance only. The separate environment pass handles specular return.
        color[finish[:, 3] == 1] = [55, 69, 78]
        metal = finish[:, 3] == 2
        color[metal] = np.round(color[metal]*.69).astype('u1')
        # Keep a separate face mask. Swatches have already lost their
        # identity in the diffuse RGB palette. Free-standing panes were
        # removed above and never become opaque emitter surfaces.
        if props or building:
            emitter = finish[:, 3] == 1
            if props and emitter.any():
                mask = np.flatnonzero(emitter)
                r,g,b = finish[mask,:3].astype('u4').T
                emitter[mask] &= ~np.isin((r << 16) | (g << 8) | b, HARDWARE)
            channel = WINDOWS['channel'].get(building)
            if channel:
                emitter |= np.all(finish == list(bytes.fromhex(channel)), axis=1)
            if emitter.any():
                color = np.column_stack((color,emitter.astype('u1')))
    return vertices, faces, color


def terrain():
    folder = RAW / 'ground'
    for tile in json.loads((folder / 'tiles.json').read_bytes()):
        yield unpack(folder / (tile+'.ubg'), True)


def detailed_facade(b):
    x, _, z = b['origin']
    return (-410 < z < 850 and abs(x - .532*z + 50) < 85) or b['code'] in ('IBLC','NEST')


@cache
def open_glazing():
    return json.loads((ROOT / 'src/open-glazing.json').read_bytes())


def opaque_building(b, detailed=True):
    """Keep solid walls, frames and simulated rooms at either level of detail."""
    suffix = '.bin' if detailed else '-far.bin'
    rule = open_glazing().get(b['code'], {})
    ranges = rule.get('ranges', (None, None))[0 if detailed else 1]
    transparent = sum(row[1 if detailed else 2] for row in b.get('glazing', []))
    return unpack(RAW / 'buildings' / (b['uid'] + suffix), glazing=transparent, building=b['code'],
                  clear=rule.get('colours', ()), ranges=ranges)


def occluders():
    folder = RAW / 'buildings'
    for b in json.loads((folder / 'index.json').read_bytes()):
        # Preserve recesses, window frames and overhangs around Main Mall.
        detailed = detailed_facade(b)
        v, f, c = opaque_building(b, detailed)
        yield v + np.float32(b['origin']), f, c
    folder = RAW / 'props'
    for tier, i, j, *_ in json.loads((folder / 'index.json').read_bytes()):
        if tier == 0:
            yield unpack(folder / f'0_{i}_{j}.bin', props=True)
    # Use the same inventory, heights and scales as src/trees.js. The
    # modular Blender export has no separate Tree_Inventory.csv.
    if __package__:
        from .oak_occluders import mall_meshes, planting
    else:
        from oak_occluders import mall_meshes, planting
    sites, roots, proxies = planting(RAW / 'trees')
    yield from mall_meshes(sites, roots)
    if not len(proxies):
        return
    # Trace a reduced ellipsoid around each remaining crown's dense core.
    x, floor, z, h, w = proxies.T
    center = np.stack([x, floor+h*.665, z], 1)
    radius = np.stack([w*.405, h*.302, w*.405], 1)
    i = np.arange(30)
    a, b = 2.399963*i, (i+.5)/len(i)*2-1
    unit = np.stack([np.cos(a)*np.sqrt(1-b*b), b, np.sin(a)*np.sqrt(1-b*b)], 1)
    v = center[:,None,:] + radius[:,None,:]*unit
    f = ConvexHull(unit).simplices + np.arange(len(x))[:,None,None]*len(unit)
    yield v.reshape(-1,3), f.reshape(-1,3), np.full((f.size//3,3), [83,110,47], 'u1')


def mesh(scene, items):
    pos, idx, colors, offset = [], [], [], 0
    for v, f, c in items:
        if len(c) != len(f) or c.shape[1] not in (3, 4, 6) or c.dtype != np.uint8:
            raise ValueError('Expected uint8 RGB plus optional emitter flag or leaf transmission')
        pos.append(v)
        idx.append(f.astype('i4') + offset)
        colors.append(c)
        offset += len(v)
    log('Building BVH', offset, 'vertices')
    geom = TriangleMesh(scene, np.ascontiguousarray(np.concatenate(pos), 'f4'), np.concatenate(idx))
    if all(c.shape[1] == 3 for c in colors):
        return geom, np.concatenate(colors)
    # Keep Embree's face order. Buildings, ground and bark without explicit
    # diffuse transmittance have zeroes in channels 3:6. The optional last
    # byte is an emission flag, independent of colour and leaf transport.
    columns = 7 if any(c.shape[1] == 4 for c in colors) else 6
    palette = np.zeros((sum(map(len, colors)), columns), dtype='u1')
    row = 0
    for c in colors:
        section = palette[row:row+len(c)]
        if c.shape[1] == 4:
            section[:, :3] = c[:, :3]
            section[:, 6] = c[:, 3]
        else:
            section[:, :c.shape[1]] = c
        row += len(c)
    return geom, palette


def sunlight(azimuth, elevation):
    a, b = np.deg2rad([azimuth, elevation])
    return np.float32([[np.cos(a)*np.cos(b), np.sin(b), np.sin(a)*np.cos(b)]])


def bake(bounces=BOUNCES, dest=RAW/'finishes', *, gold_only=False):
    if __package__:
        from .transport import DiffuseTransport
    else:
        from transport import DiffuseTransport
    scene = EmbreeScene()
    ground, tint0 = mesh(scene, terrain())
    zz, xx = np.mgrid[:H,:W]
    origins = np.stack([X0+(xx+.5)*STEP, np.full_like(xx, 220), Z0+(zz+.5)*STEP_Z], -1)
    origins = origins.astype('f4').reshape(-1, 3)
    floor = 220-scene.run(origins, np.float32([[0,-1,0]]), query='DISTANCE')
    probes = np.flatnonzero(floor > -5)
    origins[:, 1] = floor + 1.65
    # Embree scenes through this binding are immutable after first use.
    world = EmbreeScene()
    geometry, palette = mesh(world, chain(terrain(),occluders()))
    world.run(origins[probes[:1]], np.float32([[0,1,0]]))
    log(len(probes), 'probes', len(palette), 'triangles')
    suns = [sunlight(*p) for p in LIGHTS.values()]
    tracer = DiffuseTransport(world,palette,suns,bounces=bounces,gold_only=gold_only)
    # RGB irradiance integrated over the upper/lower hemisphere for each sky.
    result = np.zeros((H*W, 2+6*len(LIGHTS)), 'f4')
    nup, ndown = 72, 40
    n = nup + ndown
    theta = np.float32(np.arange(n)*2.399963)
    elev = np.float32(np.r_[(np.arange(nup)+.5)/nup, -(np.arange(ndown)+.5)/ndown])
    # Integrate each hemisphere with a blend of cosine and uniform weights.
    # A wall also uses both lobes, so retain some near-horizontal radiance.
    weights = .35 + 1.3 * np.abs(elev)

    def trace(ids):
        rng = np.random.default_rng(ids[0])
        az = theta + rng.random((len(ids),1), dtype='f4') * 6.283185
        y = elev + (rng.random((len(ids), n), dtype='f4')-.5) * np.float32(np.where(elev>0,1/nup,1/ndown))
        radial = np.sqrt(np.maximum(0,1-y*y))
        d = np.stack([np.cos(az)*radial, y, np.sin(az)*radial],-1)
        rays = d.reshape(-1,3)
        start = np.repeat(origins[ids], n, axis=0)
        r, energy = tracer.trace(start,rays,rng,far=105.)
        sky = (r>=105.).reshape(-1,n)[:, :nup]
        result[ids,0] = (sky*weights[:nup]).mean(1)
        # Eliminate indoor probes so building walls don't sample black values.
        result[ids,1] = (sky.mean(1)>.035)
        weighted = energy.reshape(-1,n,len(LIGHTS),3)
        weighted *= weights[None,:,None,None]
        result[ids,2:] = np.stack((weighted[:,:nup].mean(1),weighted[:,nup:].mean(1)),axis=2).reshape(-1,6*len(LIGHTS))

    with ThreadPoolExecutor(8) as pool:
        blocks = np.array_split(probes, len(probes)//2048+1)
        for i,_ in enumerate(pool.map(trace, blocks)):
            if i%50 == 0:
                log('tracing', i, '/', len(blocks))

    field = result.reshape(H,W,-1)
    good = field[:,:,1] > 0
    nearest = tuple(distance_transform_edt(~good, return_distances=False, return_indices=True))
    # Diffuse convolution across probe cells. Fill solid interiors before filtering.
    for i in range(field.shape[2]):
        field[:,:,i] = gaussian_filter(field[:,:,i][nearest], .55 if i==0 else .82)
    heights = floor.reshape(H,W)[nearest]
    for k, (key, angles) in enumerate(LIGHTS.items()):
        if gold_only and key != 'gold':
            continue
        planes = np.empty((2,H,W,4),'f4')
        planes[0,:,:,:3] = field[:,:,2+6*k:5+6*k]
        planes[1,:,:,:3] = field[:,:,5+6*k:8+6*k]
        planes[:,:,:,:3] = np.sqrt(planes[:,:,:,:3]*(2./radiance_range(key)))
        planes[0,:,:,3] = field[:,:,0]
        planes[1,:,:,3] = (heights+8)/127.5
        raw = np.round(planes.clip(0,1)*255).astype('u1').tobytes()
        data = gzip.compress(raw, compresslevel=6, mtime=0)
        (dest / (key+'-gi.bin')).write_bytes(data)
        log(key, len(data), 'bytes')
    info = dict(width=W, height=H, step=STEP, stepZ=STEP_Z, origin=[X0,Z0], lights=LIGHTS,
                bounces=bounces, nightRange=NIGHT_RANGE, samples=[nup,ndown])
    (dest/'gi.json').write_text(json.dumps(info)+'\n')


if __name__ == '__main__':
    bake()
