"""Bake the streamed fallback field, receiver charts and 5 cm ground against the frozen campus.

Start or resume with python -B -u tools/campus/bake_auxiliary.py --workers 4.
--check-only checks the snapshot and chart inputs. --verify-only checks completed
output without tracing. All products stay under test-results/campus-aux12.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / 'test-results/atlas-campus12/snapshot'
WORK = ROOT / 'test-results/campus-aux12'
RAW, HIGH, OUT = WORK/'raw', WORK/'ground-5', WORK/'finishes'
TOOLS = SNAP / 'tools/campus'
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS))
os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'
os.environ['CAMPUS_RAW'] = str(SNAP/'test-results/modular/raw')

import numpy as np
from embreex.rtcore_scene import EmbreeScene
import atlas_meshes as meshes
import atlas_trace
import bake_campus
import bake_light
import bake_receivers as seats
import bounce
import facade_light as walls
import ground_detail as detail
import pack_ground_detail as webp
import surface_light as ground


def limit_threads(count):
    # Embree also builds its BVHs in parallel, outside the Python pools.
    if os.name == 'nt':
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        proc = ctypes.c_void_p(-1)
        available, system = ctypes.c_size_t(), ctypes.c_size_t()
        if not kernel.GetProcessAffinityMask(proc, ctypes.byref(available), ctypes.byref(system)):
            raise ctypes.WinError(ctypes.get_last_error())
        bits = [1 << i for i in range(available.value.bit_length()) if (1 << i) & available.value]
        if not kernel.SetProcessAffinityMask(proc, ctypes.c_size_t(sum(bits[-count:]))):
            raise ctypes.WinError(ctypes.get_last_error())
        kernel.SetPriorityClass(proc, 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS
    elif hasattr(os, 'sched_setaffinity'):
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[-count:])


def receiver_layout():
    # Use the frozen runtime charts directly. Reconstruct the measured sample
    # centres with the same 3 mm clearance as bake_receivers.layout().
    meta = json.loads((SNAP/'src/receivers.json').read_bytes())
    if (meta['width'], meta['height'], len(meta['charts'])) != (seats.WIDTH, seats.HEIGHT, 79):
        raise ValueError('Unexpected Library Garden chart layout')
    points = []
    for chart in meta['charts']:
        _, _, w, h = chart['rect']
        a, b, c, d = np.float32(chart['corners'])
        y, x = np.indices((h, w), dtype='f4')
        u, v = (x[..., None]+.5)/w, (y[..., None]+.5)/h
        p = (1-v)*((1-u)*a+u*b) + v*((1-u)*d+u*c)
        p[:, :, 1] += .003
        points.append(p.reshape(-1, 3))
    return meta, np.vstack(points)


def facade_layout():
    # The facade chart builder expects local (not world-space) vertices.
    def opaque(building):
        row = dict(id='buildings/'+building['uid'], code=building['code'], origin=building['origin'])
        buf = meshes._data(row)
        xyz, faces, ink = meshes._vertex_tile(buf)
        return xyz, faces[meshes.building_faces(row, xyz, faces, ink, buf)], None

    with patch.object(walls, 'RAW', meshes.PUBLIC), patch.object(walls, 'opaque_building', opaque):
        result = walls.charts()
    old = json.loads((SNAP/'public/finishes/walls.json').read_bytes())
    if set(result[1]) != set(old['faces']) or result[2] != old['step']:
        raise ValueError('Unexpected facade coverage change')
    return result


def inputs():
    job = json.loads((SNAP/'job.json').read_bytes())
    if (job['samples'], job['step'], job['bounces'], job['keys']) != (
            12, detail.STEP, bounce.BOUNCES, ['sky', *bounce.LIGHTS]):
        raise ValueError('Mismatched surface and auxiliary lighting settings')
    for module in (meshes, atlas_trace, bounce, ground, walls, seats, detail, webp, bake_light):
        if Path(module.__file__).resolve().parent != TOOLS:
            raise ValueError(f'Not a snapshot module: {module.__file__}')
    detail.SAMPLES = job['samples']
    detail.STRATA = np.arange(0, 9*detail.SAMPLES, 9, dtype='f4')
    # Keep the JS packer next to the frozen page layout and decoder. The
    # campus snapshot may contain only tools/campus, without tools/*.mjs.
    packer = SNAP/'tools/pack-field.mjs'
    if not packer.exists():
        packer = ROOT/'tools/pack-field.mjs'
    if not shutil.which('node') or not packer.is_file():
        raise RuntimeError('Node and tools/pack-field.mjs are required')
    for row in meshes.list_meshes():
        if not (meshes.PUBLIC/(row['id']+'.bin')).stat().st_size:
            raise ValueError('Empty input '+row['id'])
    sites, roots, proxies = atlas_trace.oaks.planting(bounce.RAW/'trees')
    meta, positions = receiver_layout()
    bounce.log('Snapshot', job, 'trees', len(roots), 'oaks', len(sites),
               'proxies', len(proxies), 'receiver points', len(positions))
    return job, packer, meta, positions


def build(items):
    scene = EmbreeScene()
    geom, palette = bounce.mesh(scene, items)
    scene.run(np.float32([[0, 220, 0]]), np.float32([[0, -1, 0]]))
    bounce.log('BVH ready', len(palette), 'triangles')
    return scene, geom, palette


@contextmanager
def shared(module, terrain, world, workers):
    """Supply existing, immutable BVHs to the legacy standalone bake functions.

    The generators for old raw exports are lazy. Never walk them, and never
    attach more triangles to a committed scene. Restore globals at stage end.
    """
    scenes = iter([world[0]] if module in (walls, seats) else [terrain[0], world[0]])

    def lookup(scene, unused):
        if scene is world[0]:
            return world[1:]
        if scene is terrain[0]:
            return terrain[1:]
        raise ValueError('Unexpected lighting scene')

    def pool(max_workers):
        return ThreadPoolExecutor(min(workers, max_workers))

    with ExitStack() as stack:
        if module is walls:
            layout = facade_layout()
            stack.enter_context(patch.object(walls, 'charts', lambda: layout))
        stack.enter_context(patch.object(module, 'ThreadPoolExecutor', pool))
        stack.enter_context(patch.object(module, 'EmbreeScene', scenes.__next__))
        stack.enter_context(patch.object(bounce if module in (seats, detail) else module, 'mesh', lookup))
        yield
        if next(scenes, None) is not None:
            raise ValueError('Missing scene lookup in '+module.__name__)


def pack_field(packer):
    for relative in ('package.json', 'src/field-pages.js', 'src/tile-codec.js', 'tools/pack-field.mjs'):
        target = WORK / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(packer if relative.startswith('tools/') else SNAP/relative, target)
    subprocess.run(['node', str(WORK/'tools/pack-field.mjs'), str(RAW), str(OUT/'field')],
                   cwd=SNAP, check=True)
    for _, name, _ in bake_light.STAGES.values():
        shutil.copyfile(RAW/(name+'.json'), OUT/(name+'.json'))


def complete_band(row):
    for key in bounce.LIGHTS:
        for col in range(detail.COLS):
            path = HIGH/key/f'{col}-{row}.rgba'
            if not path.is_file() or path.stat().st_size != webp.W*webp.H*4:
                return False
    return True


def pack_ground(workers):
    dest = OUT/'ground-detail'
    dest.mkdir(exist_ok=True)
    names = [f'{col}-{row}' for row in range(detail.BANDS) for col in range(detail.COLS)]
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda name: webp.encode(HIGH, dest, name, 84), names))
    bounce.log('WebP packets', len(results)*4, 'RMS', np.sqrt(np.mean([r[1] for r in results], axis=0)))


def inventory():
    files = {}
    for group in ('field', 'ground-detail', 'receivers'):
        old = {p.name for p in (SNAP/'public/finishes'/group).iterdir() if p.is_file()}
        current = {p.name for p in (OUT/group).iterdir() if p.is_file()}
        if group == 'receivers':
            current.discard('index.json')  # audit-only copy of src/receivers.json
        if old != current:
            raise ValueError(f'Unexpected file set in {group}: {old ^ current}')
        for name in sorted(current):
            files[group+'/'+name] = hashlib.sha256((OUT/group/name).read_bytes()).hexdigest()
    for name in ('gi.json', 'surface.json', 'walls.json'):
        if (OUT/name).read_bytes() != (RAW/name).read_bytes():
            raise ValueError(f'Wrong field metadata: {name}')
        files[name] = hashlib.sha256((OUT/name).read_bytes()).hexdigest()
    return files


def run(args):
    limit_threads(args.workers)
    job, packer, meta, positions = inputs()
    if args.check_only:
        facade_layout()
        bounce.log('Checked inputs', packer)
        return
    manifest = WORK/'verified.json'
    receiver_out = OUT/'receivers'
    bands = range(detail.BANDS)
    if args.verify_only or manifest.exists():
        report = json.loads(manifest.read_bytes())
        if job != report['job'] or inventory() != report['files']:
            raise ValueError('Job or output changed after verification')
        seats.verify(receiver_out, meta)
        for stage in bake_light.STAGES:
            bake_light.verify(stage, RAW)
        detail.verify(HIGH, bands)
        bounce.log('Verified all', len(report['files']), 'files')
        return

    RAW.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    config = WORK/'job.json'
    if config.exists() and json.loads(config.read_bytes()) != job:
        raise ValueError('Output belongs to a different snapshot')
    config.write_bytes((SNAP/'job.json').read_bytes())
    (WORK/'bake.pid').write_text(str(os.getpid()))
    bounce.log('PID', os.getpid(), 'workers', args.workers)
    stages = {'receivers': seats, **{k: row[0] for k, row in bake_light.STAGES.items()}}
    pending = [i for i in bands if not complete_band(i)]
    if pending or any(not (WORK/(name+'.done')).exists() for name in stages):
        world = build(atlas_trace._world())
        terrain = build(atlas_trace._surveyed('ground'))
    for name, module in stages.items():
        done = WORK/(name+'.done')
        if not done.exists():
            bounce.log('Tracing', name)
            with shared(module, terrain, world, args.workers):
                if module is seats:
                    seats.save(receiver_out, meta, seats.bake(positions))
                else:
                    module.bake(dest=RAW)
        if module is seats:
            seats.verify(receiver_out, meta)
        else:
            bake_light.verify(name, RAW)
        done.touch()
    pack_field(packer)
    if pending:
        bounce.log('Pending 5 cm bands', pending)
        with shared(detail, terrain, world, args.workers):
            detail.bake(HIGH, pending, args.workers)
    detail.verify(HIGH, bands)
    pack_ground(args.workers)
    files = inventory()
    temp = manifest.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(job=job, files=files), indent=2), encoding='utf-8')
    temp.replace(manifest)
    bounce.log('Verified all', len(files), 'files in', OUT)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=4)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check-only', action='store_true')
    mode.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    with bake_campus.exclusive(WORK/'worker.lock'):
        run(args)
