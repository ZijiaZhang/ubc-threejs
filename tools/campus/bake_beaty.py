"""Rebake Beaty receivers in the full campus scene, using the v1 chart layout.

From the site root, with the Python environment in tools/campus/README.md:
    python -B -u tools/campus/bake_beaty.py --stage
    python -B tools/campus/bake_beaty.py --verify-only

Stage all WebP shards in ../ubc-lightmaps/beaty12 without changing v1,
committing or publishing. Completed pages resume from the local workspace.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os

os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'

import atlas_bake as bake
import atlas_raster
import bounce
import publish_lightmaps as v1


WORK = bake.meshes.ROOT / 'test-results/atlas-beaty-12'
OUT = WORK / 'out'
DEST = v1.REPO / 'beaty12'


def receivers():
    published = v1.decode((v1.REPO / v1.INDEX).read_bytes())
    museum = {r[0]: r for r in published if r[0].startswith('beaty/')}
    rows = {r['id']: r for r in bake.meshes.list_meshes() if r['kind'] == 'museum'}
    v1.check(len(museum) == 11 and rows.keys() == museum.keys(), 'Unexpected Beaty inventory')
    for i, name in enumerate(sorted(rows)):
        ref = museum[name]
        v1.check(ref[1] == 1+i*bake.SPAN, f'Unexpected v1 base for {name}')
        yield rows[name], ref


def render(jobs):
    todo = [(r, ref[1]) for r, ref in jobs if not (OUT / str(ref[1]) / 'done.json').exists()]
    if not todo:
        return
    bake.WORK, bake.OUT, bake.SAMPLES = WORK, OUT, 12
    atlas_raster._BUILD = WORK
    v1.check(bounce.BOUNCES == 4, 'Expected four diffuse bounces')
    v1.check(not (WORK / 'STOP').exists(), 'Remove STOP to resume the Beaty bake')
    with bake.AtlasTracer(workers=10) as tracer, ThreadPoolExecutor(4) as pool:
        for row, base in todo:
            result = bake.bake(row, base, tracer, pool)
            v1.check(result == 'done', f"{row['id']} bake returned {result}")


def verify(jobs, stage):
    images = {}
    points = pages = unchanged = 0
    for row, ref in jobs:
        name, base = row['id'], str(ref[1])
        folder = OUT / base
        record = json.loads((folder / 'done.json').read_bytes())
        v1.check(record == ref, f'{name} changed the v1 atlas layout or shard counts')
        old = v1.read_unit(v1.REPO / 'v1' / base, ref, v1.MAX_BATCH, committed=True)
        new = v1.read_unit(folder, record, v1.MAX_BATCH)
        for path, data in new.items():
            key = path.removeprefix('v1/')
            if '/uv-' in path:
                v1.check(data == old[path], f'{name} changed v1 UVs')
            else:
                images[key] = data
                unchanged += data == old[path]
        pages += len(ref[3])
        points += json.loads((WORK / 'state' / base / 'summary.json').read_bytes())['points']
    v1.check(pages == 195 and len(images) == 780, 'Incomplete Beaty atlas')
    v1.check(unchanged < len(images), 'No WebP changes from v1')
    if stage:
        DEST.mkdir(exist_ok=True)
        v1.plain(DEST, folder=True)
        for key, data in images.items():
            dest = DEST / key
            dest.parent.mkdir(exist_ok=True)
            v1.plain(dest.parent, folder=True)
            if dest.exists():
                v1.check(dest.read_bytes() == data, f'Conflicting staged file {key}')
            else:
                bake.atomic(dest, data)
        staged = {p.relative_to(DEST).as_posix() for p in DEST.rglob('*') if p.is_file()}
        v1.check(staged == images.keys(), 'Unexpected files in beaty12')
        v1.check(all((DEST/k).read_bytes() == data for k, data in images.items()), 'Staging mismatch')
    summary = dict(meshes=len(jobs), pages=pages, points=points, samples=12, bounces=4,
                   webp=len(images), changed=len(images)-unchanged, unchanged=unchanged,
                   bytes=sum(map(len, images.values())))
    bake.save(WORK / 'report.json', summary)
    bake.log('Verified', summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true', help='Skip tracing and validate completed output')
    parser.add_argument('--stage', action='store_true', help='Copy all Beaty WebP shards into beaty12')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = list(receivers())
    if not args.verify_only:
        render(jobs)
    verify(jobs, args.stage)
