"""Static Main Mall oak geometry for the campus Embree irradiance bake."""
import gzip
from io import BytesIO
import subprocess
import json
from pathlib import Path

import numpy as np
import shapely
from PIL import Image

if __package__:
    from .transport import _linear
else:
    from transport import _linear

ROOT = Path(__file__).resolve().parents[2]
TREES = ROOT / 'public' / 'trees'
OAK = TREES / 'red-oak'
T_MAX = np.float32([.24, .38, .12])


def planting(directory):
    # The same tagged species and signed 1/2048 axes as pack-plants.mjs.
    mall = directory / 'mall.json'
    sites = json.loads((mall if mall.exists() else TREES / 'mall.json').read_bytes())
    manifest = json.loads((directory / 'canopy.json').read_bytes())
    with gzip.open(directory / 'canopy.bin') as f:
        data = f.read()
    n = manifest['trees']
    types = np.frombuffer(data, 'u1', n, manifest['species']) & 127
    roots = np.frombuffer(data, '<f4', 3*n, manifest['roots']).reshape(n,3)
    basis = np.frombuffer(data, '<i2', 9*n, manifest['axes']).reshape(n,9).astype('f4')/2048
    if sorted(s[0] for s in sites) != np.flatnonzero(types == 127).tolist():
        raise ValueError('Main Mall oak indices do not match the current tree export')
    other = types != 127
    models = manifest['models']
    h = np.float32([m.get('height', 19) for m in models])[types[other]]
    w = np.float32([m.get('width', 15) for m in models])[types[other]]
    height = h*np.abs(basis[other,4])
    width = w*np.hypot(basis[other,0],basis[other,6])
    if np.any(height <= 0) or np.any(width <= 0):
        raise ValueError('Nonpositive tree scale in canopy.bin')
    return sites, roots.copy(), np.column_stack((roots[other],height,width))


def model_bytes():
    # Reuse the browser's lossless delta/residual decoder. stdout holds
    # only the restored model, so a bake never alters the published tree.
    script = '''
        import {readFileSync} from 'node:fs'
        import {gunzipSync} from 'node:zlib'
        import {oakParts, restoreOak} from './src/oak-codec.js'
        const parts = oakParts.map(s => gunzipSync(readFileSync('public/trees/red-oak/model/'+s+'.bin')))
        process.stdout.write(Buffer.from(restoreOak(parts)))
    '''
    return subprocess.check_output(['node', '--input-type=module', '-e', script], cwd=ROOT)


def image_source(name):
    path = OAK / name
    if path.exists():
        return path
    # pack-scans.mjs stores complete WebP bytes in a series of plain chunks.
    manifest = (ROOT/'src/scan-parts.js').read_text(encoding='utf8')
    parts = json.loads(manifest.split('export const scanParts =', 1)[1].strip().rstrip(';'))
    return BytesIO(b''.join((ROOT/'public'/p).read_bytes()
                            for p in parts['./trees/red-oak/'+name]))


def _smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _surface(data, s):
    n = s['n']
    v = np.frombuffer(data, '<i2', 3*n, s['p']).reshape(n, 3).astype('f4') / 1024
    f = np.frombuffer(data, '<u2' if n < 65536 else '<u4', s['count'], s['idx'])
    rgb = np.frombuffer(data, 'u1', 3*n, s['rgb']).reshape(n, 3).astype('f4') / 255
    return v, f.reshape(-1, 3).astype('i4'), rgb


def _srgb(rgb):
    u = np.clip(rgb, 0, 1)
    return np.rint(255 * np.where(u <= .0031308, 12.92*u, 1.055*u**(1/2.4) - .055)).astype('u1')


