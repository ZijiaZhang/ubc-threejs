"""Trace one campus-wide, shared Embree scene for the surface atlas.

AtlasTracer.sample takes world-space metre positions and outward unit normals.
The ten returned float32 channels are sky access and three linear RGBs in
sun, gold, night order. Filter before clamping and square-root encoding.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import operator

import numpy as np
from embreex.rtcore_scene import EmbreeScene
from scipy.spatial import ConvexHull

if __package__:
    from . import bounce as b, oak_occluders as oaks
    from .transport import DiffuseTransport
else:
    import bounce as b
    import oak_occluders as oaks
    from transport import DiffuseTransport


def _museum():
    # The interior has its own compact vertex stream, in addition to the
    # opaque BETY exterior already present in the building inventory.
    if __package__:
        from .atlas_meshes import list_meshes, read_mesh_rgb
    else:
        from atlas_meshes import list_meshes, read_mesh_rgb
    for row in list_meshes():
        if row['kind'] == 'museum' and row['id'] != 'beaty/Glazing':
            xyz, faces, _, colors = read_mesh_rgb(row)
            yield xyz, faces, colors


def _world():
    """All building and prop faces, including separately streamed detail."""
    b.log('Atlas: ground and full building meshes')
    yield from b.terrain()
    for item in json.loads((b.RAW/'buildings/index.json').read_bytes()):
        p, f, c = b.opaque_building(item, detailed=True)
        yield p + np.float32(item['origin']), f, c
    b.log('Atlas: prop tiers 0, 1, 2 and museum')
    folder = b.RAW/'props'
    for tier, i, j, *_ in json.loads((folder/'index.json').read_bytes()):
        yield b.unpack(folder/f'{tier}_{i}_{j}.bin', props=True)
    yield from _museum()
    sites, roots, proxies = oaks.planting(b.RAW/'trees')
    b.log('Atlas: Main Mall oaks', len(sites), 'other tree crowns', len(proxies))
    yield from oaks.mall_meshes(sites, roots)
    if len(proxies):
        # The same non-oak canopy approximation as bounce.occluders().
        x, floor, z, h, w = proxies.T
        center = np.stack([x, floor+h*.665, z], 1)
        radius = np.stack([w*.405, h*.302, w*.405], 1)
        i = np.arange(30)
        a, u = 2.399963*i, (i+.5)/len(i)*2-1
        unit = np.stack([np.cos(a)*np.sqrt(1-u*u), u, np.sin(a)*np.sqrt(1-u*u)], 1)
        p = center[:, None, :] + radius[:, None, :]*unit
        f = ConvexHull(unit).simplices + np.arange(len(x))[:, None, None]*len(unit)
        yield p.reshape(-1, 3).astype('f4'), f.reshape(-1, 3), np.full((f.size//3, 3), [83, 110, 47], 'u1')


def _directions(n, samples, rng):
    # A stable orthonormal basis for all six major axes (Duff et al.).
    x, y, z = n.T
    sign = np.copysign(np.float32(1), z)
    a = -1/(sign+z)
    bxy = x*y*a
    u = np.stack((1+sign*x*x*a, sign*bxy, -sign*x), axis=1)
    v = np.stack((bxy, sign+y*y*a, -y), axis=1)
    # Stratified cosine-weighted disk radii and a different rotation per
    # texel. A single direction set and light path serves all three skies.
    k = np.arange(samples, dtype='f4')[None, :]
    r2 = (k+rng.random((len(n), samples), dtype='f4'))/samples
    theta = k*np.float32(2.39996323) + rng.random((len(n), 1), dtype='f4')*np.float32(2*np.pi)
    r = np.sqrt(r2)
    rays = np.sqrt(1-r2)[..., None]*n[:, None]
    rays += (r*np.cos(theta))[..., None]*u[:, None]
    rays += (r*np.sin(theta))[..., None]*v[:, None]
    return rays.reshape(-1, 3)


class AtlasTracer:
    """One geometry build and persistent workers across all chart batches."""
    def __init__(self, workers=10, *, meshes=None):
        workers = operator.index(workers)
        if workers < 1:
            raise ValueError('workers must be positive')
        self.world = EmbreeScene()
        self.geometry, palette = b.mesh(self.world, _world() if meshes is None else meshes)
        # Trigger Embree's lazy build before the first concurrent query.
        self.world.run(np.float32([[0, 220, 0]]), np.float32([[0, -1, 0]]))
        keys = ('sun', 'gold', 'night')
        self.transport = DiffuseTransport(self.world, palette,
                                          [b.sunlight(*b.LIGHTS[key]) for key in keys], bounces=b.BOUNCES)
        self.gain = np.repeat(np.float32([4/b.radiance_range(key) for key in keys]), 3)
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix='atlas')
        b.log('Atlas ready:', len(palette), 'faces,', workers, 'workers,', b.BOUNCES, 'bounces')

    def sample(self, xyz, normals, seed, samples=6):
        xyz = np.ascontiguousarray(xyz, dtype='f4')
        normals = np.ascontiguousarray(normals, dtype='f4')
        samples = operator.index(samples)
        if xyz.ndim != 2 or xyz.shape[1] != 3 or normals.shape != xyz.shape or samples < 1:
            raise ValueError('Expected two Nx3 arrays and a positive sample count')
        if not np.isfinite(xyz).all() or not np.isfinite(normals).all():
            raise ValueError('Non-finite atlas receiver')
        result = np.empty((len(xyz), 10), dtype='f4')
        # Bound temporary storage by worker count. Fixed batch seeds make
        # retries independent of scheduling and worker count.
        size = max(1, 49152//samples)
        seed = operator.index(seed) & 0xffffffffffffffff

        def trace(first):
            span = slice(first, first+size)
            rng = np.random.default_rng([seed, first])
            n = normals[span]
            length = np.sqrt(np.einsum('ij,ij->i', n, n))
            if np.any(length < 1e-7):
                raise ValueError('Zero length atlas normal')
            n = n / length[:, None]
            p = xyz[span]
            # A millimetre at Main Mall, with extra room for float32 error
            # near the outer campus. Stay below the thinnest stone reveals.
            offset = .001 + 5e-7*np.max(np.abs(p), axis=1)
            start = np.repeat(p + offset[:, None]*n, samples, axis=0)
            rays = _directions(n, samples, rng)
            dist, energy = self.transport.trace(start, rays, rng, far=115.)
            batch = result[span]
            batch[:, 0] = (dist >= 115.).reshape(-1, samples).mean(axis=1, dtype='f4')
            batch[:, 1:] = energy.reshape(-1, samples, 9).mean(axis=1)*self.gain

        for _ in self.pool.map(trace, range(0, len(xyz), size)):
            pass
        return result

    def close(self):
        self.pool.shutdown(wait=True)
        self.transport = self.geometry = self.world = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
