"""Collapse the whale's split lightmap UVs back onto its original smooth mesh.

Run after bake_beaty.py with Python, NumPy and Pillow:
  python tools/campus/pack_vertex_light.py test-results/atlas-beaty-12/out/417
Pass a published v1/417 directory instead to reproduce the older bake.
"""
import argparse
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

if __package__:
    from .atlas_layout import COLUMNS, PAGE
    from .atlas_meshes import PUBLIC, _museum
    from .publish_lightmaps import LAYERS, MAX_BATCH, check, decode, groups, read_unit
else:
    from atlas_layout import COLUMNS, PAGE
    from atlas_meshes import PUBLIC, _museum
    from publish_lightmaps import LAYERS, MAX_BATCH, check, decode, groups, read_unit


def layout(data, faces, count):
    """Reconstruct the desktop chart topology, retaining every seam copy."""
    n, m, k, version = struct.unpack_from('<4I', data)
    check(version == 1 and n == count, 'Atlas and exhibit vertex counts differ')
    size = n + m
    lanes = np.frombuffer(data, 'u1', 4*size, 16).reshape(4, size)
    planes = lanes.cumsum(axis=1, dtype='u1').astype('i4')
    uv = (planes[::2] + 256*planes[1::2]).T
    check(not np.any(uv == 65535), 'Unmapped exhibit vertices')
    copies = np.frombuffer(data, '<u4', m, 16+4*size)
    original = np.r_[np.arange(n), copies]
    patches = np.frombuffer(data, '<u4', 6*k, 16+4*(size+m)).reshape(-1, 6)
    split = faces.copy()
    ids = {tuple(face): i for i, face in enumerate(faces.tolist())}
    for a, b, c, i, j, l in patches.tolist():
        split[ids.pop((a, b, c))] = i, j, l
    check(np.array_equal(original[split], faces), 'Chart patches target a different mesh')
    return uv, original, split


def sample(uv, packet):
    """Match the browser's top-down, bilinear sample with its 1 px border."""
    pages = (uv // (4*PAGE)) @ np.array([1, COLUMNS])
    light = np.empty((len(uv), 10))
    for page in np.unique(pages):
        rows = pages == page
        xy = uv[rows] % (4*PAGE) / 4 + .5
        x, y = xy.astype('i4').T
        dx, dy = (xy % 1).T[:, :, None]
        for i, layer in enumerate(LAYERS):
            with Image.open(BytesIO(packet(f'{page}-{layer}'))) as image:
                tex = np.asarray(image.convert('RGB'))
            rgb = ((tex[y, x]*(1-dx) + tex[y, x+1]*dx)*(1-dy)
                   + (tex[y+1, x]*(1-dx) + tex[y+1, x+1]*dx)*dy)
            if i == 0:
                light[rows, 0] = rgb[:, 0]
            else:
                # The atlas stores sqrt irradiance. Merge chart copies in
                # linear light, while skylight visibility is already linear.
                light[rows, 3*i-2:3*i+1] = rgb**2
    return light


def merge(points, faces, split, original, samples):
    # Weight by the corner angle, so arbitrarily thin triangles cannot
    # dominate a joint. Keep intentional hard normal splits independent.
    corners = points[faces].astype('f8')
    a, b = (np.roll(corners, shift, axis=1) - corners for shift in (1, -1))
    area = np.linalg.norm(np.cross(a, b), axis=2)
    angles = np.where(area > 0, np.arctan2(area, (a*b).sum(axis=2)), 0.)
    weights = np.bincount(split.ravel(), angles.ravel(), minlength=len(original))
    total = np.bincount(original, weights, minlength=len(points))
    check(np.all(total > 0), 'Isolated exhibit vertices')
    merged = np.empty((len(points), 10))
    for j, channel in enumerate(samples.T):
        merged[:, j] = np.bincount(original, weights*channel)/total
    merged[:, 1:] = np.sqrt(merged[:, 1:])
    return np.rint(merged).astype('u1')


def encode(folder, public=PUBLIC):
    """Return the vertex stream for the geometry used by this bake."""
    done = folder/'done.json'
    if done.exists():
        row = json.loads(done.read_bytes())
    else:
        rows = decode((folder.parent/'index.bin').read_bytes())
        row = next(r for r in rows if r[1] == int(folder.name))
    check(row[0] == 'beaty/Bones', 'Expected the whale skeleton')
    files = read_unit(folder, row, MAX_BATCH, committed=not done.exists())
    parts = dict(groups(row))

    def packet(prefix):
        return b''.join(files[f'v1/{folder.name}/{prefix}-{i}.bin'] for i in range(parts[prefix]))

    meta = json.loads((public/'beaty/index.json').read_bytes())
    record = next(r for r in meta['meshes'] if r['name'] == 'Bones')
    mesh = dict(id=row[0], kind='museum', origin=meta['origin'], units=meta['units'],
                vertices=record['vertices'])
    geometry = (public/(row[0]+'.bin')).read_bytes()
    xyz, faces, mask, _ = _museum(gzip.decompress(geometry), mesh, False)
    check(mask.all() and len(faces) == record['triangles'], 'Unexpected receiver geometry')
    uv, original, split = layout(gzip.decompress(packet('uv')), faces, len(xyz))
    merged = merge(xyz, faces, split, original, sample(uv, packet))
    # Three consecutive RGBA8 views share one backing buffer. Changing
    # time uploads one view with no repacking or additional vertex streams.
    rgba = np.empty((3, len(xyz), 4), 'u1')
    rgba[:, :, :3] = merged[:, 1:].reshape(-1, 3, 3).transpose(1, 0, 2)
    rgba[:, :, 3] = merged[:, 0]
    inputs = sha256(geometry)
    for path in sorted(files):
        inputs.update(files[path])
    header = struct.pack('<4sII32s', b'VGI1', len(xyz), len(faces), inputs.digest())
    packed = gzip.compress(header + rgba.tobytes(), compresslevel=9, mtime=0)
    return packed


def pack(folder, output):
    packed = encode(folder)
    output.write_bytes(packed)
    _, vertices, faces, digest = struct.unpack_from('<4sII32s', gzip.decompress(packed))
    print(f'beaty/Bones: {vertices} vertices, {faces} faces, {len(packed)} bytes, '
          f'input SHA256 {digest.hex()}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--output', type=Path, default=PUBLIC/'beaty/BonesLight.bin')
    args = parser.parse_args()
    pack(args.folder, args.output)