def _outline(alpha):
    """Trace the largest connected blade, including its petiole and lobes."""
    def edges(mask):
        y, x = np.nonzero(np.diff(mask, axis=0, prepend=False, append=False))
        start = np.column_stack((x, y))
        return np.stack((start, start + [1, 0]), axis=1)

    mask = alpha >= .38*255
    segments = np.concatenate((edges(mask), edges(mask.T)[:, :, ::-1]))
    rings = shapely.polygonize(shapely.linestrings(segments))
    poly = max(shapely.get_parts(rings), key=lambda p: p.area)
    poly = shapely.Polygon(poly.exterior)
    # Use up to 30 perimeter vertices. Constrained triangulation preserves
    # the gaps between lobes that an ordinary Delaunay hull would cover.
    lo, hi = 0., float(max(mask.shape))
    for _ in range(18):
        mid = (lo + hi)*.5
        if len(poly.simplify(mid).exterior.coords) > 31:
            lo = mid
        else:
            hi = mid
    outline = poly.simplify(hi)
    tris = shapely.constrained_delaunay_triangles(outline)
    points = shapely.get_coordinates(tris).reshape(-1, 4, 2)[:, :3]
    xy, indices = np.unique(points.reshape(-1, 2), axis=0, return_inverse=True)
    faces = indices.reshape(-1, 3)
    # Subdivide the broadest interior facet for finer local vein response.
    big = np.argmax(shapely.area(shapely.get_parts(tris)))
    a, b, c = faces[big]
    k = len(xy)
    xy = np.vstack((xy, points[big].mean(0)))
    faces[big] = [a, b, k]
    faces = np.vstack((faces, [b, c, k], [c, a, k]))
    # Correct the simplification's area and centroid bias against the actual
    # alpha mask. Light transmission is handled exclusively by the material.
    center = np.array(np.nonzero(mask)).mean(1)[::-1] + .5
    xy = center + (xy - outline.centroid.coords[0]) * np.sqrt(mask.sum()/outline.area)
    return xy.astype('f4'), faces.astype('i4')


def _optics(tex, thickness, triangles):
    # Centroids of 16² equal-area subtriangles. Reject transparent samples
    # before decoding RGB. The detail map's blue channel is already linear.
    u, v = (np.indices((16, 16), dtype='f4').reshape(2, -1) + 1/3) / 16
    mirror = u + v > 1
    u[mirror], v[mirror] = 1 - u[mirror], 1 - v[mirror]
    uv = np.column_stack((u, v, 1-u-v)) @ triangles
    x, y = uv.clip(0, np.array(tex.shape[1::-1])-1).astype('i4').transpose(2, 0, 1)
    samples = tex[y, x]
    active = samples[:, :, 3] >= .38*255
    a = _linear(samples[:, :, :3]) * np.float32([1.02, 1.14, 1.01])
    t = a * np.float32([.70, .78, .43]) * np.exp2(2.8*(.42 - thickness[y, x, None].astype('f4')/255))
    # Store sorted samples and prefix sums per color channel so each tree's
    # tint can be applied *before* clipping, without a faces x samples buffer.
    keep = active.any(1)
    means = a[keep].mean(axis=1, where=active[keep, :, None])
    response = []
    for i in np.flatnonzero(keep):
        values = np.sort(t[i, active[i]], axis=0)
        prefix = np.vstack((np.zeros((1, 3), 'f4'), values.cumsum(0)))
        response.append((values, prefix))
    return keep, means, response


def _transmission(tint, response):
    """Average min(T_MAX, sample * tint) exactly over visible samples."""
    limit = T_MAX / np.maximum(tint, 1e-12)
    result = np.empty((len(tint), len(response), 3), 'f4')
    for i, (values, prefix) in enumerate(response):
        for c in range(3):
            n = np.searchsorted(values[:, c], limit[:, c])
            total = prefix[n, c]*tint[:, c] + (len(values)-n)*T_MAX[c]
            result[:, i, c] = total / len(values)
    return np.rint(255 * result.reshape(-1, 3)).astype('u1')


