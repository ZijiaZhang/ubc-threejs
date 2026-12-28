"""The surface light of the campus at 15 cm, on the graphics card. Resumes where it stopped.

    <python with warp> -B -u bake15_bake.py --site <checkout> --work <job> --scene <scene>
        [--step .15] [--samples 48] [--quality 88 84] [--workers 10] [--only id,id | --near x,z[,r];x,z] [--limit N]

The files in <job>/out and <job>/state are those of atlas_bake.py, stage_atlas.py takes them.
A file <job>/STOP ends it after the running pages. What differs from the 5 cm bake:
- the texel is 15 cm. A chart narrower than two texels (riser, kerb, top of a wall, brick) gets
  finer ones across, down to 5 cm, so that it still has light of its own.
- less blur between texels, because each is three times as wide, and more paths in return.
- a surface just below another one takes the light above it (rugs, sheets, laid lawn). What lies
  inside something takes the light of its neighbours, so no dark seam runs along the edge.
"""
import argparse
import json
import multiprocessing as mp
from multiprocessing import shared_memory
from pathlib import Path
import shutil
import struct
import sys
import time
import traceback
import zlib

import numpy as np

from bake15_scene import modules, standin

SIDE = 642
TEXELS = SIDE*SIDE
FREE = 4_500_000_000            # bytes that must stay free on the disk of the job
FINEST = 3.                     # a narrow chart gets up to this many texels for one


def setup(a):
    meshes = modules(a.site)
    import atlas_bake
    import atlas_raster
    atlas_bake.WORK = atlas_raster._BUILD = a.work
    atlas_bake.OUT = a.work/'out'
    source = atlas_raster._SOURCE
    atlas_raster._SOURCE = source.replace('(2.*1.15*1.15)', '(2.*.55*.55)').replace('(2.*1.75*1.75)', '(2.*.75*.75)')
    if atlas_raster._SOURCE.count('*.55*.55') != 1 or atlas_raster._SOURCE.count('*.75*.75') != 1:
        raise RuntimeError('The filter of atlas_raster.py has changed')

    def webp(pixels, mask, sky):
        from io import BytesIO
        from PIL import Image
        buf, image = BytesIO(), Image.fromarray(pixels)
        image.save(buf, format='WEBP', quality=a.quality[not sky], method=4)
        with Image.open(BytesIO(buf.getvalue())) as src:
            decoded = np.asarray(src.convert(image.mode))
        return buf.getvalue(), round(float(np.mean((decoded[mask].astype('f4')-pixels[mask])**2)**.5), 3)
    atlas_bake.webp = webp
    return meshes, atlas_bake, atlas_raster


def queue(meshes):
    rows = sorted((r for r in meshes.list_meshes() if not standin(r)), key=lambda r: r['id'])
    return [(1+416*i, r) for i, r in enumerate(rows)]


