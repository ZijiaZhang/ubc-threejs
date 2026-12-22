"""Rebake the six graded Library Garden cells against the full campus.

Run from the site root using the Python environment in tools/campus/README.md:
    python -B -u tools/campus/bake_sedgewick.py --stage
    python -B tools/campus/bake_sedgewick.py --verify-only

Keep v1 frozen. Only the south landing needs new UVs and region bounds.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from PIL import Image

os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'

import atlas_bake as bake
import atlas_raster
import bounce
import publish_lightmaps as v1


WORK = bake.meshes.ROOT / 'test-results/atlas-sedgewick-12'
OUT = WORK / 'out'
DEST = v1.REPO / 'sedgewick12'
MANIFEST = bake.meshes.ROOT / 'src/sedgewick-atlas.json'
CELLS = {
    272065: 'SEC_004_013.30', 272897: 'SEC_004_013.32',
    273313: 'SEC_004_013.33', 274145: 'SEC_004_013.35',
    261249: 'SEC_004_012.8', 261665: 'SEC_004_012.9',
}
SOUTH = {261249, 261665}


def receivers():
    published = {r[1]: r for r in v1.decode((v1.REPO / v1.INDEX).read_bytes())}
    rows = {r['id']: r for r in bake.meshes.list_meshes() if r['kind'] == 'ground'}
    for base, cell in CELLS.items():
        name = 'ground/cells/' + cell
        ref = published[base]
        v1.check(ref[0] == name, f'Unexpected v1 base for {name}')
        yield rows[name], ref


def render(jobs):
    todo = [(r, ref[1]) for r, ref in jobs if not (OUT / str(ref[1]) / 'done.json').exists()]
    if not todo:
        return
    bake.WORK, bake.OUT, bake.SAMPLES = WORK, OUT, 12
    atlas_raster._BUILD = WORK
    v1.check(bounce.BOUNCES == 4, 'Expected four diffuse bounces')
    v1.check(not (WORK / 'STOP').exists(), 'Remove STOP to resume the Sedgewick bake')
    with bake.AtlasTracer(workers=10) as tracer, ThreadPoolExecutor(4) as pool:
        for row, base in todo:
            result = bake.bake(row, base, tracer, pool)
            v1.check(result == 'done', f"{row['id']} bake returned {result}")


def verify(jobs, stage):
    payload, manifest = {}, []
    points = pages = 0
    for row, ref in jobs:
        name, base = row['id'], ref[1]
        folder = OUT / str(base)
        record = json.loads((folder / 'done.json').read_bytes())
        v1.check(record[:2] == ref[:2], f'{name} changed the mesh ID or base')
        manifest.append(record)
        if base not in SOUTH:
            v1.check(record == ref, f'{name} changed the v1 layout or shard counts')
        if base == 272065:
            # Two open stretches of pavement on page 0 were buried 10 and
            # 17 cm under the old occluder. A valid image can still be black.
            with Image.open(folder / '0-sky-0.bin') as image:
                sky = image.convert('L')
                for x, y in [(82, 468), (82, 505)]:
                    patch = sky.crop((x-2, y-2, x+3, y+3))
                    v1.check(patch.getextrema()[1] > 0, f'Blocked pavement at ({x}, {y})')
        old = v1.read_unit(v1.REPO / 'v1' / str(base), ref, v1.MAX_BATCH, committed=True)
        new = v1.read_unit(folder, record, v1.MAX_BATCH)
        for path, data in new.items():
            if '/uv-' in path and base not in SOUTH:
                v1.check(data == old[path], f'{name} changed v1 UVs')
            else:
                payload[path.removeprefix('v1/')] = data
        pages += len(record[3])
        points += json.loads((WORK / 'state' / str(base) / 'summary.json').read_bytes())['points']
    if stage:
        DEST.mkdir(exist_ok=True)
        v1.plain(DEST, folder=True)
        for key, data in payload.items():
            dest = DEST / key
            dest.parent.mkdir(exist_ok=True)
            v1.plain(dest.parent, folder=True)
            if dest.exists():
                v1.check(dest.read_bytes() == data, f'Conflicting staged file {key}')
            else:
                bake.atomic(dest, data)
        staged = {p.relative_to(DEST).as_posix() for p in DEST.rglob('*') if p.is_file()}
        v1.check(staged == payload.keys(), 'Unexpected files in sedgewick12')
        v1.check(all((DEST/k).read_bytes() == data for k, data in payload.items()), 'Staging mismatch')
        text = '[\n' + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in manifest) + '\n]\n'
        bake.atomic(MANIFEST, text.encode())
    elif MANIFEST.exists():
        v1.check(manifest == json.loads(MANIFEST.read_bytes()), 'Sedgewick manifest mismatch')
    summary = dict(meshes=len(jobs), pages=pages, points=points, samples=12, bounces=4,
                   parts=len(payload), bytes=sum(map(len, payload.values())))
    bake.save(WORK / 'report.json', summary)
    bake.log('Verified', summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true', help='Skip tracing and validate completed output')
    parser.add_argument('--stage', action='store_true', help='Copy the six cells into sedgewick12')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = list(receivers())
    if not args.verify_only:
        render(jobs)
    verify(jobs, args.stage)
