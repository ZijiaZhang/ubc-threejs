"""Encode the near ground light layers. Share the sky mask across presets.

Use opaque WebP to avoid premultiplication and alpha quantization on decode.
The data is in the square-root domain used by the campus irradiance shader.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import time
import numpy as np
from PIL import Image
from ground_detail import OUTPUT, TILE_W, TILE_H, COLS, BANDS, BORDER
from bounce import LIGHTS

W = TILE_W+2*BORDER
H = TILE_H+2*BORDER


def encode(source, output, name, q):
    maps = {}
    for key in LIGHTS:
        pixels = np.fromfile(source/key/(name+'.rgba'), dtype='u1').reshape(H, W, 4)
        if 'sky' not in maps:
            maps['sky'] = pixels[:, :, 3]
        elif not np.array_equal(maps['sky'], pixels[:, :, 3]):
            raise ValueError('Mismatched visibility at '+name)
        maps[key] = pixels[:, :, :3]
    errors = []
    total = 0
    for key, data in maps.items():
        filename = output/(key+'-'+name+'.webp')
        original = Image.fromarray(data)
        original.save(filename, quality=q, method=4)
        with Image.open(filename) as f:
            decoded = np.asarray(f.convert(original.mode))
        diff = decoded.astype('f4')-data
        errors.append(np.mean(diff*diff))
        total += filename.stat().st_size
    return total, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=OUTPUT)
    parser.add_argument('--output', type=Path, default=OUTPUT/'packed')
    parser.add_argument('--quality', type=int, default=84)
    parser.add_argument('--follow', action='store_true', help='Pack bands as they finish baking')
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    total, samples = 0, []
    with ThreadPoolExecutor(4) as pool:
        for row in range(BANDS):
            names = [f'{i}-{row}' for i in range(COLS)]
            until = time.time()+1200
            while args.follow and not all((args.input/key/(name+'.rgba')).exists()
                                          for key in LIGHTS for name in names):
                if time.time()>until:
                    raise RuntimeError(f'No data for band {row}')
                time.sleep(2)
            for size, errors in pool.map(lambda name: encode(args.input, args.output, name,
                                                             args.quality), names):
                total += size
                samples.append(errors)
            print(row+1, 'bands,', total, 'bytes. RMS levels', np.sqrt(np.mean(samples, axis=0)),
                  flush=True)


if __name__=='__main__':
    main()
