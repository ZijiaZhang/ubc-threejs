"""Freeze the rendered campus once, then resume the 12-sample surface bake and stage v2.

Run from the project root with python -B -u tools/campus/bake_campus.py.
After the snapshot is complete, bake_auxiliary.py can run in parallel.
Use the same commands to resume jobs. Keep the snapshot unchanged. A STOP
file in test-results/atlas-campus12 pauses surface tracing at a page boundary.

Successful staging creates bundled/v2, bundled/BonesLight.bin and mobile/
in the job directory. Review these with the corresponding campus-aux12
finishes before releasing. Keep the existing v1 site active until its
replacement's complete remote v2 index, packs and UVs are available.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'test-results/atlas-campus12'


@contextmanager
def exclusive(path):
    with path.open('a+b') as handle:
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def freeze():
    snapshot = WORK / 'snapshot'
    if snapshot.exists():
        if not (snapshot / 'job.json').exists():
            raise RuntimeError('Snapshot is incomplete')
        return snapshot
    if (WORK / 'out').exists():
        raise RuntimeError('Cannot resume without the original snapshot')
    temp = WORK / 'snapshot-partial'
    temp.mkdir()
    for name in ('public', 'src', 'test-results/modular/raw/trees', 'tools/campus'):
        shutil.copytree(ROOT / name, temp / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copy2(ROOT / 'package.json', temp)
    job = dict(created=int(time.time()), samples=12, step=0.05, bounces=4, keys=['sky','sun','gold','night'])
    (temp / 'job.json').write_text(json.dumps(job), encoding='utf-8')
    temp.rename(snapshot)
    return snapshot


def trace(work):
    os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'
    os.environ['CAMPUS_RAW'] = str(ROOT / 'test-results/modular/raw')
    import atlas_bake as bake
    import atlas_raster
    import bounce
    job = json.loads((ROOT / 'job.json').read_bytes())
    bake.WORK = atlas_raster._BUILD = work
    bake.OUT = work / 'out'
    bake.SAMPLES = job['samples']
    if bounce.BOUNCES != job['bounces'] or list(bake.KEYS) != job['keys']:
        raise RuntimeError('Wrong lighting configuration')
    rows = bake.queue()
    if len(set(row['id'] for _, row in rows)) != len(rows):
        raise RuntimeError('Duplicate receiver')
    for _, row in rows:
        f = ROOT / 'public' / (row['id'] + '.bin')
        if not f.is_file() or not f.stat().st_size:
            raise FileNotFoundError(f)
    bake.save(work / 'queue.json', rows)
    bake.log('Frozen inputs', len(rows), job)
    with bake.AtlasTracer(workers=10) as tracer:
        bake.run(tracer)
    progress = json.loads((work / 'progress.json').read_bytes())
    if (work / 'STOP').exists() or progress['errors'] or progress['done'] + progress['empty'] != len(rows):
        raise RuntimeError('Bake incomplete, staging disabled')


def run():
    WORK.mkdir(parents=True, exist_ok=True)
    with exclusive(WORK / 'worker.lock'):
        if (WORK / 'STOP').exists():
            raise RuntimeError('Paused by STOP')
        print('Preparing campus snapshot', WORK, flush=True)
        snapshot = freeze()
        python = [sys.executable, '-B', '-u']
        subprocess.run([*python, str(snapshot / 'tools/campus/bake_campus.py'), '--trace', str(WORK)],
                       cwd=snapshot, check=True)
        subprocess.run([*python, str(ROOT / 'tools/campus/stage_atlas.py'), str(WORK), '--version', '2'], cwd=ROOT, check=True)
        print('All meshes staged and verified', flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--trace':
        trace(Path(sys.argv[2]))
    elif len(sys.argv) == 1:
        run()
    else:
        raise SystemExit('Usage: python tools/campus/bake_campus.py')