def keep(a, rows, out):
    """After a repair in some places: numbers of the finished bake a.keep stay, new meshes come behind them. What is as it was
    then (site a.was) and not near a.changed is taken over, as links to the same files. Returns the rows with their numbers."""
    import os
    old = {r['id']: b for b, r in json.loads((a.keep/'queue.json').read_bytes())}
    free = 416*(max(old.values())//416+1)+1
    places = [tuple(map(float, q.split(','))) for q in a.changed.split(';')]
    kept, result = 0, []
    from filecmp import cmp
    for base, row in rows:
        if row['id'] not in old:
            result.append((free, row))
            free += 416
            continue
        base, name = old[row['id']], row['id']+'.bin'
        result.append((base, row))
        l, t, r, d = row['box'][:4]
        if any(np.hypot(max(l-x, 0, x-r), max(t-z, 0, z-d)) <= q for x, z, q in places) or not cmp(a.site/'public'/name, a.was/'public'/name, False):
            continue
        for old_, new in ((a.keep/'out'/str(base), out/str(base)), (a.keep/'state'/str(base), a.work/'state'/str(base))):
            if old_.exists() and not new.exists():
                new.mkdir(parents=True)
                for f in old_.iterdir():
                    os.link(f, new/f.name)
        kept += 1
    print('kept', kept, 'to do', len(rows)-kept, 'new', sum(r['id'] not in old for _, r in rows), 'gone', len(set(old)-{r['id'] for _, r in rows}), flush=True)
    return result


def narrow(charts):
    """Finer texels along each side of a chart that is less than two texels long"""
    uv, first = charts.uv, charts.vertex_offsets
    low, high = (f.reduceat(uv, first[:-1], axis=0) for f in (np.minimum, np.maximum))
    gain = np.clip(2/np.maximum(high-low, 1e-6), 1, FINEST)
    return charts._replace(uv=uv*np.repeat(gain, np.diff(first), axis=0))


def laid(meshes):
    """The lawn and earth laid again beside steps, by cell: triangles (n, 3, 3)"""
    raw, out, i = meshes._data(dict(id='ground/cells/laid')), {}, 0
    while i < len(raw):
        x, z, part, rows, n = struct.unpack_from('<BBHII', raw, i)
        out[f'ground/cells/SEC_{x:03}_{z:03}.{part}'] = np.frombuffer(raw, '<f4', 9*n, i+12+20*rows).reshape(-1, 3, 3)
        i += 12+20*rows+36*n
    return out


def relay(tri, points, normals):
    """Receivers of a cell whose ground was lowered go up to what was laid over it"""
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    o = tri.mean((0, 1))
    scene = EmbreeScene()
    TriangleMesh(scene, np.ascontiguousarray(tri-o, 'f4'))
    up = np.flatnonzero(normals[:, 1] > .3)
    if not len(up):
        return 0
    p = np.ascontiguousarray(points[up]-o, 'f4')
    p[:, 1] = tri[:, :, 1].max()-o[1]+1
    hit = scene.run(p, np.tile(np.float32([0, -1, 0]), (len(p), 1)), output=1)
    y = p[:, 1]-hit['tfar']+o[1]
    # A hair of tolerance: the lowered ground is always below
    use = (hit['primID'] >= 0) & (y > points[up, 1]-.02) & (y < points[up, 1]+6)
    n = hit['Ng'][use]
    n = n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    points[up[use], 1], normals[up[use]] = y[use], n*np.where(n[:, 1:2] < 0, -1, 1)
    return int(use.sum())


def heal(light, chart, buried):
    """Texels inside something take the mean of their neighbours in the chart"""
    out, known = light.copy(), (chart > 0) & ~buried
    todo = np.argwhere(buried)
    for _ in range(3):
        if not len(todo):
            break
        total, weight = np.zeros((len(todo), 10), 'f4'), np.zeros(len(todo), 'f4')
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                y, x = todo[:, 0]+dy, todo[:, 1]+dx
                ok = (y >= 0) & (x >= 0) & (y < SIDE) & (x < SIDE)
                y, x = np.where(ok, y, 0), np.where(ok, x, 0)
                ok &= known[y, x] & (chart[y, x] == chart[todo[:, 0], todo[:, 1]])
                total += out[y, x]*ok[:, None]
                weight += ok
        got = weight > 0
        out[todo[got, 0], todo[got, 1]] = total[got]/weight[got, None]
        known[todo[got, 0], todo[got, 1]] = True
        todo = todo[~got]
    return out


def bake(a, row, base, tracer, pool, mods, sods):
    meshes, ab, raster = mods
    from atlas_charts import unwrap_batch
    from atlas_layout import COLUMNS, pages, place, vertex_map
    folder, meta = ab.OUT/str(base), a.work/'state'/str(base)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder/'done.json').exists():
        if json.loads((folder/'done.json').read_bytes())[0] != row['id']:
            raise ValueError('Another mesh has this number')
        return 'done'
    meta.mkdir(parents=True, exist_ok=True)
    if (meta/'empty').exists():
        return 'empty'
    xyz, faces, mask = meshes.read_mesh(row)
    charts = unwrap_batch(xyz, faces, mask, a.step)
    if not len(charts.faces):
        ab.atomic(meta/'empty', row['id'].encode())
        return 'empty'
    charts = narrow(charts)
    uv = place(charts)
    mapping = vertex_map(len(xyz), charts, uv)
    parts, check = ab.parts(folder, 'uv', mapping), zlib.crc32(mapping)
    index, total, count, moved, inside, borders = [], len(mapping), 0, 0, 0, {}
    for page, ids, labels in pages(charts, uv):
        if (a.work/'STOP').exists():
            return 'stop'
        if shutil.disk_usage(a.work).free < FREE:
            raise SystemExit('Low disk space. Check free space before resuming.')
        x, y = page % COLUMNS, page//COLUMNS
        points, normals, chart = raster.rasterize(charts.xyz, uv, ids, labels, x, y)
        live = chart > 0
        if not live.any():
            continue
        p, n = points[live], normals[live]
        box = [round(float(v), 3) for v in np.r_[p.min(axis=0), p.max(axis=0)]]
        if row['id'] in sods:
            moved += relay(sods[row['id']], p, n)
        lift, hidden = tracer.seat(p, n)
        p[:, 1] += lift
        moved += int((lift > 0).sum())
        light = np.zeros((SIDE, SIDE, 10), 'f4')
        light[live] = tracer.sample(p, n, base+page, a.samples)
        buried = np.zeros((SIDE, SIDE), bool)
        buried[live] = hidden
        inside += int(hidden.sum())
        # Neighbouring pages share two lines of texels
        if x and page-1 in borders:
            light[:, :2], buried[:, :2] = borders[page-1][0]
        if page-COLUMNS in borders:
            light[:2], buried[:2] = borders[page-COLUMNS][1]
        borders[page] = (light[:, -2:].copy(), buried[:, -2:].copy()), (light[-2:].copy(), buried[-2:].copy())
        entry, sizes, errors = ab.encode(folder, page, box, heal(light, chart, buried & live), chart, pool)
        ab.save(meta/f'{page}.json', dict(entry=entry, sizes=sizes, rms=errors, samples=len(p), signature=check))
        borders.pop(page-COLUMNS, None)
        index.append(entry)
        count += len(p)
        total += sum(sizes)
    if not index:
        raise ValueError('Mesh generated no atlas pages')
    ab.save(meta/'summary.json', dict(id=row['id'], base=base, triangles=len(charts.faces), charts=len(charts.vertex_offsets)-1,
                                      points=count, bytes=total, pages=len(index), moved=moved, inside=inside))
    ab.save(folder/'done.json', [row['id'], base, parts, index])
    return 'done'