def _leaves(data, s):
    v, f, rgb = _surface(data, s)
    uv = np.frombuffer(data, '<f2', 2*len(v), s['uv']).reshape(-1, 2).astype('f4')
    # Each four-vertex leaf has its own UE corner ordering. Recover its local
    # axes from the actual UVs, including mirrored cards. flipY is false.
    if not np.all(f.reshape(-1, 6) // 4 == np.arange(len(v)//4)[:, None]):
        raise ValueError('Expected two adjacent triangles per packed oak leaf')
    with Image.open(image_source(s['map'])) as image:
        atlas = np.asarray(image.convert('RGBA'))
    with Image.open(image_source('leaf-detail.webp')) as image:
        thickness = np.asarray(image.getchannel('B'))
    if atlas.shape[:2] != thickness.shape or any(d % 2 for d in thickness.shape):
        raise ValueError('Expected matching 2x2 red-oak leaf and detail atlases')
    # The packed tint is constant across each quad, independent of the tree.
    tile = np.rint(rgb[::4]*255).astype('i4') @ [1, 2, 3] % 4
    h, w = np.array(thickness.shape) // 2
    for i in range(4):
        row, col = divmod(i, 2)
        box = np.s_[row*h:(row+1)*h, col*w:(col+1)*w]
        tex = atlas[box]
        xy, triangles = _outline(tex[:, :, 3])
        keep, sample, response = _optics(tex, thickness[box], xy[triangles])
        shape = xy / np.float32([w, h])
        sel = tile == i
        coords = uv.reshape(-1, 1, 4, 2)[sel]
        weights = 1 - np.abs(coords - shape[None, :, None, :])
        cards = v.reshape(-1, 4, 3)[sel]
        center = cards.mean(axis=1, keepdims=True)
        cards = center + 1.095*(cards - center)
        blade = (weights.prod(axis=-1) @ cards).reshape(-1, 3)
        tint = rgb[::4][sel]
        faces = triangles[keep] + len(shape)*np.arange(len(tint), dtype='i4')[:, None, None]
        albedo = tint[:, None, :] * sample[None, :, :]
        yield blade, faces.reshape(-1, 3), albedo.reshape(-1, 3), tint, response


def mall_meshes(sites, roots):
    """Yield (world vertices, local faces, sRGB reflectance + linear transmission)."""
    info = json.loads((OAK / 'oak.json').read_bytes())
    data = model_bytes()
    wood, wf, tint = _surface(data, info['branches'][3])
    paths = []
    points, indices = [wood], [wf]
    offset, first = len(wood), len(wf)
    leaf_albedo = []
    for blade, lf, rgb, leaf_tint, response in _leaves(data, info['foliage'][2]):
        paths.append((slice(first, first + len(lf)), leaf_tint, response))
        points.append(blade)
        indices.append(lf + offset)
        leaf_albedo.append(rgb)
        offset += len(blade)
        first += len(lf)
    faces = np.vstack(indices)
    with Image.open(image_source('bark.webp')) as image:
        sample = np.asarray(image.convert('RGB').resize((256, 384)))
    bark = _linear(sample).mean((0, 1))

    # Replicate the static part of src/oaks.js before instance scale and yaw.
    x, y, z = np.vstack(points).T
    wx, wy, wz = wood.T
    stem = (1 - _smooth(.23, .65, np.hypot(wx, wz))) * (1 - _smooth(2.6, 4.3, wy))
    base = 1 - _smooth(-.1, 1.15, wy)
    ridge = 5 * np.arctan2(wz, wx + 1e-6)
    lift = _smooth(1.8, 9.7, y)
    lean = .21 * _smooth(0, 3, y) * (1 - lift)
    bark_albedo = (tint * (1 - .38 * base[:, None]))[wf].mean(1) * bark
    albedo = np.vstack([bark_albedo, *leaf_albedo])
    for index, height, width, yaw, uid, _ in sites:
        root = roots[index]
        phase = root[0] * .714 + root[2] * 1.439
        gain = 1 + stem * (.34 + .10*np.cos(phase) + base*(.72 + .23*np.sin(ridge + phase)))
        a = x.copy()
        b = z.copy()
        a[:len(wood)] *= gain
        b[:len(wood)] *= gain
        a += np.cos(phase)*lean + np.sin(y*.75 + phase)*.26*lift
        b += np.sin(phase*.7)*lean + np.cos(phase*.5)*.26*lift
        up = y + .042*(x*np.sin(phase) + z*np.cos(phase))*(1 - lift)
        h = width / info['width']
        c, s = np.float32([h*np.cos(yaw), h*np.sin(yaw)])
        world = np.column_stack((c*a + s*b, up*(height/info['height']), c*b - s*a))
        brightness = .94 + .09*np.sin(uid*1.97)
        hue = .078*np.cos(uid*4.145)
        instance = np.float32([brightness+hue, brightness, brightness-.76*hue])
        colors = np.zeros((len(faces), 6), dtype='u1')
        colors[:, :3] = _srgb(albedo*instance)
        for section, leaf_tint, response in paths:
            colors[section, 3:] = _transmission(leaf_tint*instance, response)
        vertices = np.ascontiguousarray(world + root, 'f4')
        # A few tiny branch tips collapse at float32 campus coordinates.
        p, q, r = vertices[wf].transpose(1, 0, 2)
        keep = np.ones(len(faces), dtype=bool)
        keep[:len(wf)] = np.linalg.norm(np.cross(q-p, r-p), axis=-1) > 2e-9
        yield vertices, faces[keep], colors[keep]
