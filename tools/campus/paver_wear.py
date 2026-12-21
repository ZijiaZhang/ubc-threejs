"""Build periodic pavement damage data shared by Blender and the campus shader.

R = edge spalling depth parameter, G = deposited sediment, B = crack coverage.
One period spans 5.83 metres in the Garden frame, repeated without a border.
Run with the same numpy, scipy, Pillow environment used for the light fields.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom


N = 1024
ROOT = Path(__file__).resolve().parents[2]


def field(rng, scale):
    # Equal spacing on a torus keeps values and first derivatives continuous.
    knots = rng.standard_normal((scale, scale)).astype('f4')
    values = zoom(knots, N / scale, order=3, mode='grid-wrap', grid_mode=True)
    return (values - values.mean()) / values.std()


def cracks(rng):
    # Isolated brittle fractures. Subdivide in metres, offsetting perpendicular
    # to each segment. Sub-pixel branches fade rather than ending in dots.
    coverage = np.zeros((N, N), dtype='f4')

    def branch(p, q, width, split):
        points = np.stack([p, q])
        for _ in range(6):
            segments = np.diff(points, axis=0)
            perp = segments[:, ::-1] * [-1., 1.]
            offsets = rng.normal(0, .117, (len(segments), 1))
            mid = .5 * (points[1:] + points[:-1]) + perp * offsets
            refined = np.empty((2 * len(segments) + 1, 2))
            refined[::2], refined[1::2] = points, mid
            points = refined
        for i, (a, b) in enumerate(zip(points, points[1:])):
            n = max(1, int(np.ceil(np.linalg.norm(b - a) * 2)))
            xy = a + (b - a) * (np.arange(n) / n)[:, None]
            t = i / (len(points) - 1)
            radius = width * (1 - t) ** .56 * rng.uniform(.76, 1.2)
            if split:
                radius *= min(1., 5 * t)
            lo, hi = np.floor(xy.min(0) - 2), np.ceil(xy.max(0) + 2)
            x, y = np.mgrid[int(lo[0]):int(hi[0]), int(lo[1]):int(hi[1])]
            dist = np.sqrt(((x[..., None] - xy[:, 0]) ** 2 +
                            (y[..., None] - xy[:, 1]) ** 2).min(-1))
            m = np.clip(.5 + radius - dist, 0, min(1., 2 * radius))
            key = (y % N, x % N)
            coverage[key] = np.maximum(coverage[key], m)
        if split:
            for j in rng.integers(13, 50, rng.integers(1, 4)):
                delta = .24 * (q - p) + rng.uniform(-.32, .32) * (q - p)[::-1] * [-1., 1.]
                branch(points[j], points[j] + delta, width * .45, False)

    for _ in range(28):
        origin = rng.uniform(0, N, 2)
        angle = rng.uniform(0, 2 * np.pi)
        reach = rng.uniform(.19, .89) * N / 5.83
        end = origin + reach * np.array([np.sin(angle), np.cos(angle)])
        branch(origin, end, rng.uniform(.39, .95), True)
    return coverage


def generate():
    rng = np.random.default_rng(8127)
    # Cluster damage on some slabs, with a finer irregular boundary.
    grain = field(rng, 295)
    loss = (.49 * field(rng, 22) + .72 * field(rng, 83) +
            .37 * field(rng, 166) + .23 * grain)
    chipped = np.clip((loss - .94) / 1.22, 0, 1)
    # Broad runoff, soft fringes around stains and capillary deposits.
    low = .82 * field(rng, 8) + .46 * field(rng, 17) + .35 * field(rng, 41)
    deposits = (.445 + .132 * low + .054 * field(rng, 109) + .025 * grain +
                .076 * np.exp(-15 * (low - .91) ** 2))
    fissures = cracks(rng)
    deposits += .32 * gaussian_filter(fissures, 1.85, mode='wrap')
    deposits = np.clip(deposits, 0, 1)
    return np.stack([chipped, deposits, fissures], axis=-1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'public/ground/PaverWear.png')
    args = parser.parse_args()
    data = generate()
    # Palette weights reserve entries for thin fractures, even where the
    # damaged area represents only a small fraction of all samples.
    levels = np.array([14., 29., 14.])
    rgb = np.rint(np.rint(data * levels) * 255 / levels).astype('u1')
    atlas = Image.fromarray(rgb).quantize(colors=256, dither=Image.Dither.NONE)
    decoded = np.asarray(atlas.convert('RGB')) / 255
    error = (np.abs(decoded - data)).mean(axis=(0, 1))
    print('Mean error per channel:', error)
    atlas.save(args.out, optimize=True)
    print(args.out, args.out.stat().st_size, 'bytes')