def views(block):
    at = TEXELS*12
    return (np.ndarray((TEXELS, 3), 'f4', block.buf), np.ndarray((TEXELS, 3), 'f4', block.buf, at),
            np.ndarray((TEXELS, 10), 'f4', block.buf, 2*at))


class Remote:
    """The tracer as a worker sees it"""
    def __init__(self, me, block, replies, reply):
        self.me, self.replies, self.reply = me, replies, reply
        self.xyz, self.normals, self.light = views(block)

    def ask(self, what, xyz, normals, seed=0, samples=0):
        n = len(xyz)
        self.xyz[:n], self.normals[:n] = xyz, normals
        self.replies.put((what, self.me, n, int(seed), int(samples)))
        error = self.reply.recv()
        if error:
            raise RuntimeError(error)
        return self.light[:n].copy()

    def sample(self, *args):
        return self.ask('trace', *args)

    def seat(self, xyz, normals):
        q = self.ask('seat', xyz, normals)
        return q[:, 0], q[:, 1] > 0


def worker(me, name, a, tasks, replies, reply):
    from concurrent.futures import ThreadPoolExecutor
    block = shared_memory.SharedMemory(name=name)
    try:
        mods = setup(a)
        sods = laid(mods[0])
        tracer = Remote(me, block, replies, reply)
        with ThreadPoolExecutor(2) as pool:
            while (task := tasks.get()) is not None:
                base, row = task
                try:
                    state, error = bake(a, row, base, tracer, pool, mods, sods), None
                except (Exception, SystemExit) as e:
                    state, error = 'error', (str(e), traceback.format_exc(), isinstance(e, SystemExit))
                replies.put(('done', me, base, row['id'], state, error))
        tracer.xyz = tracer.normals = tracer.light = None
    except BaseException:
        replies.put(('died', me, traceback.format_exc()))
    replies.put(('exit', me))


