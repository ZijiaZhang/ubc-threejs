"""The ground of an area or of the whole campus to the 2025 heights. README.md tells how.

    python tools/ground25/run.py --area E --out DIR      what touches area E, into the overlay DIR
    python tools/ground25/run.py --all                   everything, into public/ and src/
    options: --jobs N; --no-check; --out DIR with --all: into DIR instead of the working copy"""
import argparse
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from common import *
import cache


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--area', choices=list(AREAS))
    a.add_argument('--all', action='store_true')
    a.add_argument('--out')
    a.add_argument('--jobs', type=int)
    a.add_argument('--no-check', action='store_true')
    a = a.parse_args()
    if bool(a.area) == a.all or (a.area and not a.out):
        raise SystemExit(__doc__)
    jobs, begin, times = a.jobs or (3 if a.area else 10), time.time(), {}
    last = begin

    def done(name, text=''):
        nonlocal last
        now = time.time()
        times[name] = round(now-last, 1)
        print(f'== {name}: {times[name]} s  {text}', flush=True)
        last = now

    out = Out(a.out or DATA/'tool'/'all', 1 if a.area else 9)
    out.all = not a.area
    if ROOT in [out.folder.resolve(), *out.folder.resolve().parents] and 'test-results' not in str(out.folder):
        raise SystemExit('--out has to lie outside the repository')
    work = out.folder/'work'
    (work/'field').mkdir(parents=True, exist_ok=True)
    pins = cache.ready(jobs)
    # These read the map and the inventory, in the versions ready() has chosen
    import build
    import decisions
    import field
    import rest
    from things import Things
    D = decisions.read()
    doors = decisions.doors(D)
    (work/'doors.json').write_text(json.dumps(doors))
    done('start')

    wide = SET['around']['full']+SET['around']['fade']
    box = AREAS[a.area] if a.area else None
    region = [box[0]-wide, box[1]-wide, box[2]+wide, box[3]+wide] if box else [-1e5, -1e5, 1e5, 1e5]
    pool_of = lambda first, *args: ProcessPoolExecutor(jobs, initializer=first, initargs=args)
    T = Things()
    pieces, foot, notes = build.split(D, T, pool_of, [region[0]-60, region[1]-60, region[2]+60, region[3]+60] if box else None)
    if box:                                  # feet of the things that reach into the region are enough
        near = (foot['i'] > region[0]*10-50) & (foot['i'] < region[2]*10+50) & (foot['j'] > region[1]*10-50) & (foot['j'] < region[3]*10+50)
        keep = np.zeros(int(foot['g'].max())+1, bool)
        keep[foot['g'][near]] = True
        foot = foot[keep[foot['g']]]
    np.save(work/'foot.npy', foot)
    foot = np.load(work/'foot.npy', mmap_mode='r')
    done('split')

    tiles = [tuple(t) for t in json.loads((cache.GROUND/'tiles.json').read_text())]
    tiles = [t for t in tiles if hits(cache.tile_box(t), [region[0]-5, region[1]-5, region[2]+5, region[3]+5])]
    common, values, noisy, made = field.version(), {}, set(), 0
    with pool_of(field.begin, D, doors, work/'foot.npy', notes, box, [g['follow'] for g in T.groups], work/'field') as pool:
        for t, new, groups, quiet in pool.map(field.make, [(t, common) for t in tiles]):
            values.update(groups)
            made += new
            if not quiet:
                noisy.add(t)
    for f in (work/'field').glob('*.npy'):
        if tuple(map(int, f.stem.split('_'))) not in noisy:
            f.unlink()
    for g, o in D.groups.items():
        if o.get('value', 'ground') != 'ground' and hits(T.groups[g]['box'], region):
            values[g] = o['value']
    build.LOUD = noisy
    done('field', f'{len(tiles)} tiles, {len(noisy)} with a change, {made} worked out now')

    cells = [c for c in json.loads((cache.GROUND/'cells.json').read_text()) if build.loud(c['box'])]
    stays = [g['id'] for g in T.groups if values.get(g['id'], field.own_value(D.groups.get(g['id'], {}), g['follow'])) == 0 and not D.groups.get(g['id'], {}).get('free')]
    corner = build.levels(work, cells, doors, foot, stays)
    # A side of a needle may reach into a cell without a change
    cells = [c for c in json.loads((cache.GROUND/'cells.json').read_text()) if corner[c['c']:c['c']+c['n']].any() or build.loud(c['box'])]
    values, uneven = build.stands(work, foot, T, values)
    done('levels', f'{len(values)} rigid groups move')

    every = lists()
    tier = {f['path']: f for f in every['props']}
    go = [f for f in every['props'] if f['path'] in T.files and build.loud(f['box'])]
    lost = [p for p, f in tier.items() if p not in T.files and build.loud(f['box'])]
    if lost:
        print(f'  {len(lost)} files of props with a change below them are not in the inventory, first {lost[0]}')
    # Neighbours after each other, so that a process keeps the ground below them
    go.sort(key=lambda f: (int((f['box'][0]+f['box'][2])/2//TILE), int((f['box'][1]+f['box'][3])/2//TILE), f['path']))
    size, crc = {}, {}
    wide_tiles = sorted({(i+p, j+q) for i, j in noisy for p in (-1, 0, 1) for q in (-1, 0, 1)})
    apart = [g for g in D.split if any(q.get('part_of') == g for q in T.groups)]
    with pool_of(build.begin, work, out.folder, out.level, pieces, values, noisy, apart, 'first.npy') as pool:
        shutil.rmtree(work/'soft', ignore_errors=True)
        (work/'soft').mkdir()
        list(pool.map(build.soft, wide_tiles, chunksize=4))
        done('soften')
        got = list(pool.map(build.prop, go, chunksize=max(1, min(6, len(go)//jobs//8))))
        done('props', f"{len(got)} files, {sum(q['most'] > 0 for q in got)} changed")
    corner, again = build.fill(work, corner, [q['need'][1] for q in got], go)
    # Only files on ground that moved are laid again
    lay = lambda pool: {q['path']: q for q in pool.map(build.prop, again, chunksize=max(1, min(6, len(again)//jobs//8)))}
    with pool_of(build.begin, work, out.folder, out.level, pieces, values, noisy, apart, 'second.npy') as pool:
        new = lay(pool)
        got = [new.get(q['path'], q) for q in got]
    corner, again = build.dip(work, corner, [q['need'][0] for q in got], go)
    done('fill')
    build.begin(work, out.folder, out.level, pieces, values, noisy, apart)
    with pool_of(build.begin, work, out.folder, out.level, pieces, values, noisy, apart) as pool:
        new = lay(pool)
        got = [new.get(q['path'], q) for q in got]
        print(f'  {len(new)} files laid once more')
        corner = build.sink(work, corner, [q['need'][0] for q in got])
        done('sink')
        for path, n, c in pool.map(build.cell, [(c, corner[c['c']:c['c']+c['n']]) for c in cells]):
            size[path], crc[path.split('/')[-1][:-4]] = n, c
        done('ground', f'{len(cells)} cells')
        rows = [(g['id'], g['trees']) for g in T.groups if g.get('trees')]
        n = sum(pool.map(build.plants, [dict(f, **({'with': rows} if f['name'] == 'trunks' else {})) for f in every['plants'] if f['name'] == 'trunks' or build.loud(f['box'])]))
        m = sum(pool.map(build.beds, [f for f in every['beds'] if build.loud(f['box'])]))
        print(f'  {n} plants, {m} bed plants')
        rest.far_and_walking(out, pool, wide_tiles)
    rest.lamps_and_charts(out, T, values)
    size.update({q['path']: q['size'] for q in got})
    size = {p: n for p, n in size.items() if n}
    grown = {}
    for f in every['ground']+every['props']:
        if f['path'] in size:
            grown.setdefault(f['index'], {})[f['at']] = size[f['path']]
    for path in ('ground/cells/index.json', 'props/index.json', 'props/cells/index.json'):
        rest.write_table(out, path, grown.get(path, {}))
    spans = {q['path']: q['span'] for q in got}
    rest.write_table(out, 'props/cells/heights.json', {(k,): spans[f['path']] for k, f in enumerate(f for f in every['props'] if f['tier'] < 2) if f['path'] in spans})
    print(f'  {rest.shore_list(out, crc)} checksums of ground cells in the list of the beaches')
    record = HERE/'placed.json'             # typed levels that stand in the sources of the working copy now
    rest.typed(out, D, json.loads(record.read_text(encoding='utf8')) if record.exists() else {})
    for n in ('first', 'second'):
        (work/f'{n}.npy').unlink()
    shutil.rmtree(work/'soft', ignore_errors=True)
    done('rest')

    (work/'groups.json').write_text(json.dumps(dict(values={str(k): v for k, v in sorted(values.items())}, uneven=sorted(uneven, key=lambda r: (-max(-r[3], r[4]), r[0])), parts={str(k): v for k, v in notes.items()})))
    (work/'run.json').write_text(json.dumps(dict(area=a.area, box=box, region=region, times=times, tiles=sorted(noisy), props=[f['path'] for f in go], cells=[c['path'] for c in cells], needs=D.needs, waits=[e['polygon'] for e in D.hold if e['area'] == 'far'], pins=pins)))
    if not a.no_check:
        import check
        check.main(out.folder, jobs)
        done('check')
    if a.all and not a.out:
        rest.place(out)
        record.write_text(json.dumps(D.typed, indent=1, ensure_ascii=False)+'\n', encoding='utf8', newline='\n')
        done('place')
    print(f'all {time.time()-begin:.0f} s')


if __name__ == '__main__':
    main()
