"""Bake the modular campus into raw/finishes for tools/pack-field.mjs.

Install numpy, scipy, Pillow, shapely >= 2.1 and embreex, and run npm ci
for the same oak decoder as the browser. The default input is
test-results/modular/raw, or set CAMPUS_RAW to another raw export.
Run python tools/campus/bake_light.py --check-only to audit inputs, then
omit --check-only to bake all three times of day. --stage gi, ground and wall
are independent and can run concurrently. Use --verify to audit results.
"""
import argparse
from pathlib import Path
import gzip
import json

import numpy as np
from PIL import Image

if __package__:
    from . import bounce, facade_light, oak_occluders as oak, surface_light
else:
    import bounce
    import facade_light
    import oak_occluders as oak
    import surface_light


STAGES = {
    'gi': (bounce, 'gi', 2),
    'ground': (surface_light, 'surface', surface_light.TILES),
    'wall': (facade_light, 'walls', 2),
}


def check_inputs():
    raw = bounce.RAW
    tiles = json.loads((raw/'ground/tiles.json').read_bytes())
    buildings = json.loads((raw/'buildings/index.json').read_bytes())
    props = json.loads((raw/'props/index.json').read_bytes())
    sites, roots, proxies = oak.planting(raw/'trees')
    sources = [
        [raw/'ground'/(name+'.ubg') for name in tiles],
        [raw/'buildings'/(b['uid']+('.bin' if bounce.detailed_facade(b) else '-far.bin'))
         for b in buildings],
        [raw/'props'/f'0_{i}_{j}.bin' for tier, i, j, *_ in props if tier == 0],
    ]
    for kind, paths in zip(('ground', 'buildings', 'props'), sources):
        if not paths:
            raise ValueError(f'Empty {kind} export')
        for path in paths:
            if not path.stat().st_size:
                raise ValueError(f'Incomplete tile {path}')
        xyz, faces, _ = bounce.unpack(paths[0], kind == 'ground')
        if not np.isfinite(xyz).all() or faces.max() >= len(xyz):
            raise ValueError(f'Invalid geometry in {paths[0]}')
    info = json.loads((oak.OAK/'oak.json').read_bytes())
    model = oak.model_bytes()
    for part in (info['branches'][3], info['foliage'][2]):
        xyz, faces, _ = oak._surface(model, part)
        if faces.max() >= len(xyz):
            raise ValueError('Invalid oak indices')
    for name in ('leaf.webp', 'leaf-detail.webp', 'bark.webp'):
        with Image.open(oak.image_source(name)) as image:
            image.verify()
    print(f'{len(tiles)} ground tiles, {len(buildings)} buildings, '
          f'{len(sources[2])} prop tiles, {len(roots)} trees '
          f'({len(sites)} Main Mall oaks and {len(proxies)} proxy crowns)', flush=True)


def verify(stage, folder):
    _, name, planes = STAGES[stage]
    meta = json.loads((folder/(name+'.json')).read_bytes())
    lights = {key: list(angles) for key, angles in bounce.LIGHTS.items()}
    if meta['lights'] != lights or meta['bounces'] != bounce.BOUNCES:
        raise ValueError(f'Wrong lighting settings for {name}')
    page = (surface_light.W if stage == 'ground' else bounce.W)*bounce.H*4
    if stage == 'gi':
        if meta.get('nightRange', 1) not in (1, bounce.NIGHT_RANGE):
            raise ValueError('Incompatible night irradiance range')
        if [meta['width'], meta['height']] != [bounce.W,bounce.H]:
            raise ValueError('Invalid probe grid')
    elif stage == 'ground' and (meta.get('width'), meta['step']) != (surface_light.W, surface_light.STEP):
        raise ValueError('Invalid ground sampling grid')
    elif meta['tiles'] != planes:
        raise ValueError(f'Invalid tile count for {name}')
    alpha = None
    for key in lights:
        path = folder/f'{key}-{stage}.bin'
        blob = gzip.decompress(path.read_bytes())
        if len(blob) != planes*page or not np.frombuffer(blob, 'u1').reshape(-1,4)[:,:3].any():
            raise ValueError(f'Missing or invalid light data in {path}')
        if alpha is not None and alpha != blob[3::4]:
            raise ValueError(f'Inconsistent sky access or depth in {path}')
        alpha = blob[3::4]
    if stage == 'wall':
        if len(gzip.decompress((folder/'wall-depth.bin').read_bytes())) != page:
            raise ValueError('Invalid facade depth map')
    bounce.log('Verified',stage,meta['samples'],'samples,',meta['bounces'],'bounces')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=STAGES, help='only process the selected layer')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check-only', action='store_true', help='read inputs without baking')
    mode.add_argument('--verify', action='store_true', help='verify the output without baking')
    parser.add_argument('--output', type=Path, default=bounce.RAW/'finishes',
                        help='separate output folder for all three light states')
    args = parser.parse_args()
    if args.check_only:
        check_inputs()
        return
    folder = args.output.resolve()
    if not args.verify:
        check_inputs()
        folder.mkdir(parents=True, exist_ok=True)
    for stage in ([args.stage] if args.stage else STAGES):
        if not args.verify:
            STAGES[stage][0].bake(dest=folder)
        verify(stage, folder)


if __name__ == '__main__':
    main()
