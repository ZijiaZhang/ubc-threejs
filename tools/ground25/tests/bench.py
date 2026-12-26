"""All checks of one area, present state against a run, with a short report.

    python bench.py A <run folder>                   everything: TESTS/A/report.md, report.json
    python bench.py A <run folder> --only flood,walks   some parts; the others keep their last result
    python bench.py T <run folder> --box=x0,z0,x1,z1 a box of one's own under a new name
    python bench.py summary                          the last results of all areas in one table

Run folder: what run.py --area A --out DIR writes, DIR/public and DIR/src with only
the changed files. Parts: files, heights, flood, walks, pictures. Exit code 1 if a
limit is broken."""
import argparse
import time

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('area')
p.add_argument('run', nargs='?')
p.add_argument('--only')
p.add_argument('--box')
PARTS = ('files', 'heights', 'flood', 'walks', 'pictures')


def limits(r):
    """[(name, broken places, text of each)] of the limits; a part that was not run gives None"""
    H, F, W, I = (r.get(k) for k in ('heights', 'flood', 'walks', 'files'))
    at = lambda q: f"x {q['x']} z {q['z']}"
    pl = lambda n, least, f, *more: None if H is None else [f"x {q[1]:.1f} z {q[2]:.1f}: {f(q)}" for m in (n, *more) for q in H['places'].get(m, []) if q[0] >= least]
    cm = lambda v: f'{100*v:.1f} cm'
    doors = None if H is None else [d for d in H['doors'] if d['sill'] is not None and None not in d['front']]
    off = lambda d, i: abs(d['front'][i]-d['sill'])
    L = [
        ('No newly unreachable patch over 0.2 m2', F and [f"{at(q)}: {q['m2']} m2, {q['cause']}" for q in F['lost']]),
        ('No new stop on mapped ways', W and [f"{at(q)}: {q['line']} ({q['walks']} walks)" for q in W['ways']['new_stops']]),
        ('No new stop on the way to a door', W and [f"{at(q)}: {q['line']}" for q in W['doors']['new_stops']]),
        ('No new door step over 2 cm on doors that are level today', H and [f"{at(d)}: door {d['door']} {d['building']}, ground in front {cm(d['front'][0]-d['sill'])} -> {cm(d['front'][1]-d['sill'])} against the sill" for d in doors if off(d, 0) <= .02 < off(d, 1)]),
        ('No newly buried paving, floor or step over 5 mm', pl('thin paving newly under soil by over 5 mm', .02, lambda q: f'{q[0]:.2f} m2, up to {cm(q[4])}', 'building floor or step newly under soil by over 5 mm')),
        ('No new gap over 1 cm: joints between pieces', pl('joint that opened by over 1 cm', .0, lambda q: f'{q[0]/.0625:.2f} m, up to {cm(q[4])}')),
        ('No new gap over 1 cm: corners of the ground', H and [f"{at(q)}: {q['mm']} mm" for q in H['cracks']['worst'] if q['mm'] > 10]),
        ('No new gap over 1 cm: things against what they stand on (2 cm if set into the soil)', H and [f"{at(q)}: {q['pieces']} pieces, {q['moved_cm'][0]:+} to {q['moved_cm'][1]:+} cm, on {q['on']}" for q in H['feet']]),
        ('No paving newly steeper than the survey by more than 10 points', pl('roads steeper than before and than the survey by 10 points', .25, lambda q: f'{q[0]:.1f} m2, slope {q[3]:.0%}, before {q[5]:.0%}, survey {q[6]:.0%}', 'walks steeper than before and than the survey by 10 points')),
        ('Outer rim of the campus ground stays', H and [f"{at(q)}: {q['cm']} cm" for q in H['rim']['worst']]),
        ('Doors of open rooms can still be walked through', W and [f"{q['room']} {q['door']}: in {q['inward']}, out {q['outward']}" for q in W['rooms']['lost']]),
        ('Start places stay where they are', W and [f"{q['name']}: moved {q['before']} -> {q['after']} m" for q in W['rooms']['starts_moved']]),
        ('Files: only heights and normals differ, lists fit', I and I['bad']),
    ]
    return L


