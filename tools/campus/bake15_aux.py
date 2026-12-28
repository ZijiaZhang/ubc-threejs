"""The light the page uses without the atlas, on the same scene and card as bake15_bake.py.

    <python with warp> -B -u bake15_aux.py --site .. --work <job>/aux --scene .. --scratch <2.2 GB> [--stage name ...]

Stages, each done once (<work>/<stage>.done): receivers (seats and steps of the library garden),
gi (probes, 1.7 x 1.9 m, whole campus), ground (16 cm, Main Mall), wall (its facades), field
(packs these three), detail (5 cm, Main Mall) and pack. The programs are those of the site
(bounce, surface_light, facade_light, bake_receivers, ground_detail), only the rays run on the card.
The result in <work>/finishes takes the place of the same names in public/finishes.

Ground light is stored by place, so what counts is the surface one sees there. The samples stand on
top of paving, slabs and steps up to 60 cm thick. Before they lay on the bare terrain, inside the slabs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch

import numpy as np

from bake15_scene import ground as shown_ground, modules

STAGES = 'receivers', 'gi', 'ground', 'wall', 'field', 'detail', 'pack'
CLIMB, DEEP = 8, .6
SAMPLES = 24                    # of a texel of 5 cm, before 12


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--site', type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--scene', type=Path, required=True)
    p.add_argument('--scratch', type=Path, required=True)
    p.add_argument('--workers', type=int, default=8)
    p.add_argument('--stage', nargs='+', choices=STAGES, default=STAGES)
    a = p.parse_args()
    work, high = a.work.resolve(), a.scratch.resolve()/'ground-5'
    raw, out = work/'raw', work/'finishes'
    for q in (raw, out, high):
        q.mkdir(parents=True, exist_ok=True)
    meshes = modules(a.site)
    site = meshes.ROOT
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    import bake_light
    import bake_receivers as seats
    import bounce
    import facade_light as walls
    import ground_detail as detail
    import pack_ground_detail as webp
    import surface_light as surface
    detail.SAMPLES, detail.STRATA = SAMPLES, np.arange(0, 9*SAMPLES, 9, dtype='f4')
    made = {}

    def tracer():
        if 'tracer' not in made:
            from bake15_trace import GpuTracer
            made['tracer'] = GpuTracer(a.scene.resolve())
        return made['tracer']

    def terrain():
        if 'terrain' not in made:
            xyz, faces, _ = shown_ground(site, a.work.resolve().parent)
            scene = EmbreeScene()
            made['terrain'] = scene, TriangleMesh(scene, np.ascontiguousarray(xyz, 'f4'), faces)
            scene.run(np.float32([[0, 220, 0]]), np.float32([[0, -1, 0]]))
        return made['terrain'][0]

    class World:
        """In place of the Embree scene of the campus: only the tracer looks at it"""
        def run(self, *args, **more):
            return None

    def climbed(points):
        ok = np.flatnonzero(points[:, 1] > -5)
        up, _ = tracer().seat(points[ok], np.tile(np.float32([0, 1, 0]), (len(ok), 1)), .06, DEEP, CLIMB)
        points[ok, 1] += np.where(up > .002, up+.047, 0)
        bounce.log('Samples on top of something', int((up > .002).sum()), 'of', len(ok))
        return points

    def shared(module):
        """Scenes that exist already for programs that would build their own"""
        order = iter([World()] if module in (walls, seats) else [terrain(), World()])
        stack = ExitStack()
        if module is walls:
            def opaque(building):
                row = dict(id='buildings/'+building['uid'], code=building['code'], origin=building['origin'])
                xyz, faces, ink = meshes._vertex_tile(meshes._data(row))
                return xyz, faces[meshes.building_faces(row, xyz, faces, ink, meshes._data(row))], None
            with patch.object(walls, 'RAW', meshes.PUBLIC), patch.object(walls, 'opaque_building', opaque):
                layout = walls.charts()
            old = json.loads((site/'public/finishes/walls.json').read_bytes())
            if set(layout[1]) != set(old['faces']):
                raise ValueError('Other facades than before')
            bounce.log('Facades', len(layout[1]), 'step', layout[2], 'before', old['step'])
            stack.enter_context(patch.object(walls, 'charts', lambda: layout))
        if module is surface:
            place = surface.points
            stack.enter_context(patch.object(surface, 'points', lambda: climbed(place())))
        if module is detail:
            spots = detail.patch_positions
            stack.enter_context(patch.object(detail, 'patch_positions', lambda *q: climbed(spots(*q))))
        stack.enter_context(patch.object(module, 'ThreadPoolExecutor', lambda max_workers: ThreadPoolExecutor(min(a.workers, max_workers))))
        stack.enter_context(patch.object(module, 'EmbreeScene', lambda: next(order)))
        stack.enter_context(patch.object(bounce if module in (seats, detail) else module, 'mesh', lambda *q: (None, np.zeros((1, 7), 'u1'))))
        if module is not bounce:
            stack.enter_context(patch.object(module, 'DiffuseTransport', lambda *q, **k: tracer()))
        else:
            import transport
            stack.enter_context(patch.object(transport, 'DiffuseTransport', lambda *q, **k: tracer()))
        return stack

    def receivers():
        meta = json.loads((site/'src/receivers.json').read_bytes())
        points = []
        for chart in meta['charts']:
            _, _, w, h = chart['rect']
            c = np.float32(chart['corners'])
            y, x = np.indices((h, w), dtype='f4')
            u, v = (x[..., None]+.5)/w, (y[..., None]+.5)/h
            q = (1-v)*((1-u)*c[0]+u*c[1])+v*((1-u)*c[3]+u*c[2])
            q[:, :, 1] += .003
            points.append(q.reshape(-1, 3))
        points = np.vstack(points)
        up, _ = tracer().seat(points, np.tile(np.float32([0, 1, 0]), (len(points), 1)), .03, .1, 3)
        bounce.log('Seats and steps: covered points', int((up > 0).sum()), 'of', len(points))
        points[:, 1] += up
        with shared(seats):
            seats.save(out/'receivers', meta, seats.bake(points))
        seats.verify(out/'receivers', meta)
        (out/'receivers/index.json').unlink()

    def field():
        # Reads buildings/index.json below the working folder, writes only to the last argument
        subprocess.run(['node', str(site/'tools/pack-field.mjs'), str(raw), str(out/'field')], cwd=site, check=True)
        for _, name, _ in bake_light.STAGES.values():
            shutil.copyfile(raw/(name+'.json'), out/(name+'.json'))

    def full(band):
        return all((f := high/key/f'{col}-{band}.rgba').is_file() and f.stat().st_size == webp.W*webp.H*4
                   for key in bounce.LIGHTS for col in range(detail.COLS))

    def close():
        bands = [i for i in range(detail.BANDS) if not full(i)]
        if bands:
            with shared(detail):
                detail.bake(high, bands, a.workers)
        detail.verify(high, range(detail.BANDS))

    def pack():
        (out/'ground-detail').mkdir(exist_ok=True)
        with ThreadPoolExecutor(a.workers) as pool:
            rows = list(pool.map(lambda n: webp.encode(high, out/'ground-detail', n, 84),
                                 [f'{c}-{r}' for r in range(detail.BANDS) for c in range(detail.COLS)]))
        bounce.log('Pictures', 4*len(rows), 'RMS', np.sqrt(np.mean([r[1] for r in rows], axis=0)))
        for group in ('field', 'ground-detail', 'receivers'):
            old, new = ({q.name for q in (f/group).iterdir()} for f in (site/'public/finishes', out))
            if old != new:
                raise ValueError(f'Other files in {group}: {sorted(old ^ new)[:8]}')
        bounce.log('The same file names as on the site')

    def light(stage):
        module = bake_light.STAGES[stage][0]
        with shared(module):
            module.bake(dest=raw)
        bake_light.verify(stage, raw)

    (work/'bake.pid').write_text(str(os.getpid()))
    run = dict(receivers=receivers, field=field, detail=close, pack=pack, **{k: (lambda k=k: light(k)) for k in ('gi', 'ground', 'wall')})
    from bake_campus import exclusive
    with exclusive(work/'worker.lock'):
        for stage in STAGES:
            if stage in a.stage and not (work/(stage+'.done')).exists():
                bounce.log('Stage', stage)
                run[stage]()
                (work/(stage+'.done')).touch()
    bounce.log('Done', *a.stage)


if __name__ == '__main__':
    main()
