"""Measure light packet codecs on the shipped 5 cm charts without a Blender cache."""
import gzip
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'public/finishes/receivers'
KEYS = ('sky', 'sun', 'gold', 'night')


def measure():
    meta = json.loads((ROOT/'src/receivers.json').read_bytes())
    mask = np.zeros((meta['height'], meta['width']), dtype=bool)
    for chart in meta['charts']:
        x, y, w, h = chart['rect']
        mask[y:y+h, x:x+w] = True
    packets = [(BASE/f'{key}.bin').read_bytes() for key in KEYS]
    layers = [np.frombuffer(gzip.decompress(blob), 'u1').reshape(
        mask.shape if i == 0 else (*mask.shape, 3)) for i, blob in enumerate(packets)]
    print(len(meta['charts']), 'charts,', mask.sum(), 'active texels')
    print('Raw bytes:', sum(layer.nbytes for layer in layers))
    print('Gzip bytes:', sum(map(len, packets)), 'gold + sky:', len(packets[0])+len(packets[2]))
    # Count borders in downloads, score only the samples that land on a surface.
    for label, step, params in [
        ('WebP lossless', 1, dict(lossless=True, quality=100, method=6)),
        ('WebP step 3', 3, dict(lossless=True, quality=75, method=4)),
        ('WebP step 5', 5, dict(lossless=True, quality=75, method=4)),
        ('WebP Q84', 1, dict(quality=84, method=4)),
    ]:
        sizes, errors = [], []
        for layer in layers:
            buf = io.BytesIO()
            image = Image.fromarray((np.rint(layer.astype('f4')/step)*step).astype('u1'))
            image.save(buf, format='WEBP', **params)
            sizes.append(buf.tell())
            with Image.open(buf) as restored:
                delta = np.asarray(restored.convert(image.mode))[mask].astype('f4') - layer[mask]
            errors.append(np.abs(delta).ravel())
        all_errors = np.concatenate(errors)
        if params.get('lossless'):
            assert all_errors.max() <= step//2
        print(f'{label}: {sum(sizes)} bytes, gold + sky {sizes[0]+sizes[2]}, '
              f'RMS {np.sqrt(np.mean(all_errors**2)):.2f}, '
              f'gold P99 {np.percentile(errors[2], 99):.0f}, max {all_errors.max():.0f}')


if __name__ == '__main__':
    measure()