def notices(r):
    H, F, W, P, I = (r.get(k) for k in ('heights', 'flood', 'walks', 'pictures', 'files'))
    at = lambda q: f"x {q['x']} z {q['z']}"
    out = []
    if I and I.get('built'):
        out.append(('New files with objects or beds, in the whole run', [f'{n}: {k} triangles' if k else n for n, k in I['built'].items()]))
    if H:
        out.append(('Objects taken out (sunk by over 3 m)', [f"x {q[1]:.1f} z {q[2]:.1f}: {q[0]:.1f} m2" for q in H['places'].get('object taken out', []) if q[0] >= .1]
                    +[f"{k}: {v['taken_out']}" for k, v in H['rooted'].items() if v.get('taken_out')]))
    if W:
        out.append(('New stops on straight random lines', [f"{at(q)} ({q['walks']} walks)" for q in W['lines']['new_stops']]))
        out.append(('New steps over 18 cm on mapped ways', [f"{at(q)}: {100*q['d']:+.0f} cm, {q['line']}" for q in W['ways']['new_steps']]))
    if F:
        out.append(('Newly unreachable strips of one cell (0.2 m) along kerbs and walls, over 0.2 m2', [f"{at(q)}: {q['m2']} m2" for q in F['lost_strips']]))
        out.append(('New ledges: down 36 to 54 cm, not up again', [f"{at(q)}: {100*q['drop']:.0f} cm, {q['cells']} cells" for q in F['ledges_new'] if q['cells'] >= 3]))
    if H:
        pl = lambda n, least, f: [f"x {q[1]:.1f} z {q[2]:.1f}: {f(q)}" for q in H['places'].get(n, []) if q[0] >= least]
        cm = lambda v: f'{100*v:.1f} cm'
        d = [d for d in H['doors'] if d['sill'] is not None and None not in d['front']]
        out.append(('Paving newly steep (over 20 %, 10 points more than today) where the survey is steep too: steps, a wall or a hold needed, unless there is a real slope', pl('roads newly steep like the survey', .5, lambda q: f'{q[0]:.1f} m2, slope {q[3]:.0%}, before {q[5]:.0%}')+pl('walks newly steep like the survey', .5, lambda q: f'{q[0]:.1f} m2, slope {q[3]:.0%}, before {q[5]:.0%}')))
        out.append(('Doors not level today whose ground gets farther from the sill by over 2 cm', [f"{at(q)}: door {q['door']} {q['building']}, {cm(q['front'][0]-q['sill'])} -> {cm(q['front'][1]-q['sill'])}" for q in d if abs(q['front'][0]-q['sill']) > .02 and abs(q['front'][1]-q['sill']) > abs(q['front'][0]-q['sill'])+.02]))
        out.append(('Beds or lawn newly steeper than the survey by 10 points, over 1 m2', pl('beds steeper than before and than the survey by 10 points', 1, lambda q: f'{q[0]:.0f} m2, slope {q[3]:.0%}, survey {q[6]:.0%}')+pl('green steeper than before and than the survey by 10 points', 1, lambda q: f'{q[0]:.0f} m2, slope {q[3]:.0%}, survey {q[6]:.0%}')))
        out.append(('Farther from the survey than before, over 5 m2', pl('farther from the survey than before', 5, lambda q: f'{q[0]:.0f} m2, now {cm(q[3])} off')))
        out.append(('New bumps in paving over 2.5 cm', pl('new bump in paving', .25, lambda q: f'{q[0]:.1f} m2, {cm(q[4])}')))
        out.append(('Open edge of paving over 1 cm higher above the soil', pl('open edge of paving over 1 cm higher above the soil', .02, lambda q: f'{q[0]/.0625:.1f} m, {cm(q[4])}')))
        out.append(('Lower edge of a wall newly above the soil', pl('wall edge newly above the soil', .1, lambda q: f'{q[0]/.125:.1f} m, {cm(q[4])}')))
        out.append(('Wall that comes out of the soil by over 10 cm', pl('wall newly free of soil by over 10 cm', .5, lambda q: f'{q[0]/.125:.0f} m, up to {cm(q[4])}')))
        out.append(('Something came out of the soil', pl('came out of the soil', .3, lambda q: f'{q[0]:.1f} m2, {cm(q[3])}')))
        out.append(('Plants and lamps off the soil by over 2 cm', [f"{k}: {v['off_over_2cm']} of {v['count']}, worst x {v['worst'][0]['x']} z {v['worst'][0]['z']} {v['worst'][0]['cm']} cm" for k, v in H['rooted'].items() if v['off_over_2cm']]))
    if P:
        out.append(('Controls that look different (over 4 % of the picture)', [f"{v['id']} {at(v)}: {v['differs_pct']} %" for v in P['views'] if '-control' in v['id'] and v['differs_pct'] > 4]))
        out.append(('Views where the visitor stands elsewhere by over 0.3 m', [f"{v['id']} {at(v)}: {v['stood']} m" for v in P['views'] if v['stood'] > .3]))
    return out