def run(a):
    from queue import Empty
    meshes, ab, raster = setup(a)
    raster._kernel()
    from bake15_trace import GpuTracer
    log, public = ab.log, meshes.PUBLIC
    rows = queue(meshes)
    if a.keep:
        rows = keep(a, rows, ab.OUT)
    job = dict(step=a.step, samples=a.samples, finest=FINEST, quality=a.quality, meshes=len(rows), site=str(meshes.ROOT))
    kept = a.work/'bake.json'
    if kept.exists() and json.loads(kept.read_bytes()) != json.loads(json.dumps(job)):
        raise RuntimeError('This folder holds a bake with other settings: '+kept.read_text())
    ab.save(kept, job)
    ab.OUT.mkdir(parents=True, exist_ok=True)
    chosen = rows
    if a.only:
        names = a.only.split(',')
        chosen = [q for q in rows if q[1]['id'] in names]
        if len(chosen) != len(names):
            raise ValueError('Unknown mesh')
    elif a.near:
        def close(row):
            l, t, r, d = row['box'][:4]
            for place in a.near.split(';'):
                x, z, *more = map(float, place.split(','))
                if np.hypot(max(l-x, 0, x-r), max(t-z, 0, z-d)) <= (more or [0])[0]:
                    return True
        chosen = [q for q in rows if close(q[1])]
    part = len(chosen) != len(rows) or a.limit
    if not part:
        ab.save(a.work/'queue.json', rows)
    progress, left = dict(total=len(chosen), done=0, empty=0, errors=[]), []
    for base, row in chosen:
        if (ab.OUT/str(base)/'done.json').exists():
            if json.loads((ab.OUT/str(base)/'done.json').read_bytes())[0] != row['id']:
                raise ValueError('Another mesh has this number')
            progress['done'] += 1
        elif (a.work/'state'/str(base)/'empty').exists():
            progress['empty'] += 1
        else:
            left.append((base, row))
    left.sort(key=lambda q: -(public/(q[1]['id']+'.bin')).stat().st_size)
    if a.limit:
        left = left[::max(1, len(left)//a.limit)][:a.limit]
    log('Job', job, 'left', len(left))
    ctx = mp.get_context('spawn')
    tasks, replies = ctx.Queue(), ctx.Queue()
    blocks, pipes, pool = [], [], []
    stop, alive, busy, points, saved = False, a.workers, 0., 0, 0
    tracer = GpuTracer(a.scene)
    log('Tracer ready')
    for i in range(a.workers):
        blocks.append(shared_memory.SharedMemory(create=True, size=TEXELS*64))
        mine, theirs = ctx.Pipe(duplex=False)
        pipes.append(theirs)
        pool.append(ctx.Process(target=worker, args=(i, blocks[i].name, a, tasks, replies, mine), daemon=True))
        pool[-1].start()
    shared = [views(q) for q in blocks]
    for q in left+[None]*a.workers:
        tasks.put(q)
    try:
        while alive:
            try:
                message = replies.get(timeout=30)
            except Empty:
                if any(not p.is_alive() and p.exitcode for p in pool):
                    raise RuntimeError('A worker ended unexpectedly')
                continue
            kind, me = message[:2]
            if kind in ('trace', 'seat'):
                n, seed, samples = message[2:]
                xyz, normals, light = shared[me]
                start = time.perf_counter()
                try:
                    if kind == 'seat':
                        light[:n, 0], light[:n, 1] = tracer.seat(xyz[:n], normals[:n])
                    else:
                        light[:n] = tracer.sample(xyz[:n], normals[:n], seed, samples)
                        points += n
                    pipes[me].send(None)
                except ValueError as e:
                    pipes[me].send(str(e))
                busy += time.perf_counter()-start
            elif kind == 'done':
                base, name, state, error = message[2:]
                if error:
                    print(name, error[1], file=sys.stderr, flush=True)
                    progress['errors'].append([base, name, error[0]])
                elif state != 'stop':
                    progress[state] += 1
                if (a.work/'STOP').exists() or error and (error[2] or len(progress['errors']) >= 20):
                    if not stop:
                        stop = True
                        while True:
                            try:
                                tasks.get_nowait()
                            except Empty:
                                break
                        for _ in pool:
                            tasks.put(None)
                if time.time()-saved > 5:
                    saved = time.time()
                    progress['time'] = int(saved)
                    ab.save(a.work/'progress.json', progress)
                    log(progress['done']+progress['empty'], '/', progress['total'], 'errors', len(progress['errors']), 'points', points, 'GPU', round(busy, 1), 's')
            elif kind == 'died':
                raise RuntimeError(message[2])
            elif kind == 'exit':
                alive -= 1
    finally:
        progress['time'] = int(time.time())
        ab.save(a.work/'progress.json', progress)
        shared = xyz = normals = light = None
        for p in pool:
            p.join(5)
            if p.is_alive():
                p.terminate()
        for q in blocks:
            try:
                q.close()
                q.unlink()
            except BufferError:
                pass
    log('GPU', points, 'points in', round(busy, 1), 's')
    complete = not stop and not progress['errors'] and progress['done']+progress['empty'] == progress['total']
    log('Complete' if complete else 'Not complete', {**progress, 'errors': progress['errors'][:5]})
    return 0 if complete else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--site', type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--scene', type=Path, required=True)
    p.add_argument('--step', type=float, default=.15)
    p.add_argument('--samples', type=int, default=48)
    p.add_argument('--quality', type=int, nargs=2, default=(88, 84), help='WebP of the sky and of the light')
    p.add_argument('--workers', type=int, default=10)
    p.add_argument('--only')
    p.add_argument('--near')
    p.add_argument('--limit', type=int, default=0)
    p.add_argument('--keep', type=Path, help='finished job to go on from, with --was and --changed')
    p.add_argument('--was', type=Path, help='checkout that --keep was made of')
    p.add_argument('--changed', help='x,z,r;.. whose light is made anew')
    a = p.parse_args()
    a.work, a.scene = a.work.resolve(), a.scene.resolve()
    a.work.mkdir(parents=True, exist_ok=True)
    modules(a.site)
    from bake_campus import exclusive
    with exclusive(a.work/'worker.lock'):
        if (a.work/'STOP').exists():
            raise SystemExit('Paused by STOP')
        raise SystemExit(run(a))


if __name__ == '__main__':
    main()
