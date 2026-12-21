"""Bake the Library Garden seat slats and split granite steps on their actual tops.

Run after the modular geometry export and pack_props.py. The JSON describes
world-space corners in bilinear UV order. The atlas stores three interleaved
RGB8 packets (one per sky) plus one shared visibility packet, all gzip.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
import gzip
import json
from pathlib import Path
import re

import numpy as np
from embreex.rtcore_scene import EmbreeScene

if __package__:
    from . import bounce as b, surface_light as surface
    from .transport import DiffuseTransport
else:
    import bounce as b
    import surface_light as surface
    from transport import DiffuseTransport

CACHE = b.ROOT/'test-results/modular/props-cache'
OUT = b.ROOT/'test-results/gi-stairs/uv50/runtime'
PITCH, SAMPLES = .05, 128
WIDTH, HEIGHT = 136, 152


def surfaces():
    """Use the actual evaluated mesh corners from export_props.py."""
    src = json.loads((CACHE/'site.json').read_bytes())
    cedar = [i for i, row in enumerate(src['materials']) if row[0] == 'Garden | Cedar']
    data = np.memmap(CACHE/'site.raw', dtype='u1', mode='r')
    offset = 0
    for name, vertices, count, tinted in src['objects']:
        start = offset
        offset += vertices*(15 if tinted else 12) + count*23
        stone = name == 'Stones | Split granite treads'
        if not stone and not re.fullmatch(r'Seat 0[1-7] \| cedar and stone', name):
            continue
        xyz = np.ndarray((vertices, 3), '<f4', buffer=data, offset=start)
        start += vertices*12
        faces = np.ndarray((count, 3), '<i4', buffer=data, offset=start)
        ids = np.ndarray((count,), '<u2', buffer=data, offset=start+count*21)
        if stone:
            # Each Garden_Flagstone.block has four three-vertex corners plus
            # a 0.7 mm crown. Positions 2,5,8,11 delimit the inset top face.
            for i, block in enumerate(xyz.reshape(-1, 13, 3)):
                cap = block[[2, 5, 8, 11]]
                if np.ptp(cap[:, 1]) > .0001 or not 0 <= block[12, 1]-cap[0, 1] <= .001:
                    raise ValueError(f'Unexpected tread topology {name}, block {i}')
                yield f'stone-{i:02d}', cap
        else:
            # The evaluated 1 mm bevels are kept in the scene. Only the two
            # full-length, upward-facing cedar triangles define a receiver.
            a, q, c = xyz[faces].transpose(1, 0, 2)
            top = (np.cross(q-a, c-a)[:, 1] > .10) & np.isin(ids, cedar)
            if top.sum() != 12:
                raise ValueError(f'Unexpected slat count in {name}')
            for i, pair in enumerate(faces[top].reshape(-1, 6)):
                pts = xyz[np.unique(pair)]
                if len(pts) != 4 or np.ptp(pts[:, 1]) > .0001:
                    raise ValueError(f'Unexpected slat topology {name}, board {i}')
                center = pts.mean(0)
                order = np.argsort(np.arctan2(pts[:, 2]-center[2], pts[:, 0]-center[0]))
                yield f'seat-{name[5:7]}-{i}', pts[order]
    if offset != data.nbytes:
        raise ValueError('Modular props cache and manifest sizes disagree')


def layout():
    charts, points = [], []
    for name, poly in surfaces():
        edges = np.linalg.norm(np.roll(poly, -1, axis=0)-poly, axis=1)
        if max(edges[[0, 2]]) < max(edges[[1, 3]]):
            poly = np.roll(poly, -1, axis=0)
            edges = np.roll(edges, -1)
        w, h = np.ceil([max(edges[[0, 2]])/PITCH, max(edges[[1, 3]])/PITCH]).astype(int)
        y, x = np.indices((h, w), dtype='f4')
        u, v = (x[..., None]+.5)/w, (y[..., None]+.5)/h
        p = (1-v)*((1-u)*poly[0]+u*poly[1]) + v*((1-u)*poly[3]+u*poly[2])
        p[:, :, 1] += .003  # Outside the crown and clear of self-intersections.
        points.append(p.reshape(-1, 3))
        # Match the pilot export: metre values in the six-decimal chart
        # manifest are written at 10 micrometre precision for the browser.
        corners = [[float(f'{v:.5f}') for v in row] for row in poly.astype('f8').round(6)]
        charts.append(dict(name=name, rect=[0, 0, int(w), int(h)], corners=corners))
    x = y = row = 0
    for chart in sorted(charts, key=lambda c: (-c['rect'][3], -c['rect'][2])):
        _, _, w, h = chart['rect']
        if x+w+2 > WIDTH:
            x, y, row = 0, y+row, 0
        if x+w+2 > WIDTH or y+h+2 > HEIGHT:
            raise ValueError('Atlas overflow: review the receiver layout')
        chart['rect'][:2] = [x+1, y+1]
        x += w+2
        row = max(row, h+2)
    if len(charts) != 79:
        raise ValueError('Review changed seat and stair geometry')
    return dict(width=WIDTH, height=HEIGHT, charts=charts), np.vstack(points).astype('f4')


def bake(points):
    world = EmbreeScene()
    geom, colors = b.mesh(world, surface.nearby(chain(b.terrain(), b.occluders())))
    world.run(points[:1], np.float32([[0, 1, 0]]))
    tracer = DiffuseTransport(world, colors, [b.sunlight(*v) for v in b.LIGHTS.values()],
                              bounces=b.BOUNCES)
    b.log('Receivers:', len(points), 'texels', SAMPLES, 'samples', b.BOUNCES, 'bounces')

    def trace(job):
        seed, indices = job
        rng = np.random.default_rng(32011+seed)
        shape = (len(indices), SAMPLES)
        k = np.arange(SAMPLES, dtype='f4')[None, :]
        t = (k+rng.random(shape, dtype='f4'))/SAMPLES
        angle = k*np.float32(2.399963)+rng.random((len(indices), 1), dtype='f4')*np.float32(2*np.pi)
        rays = np.stack([np.cos(angle)*np.sqrt(t), np.sqrt(1-t),
                         np.sin(angle)*np.sqrt(t)], axis=-1).reshape(-1, 3)
        hit, energy = tracer.trace(np.repeat(points[indices], SAMPLES, axis=0), rays, rng, far=115.)
        return np.column_stack([(hit >= 115).reshape(shape).mean(1),
                                energy.reshape(*shape, 9).mean(1)])

    batches = np.array_split(np.arange(len(points)), max(8, len(points)//256))
    with ThreadPoolExecutor(max_workers=6) as pool:
        return np.vstack(list(pool.map(trace, enumerate(batches))))


def save(dest, meta, values):
    dest.mkdir(parents=True, exist_ok=True)
    encoded = np.empty_like(values, dtype='u1')
    encoded[:, 0] = np.rint(255*np.clip(values[:, 0], 0, 1))
    planes = {'sky': 0}
    for i, key in enumerate(b.LIGHTS):
        s = planes[key] = slice(1+3*i, 4+3*i)
        encoded[:, s] = np.rint(255*np.sqrt(np.clip(values[:, s]*(4/b.radiance_range(key)), 0, 1)))
    atlas = np.zeros((HEIGHT, WIDTH, 10), 'u1')
    cursor = 0
    for chart in meta['charts']:
        x, y, w, h = chart['rect']
        block = encoded[cursor:cursor+w*h].reshape(h, w, 10)
        atlas[y-1:y+h+1, x-1:x+w+1] = np.pad(block, ((1, 1), (1, 1), (0, 0)), mode='edge')
        cursor += w*h
    if cursor != len(encoded):
        raise ValueError('Receiver atlas size mismatch')
    for key, s in planes.items():
        raw = atlas[:, :, s].tobytes()
        packet = gzip.compress(raw, compresslevel=9, mtime=0)
        (dest/f'{key}.bin').write_bytes(packet)
        b.log(key, len(packet), 'bytes')
    (dest/'index.json').write_text(json.dumps(meta, separators=(',', ':')), encoding='utf-8')


def verify(dest, meta):
    if json.loads((dest/'index.json').read_bytes()) != meta:
        raise ValueError('Published chart coordinates disagree with the geometry')
    for key in ('sky', *b.LIGHTS):
        raw = gzip.decompress((dest/f'{key}.bin').read_bytes())
        atlas = np.frombuffer(raw, 'u1').reshape(HEIGHT, WIDTH, 1 if key == 'sky' else 3)
        if not atlas.any():
            raise ValueError(f'Empty atlas: {key}')
        for chart in meta['charts']:
            x, y, w, h = chart['rect']
            block = atlas[y:y+h, x:x+w]
            padded = np.pad(block, ((1, 1), (1, 1), (0, 0)), mode='edge')
            if not np.array_equal(padded, atlas[y-1:y+h+1, x-1:x+w+1]):
                raise ValueError(f'Bad {key} border at {chart["name"]}')
    b.log('Verified', len(meta['charts']), 'receiver charts')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    layout_data, origins = layout()
    if not args.verify:
        save(args.output, layout_data, bake(origins))
    verify(args.output, layout_data)