def report(area, run, r):
    from lib import AREAS, TESTS
    b, T = AREAS[area], [f'# Area {area}, x {AREAS[area][0]:g} to {AREAS[area][2]:g}, z {AREAS[area][1]:g} to {AREAS[area][3]:g}', '']
    L = limits(r)
    broken = sum(bool(v) for _, v in L)
    T += [f"{('PASS' if all(v is not None for _, v in L) else 'INCOMPLETE, nothing broken so far') if not broken else f'FAIL: {broken} of {len(L)} limits broken'}" + (f", {sum(v is None for _, v in L)} not looked at" if any(v is None for _, v in L) else ''), '', f'Run: {run}', '', '| limit | result | places |', '|---|---|---|']
    T += [f"| {n} | {'not run' if v is None else 'FAIL' if v else 'pass'} | {'' if v is None else len(v)} |" for n, v in L]
    show = 14
    for n, v in L:
        if v:
            T += ['', f'## {n}', '']+['- '+q for q in v[:show]]+([f'- and {len(v)-show} more, see report.json'] if len(v) > show else [])
    N = [(n, v) for n, v in notices(r) if v]
    if N:
        T += ['', '## To look at (no limit)', '']+[f"- {n}: {len(v)}. "+'; '.join(v[:6])+(' ...' if len(v) > 6 else '') for n, v in N]
    H, F, W, I, P = (r.get(k) for k in ('heights', 'flood', 'walks', 'files', 'pictures'))
    if H:
        o = H['offset']
        T += ['', '## Against the raw 2025 survey', '', f"Level offset added to the survey: {o['used']}, {o['added_cm'][0]} to {o['added_cm'][2]} cm in this area, median {o['added_cm'][1]}. Median of present minus raw survey on flat paving here: {o['median_here_cm']} cm ({o['samples']} samples). Buildings and pits or heaps of 2025 left out. Share of ground farther off than 5 / 10 / 25 cm.", '',
              '| ground | m2 | present | new | median present | median new |', '|---|---|---|---|---|---|']
        T += [f"| {k} | {v['m2']} | {' / '.join(map(str, (v[q][0] for q in ('over_5cm', 'over_10cm', 'over_25cm'))))} % | {' / '.join(map(str, (v[q][1] for q in ('over_5cm', 'over_10cm', 'over_25cm'))))} % | {v['median_cm'][0]} cm | {v['median_cm'][1]} cm |" for k, v in H['survey'].items()]
        c = H['counts']
        T += ['', '| paving steeper than | present m2 | new m2 | survey m2 |', '|---|---|---|---|']
        T += [f'| {t} | '+' | '.join(f"{sum(c.get(f'{k} steeper than {t}: {w}, m2', 0) for k in ('roads', 'walks')):.0f}" for w in ('before', 'after', 'survey'))+' |' for t in ('8%', '20%', '30%')]
    T += ['', '## Walked', '']
    if W:
        T += [f"- {n}: {W[k]['walks']} walks, {W[k]['km_after']} km, stops {W[k]['stops_same']} as before, {len(W[k]['new_stops'])} new places, {W[k]['gone_stops']} gone, {W[k]['moved_stops']} moved a little" for k, n in (('ways', 'mapped ways, both ways'), ('lines', 'straight random lines'), ('doors', 'ways to doors')) if W[k]['walks']]
        T += [f"- room doors: {W['rooms']['pass_after']} of {W['rooms']['doors']} pass, {W['rooms']['pass_before']} before; start places {W['rooms']['starts']}"]
    if F:
        T += [f"- flood fill: reachable {F['reachable_before_m2']:.0f} -> {F['reachable_after_m2']:.0f} m2; newly reachable {F['new_m2']:.1f} m2; ledges {F['ledges_before']} -> {F['ledges_after']} cells"]
    if I:
        T += [f"- files: {I['files']} changed, {I['corners']} corners read, {I['moved']} moved, at most {I['most_m']} m; size {I['bytes'][0]} -> {I['bytes'][1]} bytes"]
    if P:
        T += ['', f"Pictures: {len(P['views'])} pairs in {(TESTS/area/'sheets').as_posix()}"]
    T += ['', 'Seconds: '+', '.join(f'{k} {v}' for k, v in r['seconds'].items())]
    (TESTS/area/'report.md').write_text('\n'.join(T)+'\n', encoding='utf8')
    return broken, L


def summary():
    import json
    from lib import TESTS
    R = [json.loads(f.read_text()) for f in sorted(TESTS.glob('*/report.json'))]
    names = [n for n in (R[0]['limits'] if R else ())]
    print('places per limit, - = not run')
    print(' '.join(f"{r['area']:>5}" for r in R))
    for n in names:
        print(' '.join(f"{'-' if r['limits'].get(n) is None else len(r['limits'][n]):>5}" for r in R), '', n)
    for r in R:
        print(f"{r['area']}  {r['run']}")


def main():
    import json
    from pathlib import Path
    a = p.parse_args()
    import lib
    if a.area == 'summary':
        return summary()
    if not a.run:
        raise SystemExit(__doc__)
    if a.box:
        f = lib.TESTS/'areas.json'
        extra = json.loads(f.read_text()) if f.is_file() else {}
        if a.area in lib.EIGHT:
            raise SystemExit('a box of its own needs another name than A to H')
        extra[a.area] = [float(v) for v in a.box.split(',')]
        f.write_text(json.dumps(extra))
        lib.AREAS.update(extra)
    if a.area not in lib.AREAS:
        raise SystemExit(f'no area {a.area}')
    run = Path(a.run).resolve()
    if not (run/'public').is_dir():
        raise SystemExit(f'{run} has no folder public/')
    parts = a.only.split(',') if a.only else PARTS
    if set(parts)-set(PARTS):
        raise SystemExit(f'parts are {", ".join(PARTS)}')
    out = lib.TESTS/a.area
    work = out/'work'
    work.mkdir(parents=True, exist_ok=True)
    r = dict(area=a.area, seconds={})
    for k in PARTS:
        f = out/f'{k}.json'
        if k in parts:
            t = time.time()
            print(f'== {k}', flush=True)
            if k == 'files':
                import files
                import hashlib
                # The same for every area, so a run of the whole campus is read once
                names = sorted((p.relative_to(run).as_posix(), p.stat().st_size, p.stat().st_mtime_ns) for d in ('public', 'src') for p in (run/d).rglob('*') if p.is_file())
                kept = lib.TESTS/'w'/f"files.{hashlib.md5((str(run)+repr(names)).encode()).hexdigest()[:12]}.json"
                if not kept.is_file():
                    kept.parent.mkdir(exist_ok=True)
                    kept.write_text(json.dumps(files.check(run)))
                q = json.loads(kept.read_text())
            elif k == 'heights':
                import heights
                q = heights.check(a.area, run, work)
            elif k == 'flood':
                import flood
                q = flood.check(a.area, run, work)
            elif k == 'walks':
                import walks
                q = walks.check(a.area, run, work)
            else:
                import pictures
                q = pictures.check(a.area, run)
            f.write_text(json.dumps(dict(run=str(run), at=time.strftime('%H:%M'), seconds=round(time.time()-t), result=q)))
            print(f'   {time.time()-t:.0f} s', flush=True)
        if f.is_file():
            q = json.loads(f.read_text())
            if q['run'] == str(run):
                r[k], r['seconds'][k] = q['result'], q['seconds']
    broken, L = report(a.area, run.as_posix(), r)
    (out/'report.json').write_text(json.dumps(dict(area=a.area, run=str(run), broken=broken, limits={n: v for n, v in L}, notices=dict(notices(r)), details={k: r.get(k) for k in PARTS}), indent=1))
    print((out/'report.md').read_text(encoding='utf8'))
    raise SystemExit(1 if broken else 0)


if __name__ == '__main__':
    main()
