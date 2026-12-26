"""The parts of area.sh between the programs that build.

    python steps/area.py begin <A..H> <OUT>    OUT/site = the files of the area, live or from the run, and all lists (hard links)
    python steps/area.py next <OUT>            what flights.py wrote becomes the ground and the objects walls.py finds
    python steps/area.py join <OUT>            both results as one, for world.mjs in
    python steps/area.py finish <A..H> <OUT>   sizes in the lists of files, OUT/public and OUT/src, jobs for walk.mjs
    python steps/area.py report <A..H> <OUT>   OUT/report.json, one row for every thing of the measured list

Folders in OUT: run (run.py), site, steps (ground and logs), built (files of flights and walls), public and src (the
result, to be laid over the site). Files in site and public are hard links: never write into them."""
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from lib import *
sys.path.insert(1, str(HERE.parent))

# lists of files that the builders read beside the files of the area itself
INDEX = ('places.json', 'ground/cells/index.json', 'props/index.json', 'props/cells/index.json', 'props/cells/heights.json', 'buildings/index.json',
         'buildings/horizon/index.json', 'trees/cells/index.json', 'beds/index.json')
PARTS = int(os.environ.get('JOBS', 4))                           # programs that walk at a time


def link(a, b):
    """b becomes the same file as a"""
    b.unlink(missing_ok=True)
    os.link(a, b)


def links(L):
    """many at a time: the file system answers slowly, but it answers several at once"""
    for d in {b.parent for _, b in L}:
        d.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda q: link(*q), L))
    return len(L)


def over(top, to):
    """the files of a folder laid over another"""
    return links([(f, to/f.relative_to(top)) for f in top.rglob('*') if f.is_file()] if top.is_dir() else [])


def clear(*folders):
    for f in folders:
        shutil.rmtree(f, ignore_errors=True)
        if f.exists():
            shutil.rmtree(f)


def needed(area):
    """the ground that is read, and the files of the site there with all lists"""
    from common import lists
    b = next(q['box'] for q in json.loads((DATA/'blocks.json').read_text(encoding='utf8')) if q['name'] == area)
    F = [q for q in measured() if q['area'] == area]
    p = np.array([c[:2] for q in F for k in ('foot', 'top', 'line') for c in q.get(k) or ()], 'f8')
    # the ground is needed only as far as there is something to build
    box = [max(b[0]-30, p[:, 0].min()-40), max(b[1]-30, p[:, 1].min()-40), min(b[2]+30, p[:, 0].max()+40), min(b[3]+30, p[:, 1].max()+40)]
    return box, {f['path'] for k in lists((box[0]-70, box[1]-70, box[2]+70, box[3]+70)).values() for f in k} | set(INDEX)


def begin(area, out):
    clear(out/'site', out/'steps', out/'built', out/'public', out/'src')
    (out/'built').mkdir()
    (out/'steps').mkdir()
    (out/'steps'/'begin').write_text(str(time.time()))
    box, names = needed(area)
    (out/'steps'/'box').write_text(','.join(str(round(v)) for v in box))
    live, new, site = Path(LOCAL['present']), out/'run'/'public', out/'site'
    own = {f.relative_to(new).as_posix() for f in new.rglob('*') if f.is_file()}
    names |= {f for f in ('ground/cells/laid.bin',) if (live/f).exists()}     # the finished site has it already
    names |= {f for f in own if not (live/f).exists()}          # new files of the areas built before (whole.sh)
    links([(new/f if f in own else live/f, site/f) for f in sorted(names)])
    print(f'{len(names)} files, {len(names & own)} of them from the run')


def keep(work, name):
    """the results of one program go aside, so that the next one may write the same names"""
    (work/name).mkdir(exist_ok=True)
    for f in ('y.f32', 'ns.i8', 'flat.u8', 'new.json', 'walk.json', 'log.json', 'laid.u32', 'laid.f32'):
        if (work/f).exists():
            os.replace(work/f, work/name/f)


def next_(out):
    work = out/'steps'
    keep(work, 'flights')
    over(out/'built', out/'site')
    x = np.fromfile(work/'xyz.f32', '<f4').reshape(-1, 3)
    if not (work/'xyz0.f32').exists():
        os.replace(work/'xyz.f32', work/'xyz0.f32')
    f = work/'flights'/'y.f32'
    if f.exists():
        x[:, 1] = np.fromfile(f, '<f4')
    x.tofile(work/'xyz.f32')


def join(out):
    work = out/'steps'
    keep(work, 'walls')
    os.replace(work/'xyz0.f32', work/'xyz.f32')
    P = [work/n for n in ('flights', 'walls') if (work/n/'y.f32').exists()]
    if not P:
        raise SystemExit('neither flights nor walls were made')
    shutil.copy(P[-1]/'y.f32', work/'y.f32')
    flat, ns = None, None
    for p in P:
        a, b = np.fromfile(p/'flat.u8', 'u1'), np.fromfile(p/'ns.i8', 'i1').reshape(-1, 3)
        if flat is None:
            flat, ns = a, b
        else:
            ns[a > 0] = b[a > 0]
            flat |= a
    flat.tofile(work/'flat.u8'), ns.tofile(work/'ns.i8')
    for n in ('laid.u32', 'laid.f32'):                 # lawn and earth that both laid into the ground
        (work/n).write_bytes(b''.join((p/n).read_bytes() for p in P if (p/n).exists()))
    read = lambda n: [json.loads((p/n).read_text(encoding='utf8')) for p in P]
    new = read('new.json')
    (work/'new.json').write_text(json.dumps(dict(tiles=[t for q in new for t in q['tiles']], plants=[t for q in new for t in q['plants']])))
    walk = read('walk.json')
    (work/'walk.json').write_text(json.dumps({k: [t for q in walk for t in q.get(k) or []] for k in ('lines', 'walls')}))
    over(out/'built', out/'site')


def finish(area, out):
    from common import lists
    import landing
    import roots
    work, built, site = out/'steps', out/'built', out/'site'
    roots.follow(out)
    # The lists of files name the size of every file: those of old objects and ground that changed are written anew
    every, T = lists(), {}
    for f in every['ground']+every['props']:
        p = built/f['path']
        if p.exists():
            q = f['index']
            if q not in T:
                T[q] = json.loads((built/q if (built/q).exists() else site/q).read_text())
            t = T[q]
            for k in f['at'][:-1]:
                t = t[k]
            t[f['at'][-1]] = p.stat().st_size
    for q, t in T.items():
        (built/q).parent.mkdir(parents=True, exist_ok=True)
        (built/q).unlink(missing_ok=True)
        (built/q).write_text(json.dumps(t, separators=(',', ':')))
    over(out/'run'/'public', out/'public'), over(built, out/'public')
    if (out/'run'/'src').is_dir():
        shutil.copytree(out/'run'/'src', out/'src')
    landing.follow(out)
    # Nobody may have written into the live site through the links
    t = float((work/'begin').read_text())
    bad = [str(f) for f in site.rglob('*') if f.is_file() and not (built/f.relative_to(site)).exists() and f.stat().st_mtime > t]
    if bad:
        raise SystemExit(f'SOMEBODY WROTE INTO THE FILES OF THE SITE: {bad[:5]}')
    clear(site)
    jobs = json.loads((work/'walk.json').read_text())
    key = lambda q: tuple(int(v//64) for v in (q['pts'][0] if 'pts' in q else q['from']))
    parts = [dict(lines=[], walls=[]) for _ in range(PARTS)]
    load = [0]*PARTS
    # neighbours stay in one program, because the ground around a walk is read once
    groups = {}
    for kind in ('lines', 'walls'):
        for q in jobs[kind]:
            groups.setdefault(key(q), []).append((kind, q))
    for g in sorted(groups.values(), key=lambda g: -sum(2 if k == 'lines' else 1 for k, _ in g)):
        i = load.index(min(load))
        for kind, q in g:
            parts[i][kind].append(q)
            load[i] += 2 if kind == 'lines' else 1
        load[i] += 1
    for i, p in enumerate(parts):
        (work/f'walk{i}').mkdir(exist_ok=True)
        (work/f'walk{i}'/'walk.json').write_text(json.dumps(p))


def report(area, out):
    work = out/'steps'
    walked = [r for i in range(PARTS) if (f := work/f'walk{i}'/'walked.json').exists() for r in json.loads(f.read_text())]
    by, log = {}, {}
    for r in walked:
        by.setdefault(r['name'].split(' ')[0], []).append(r)
    for n in ('flights', 'walls'):
        f = work/n/'log.json'
        for r in json.loads(f.read_text(encoding='utf8')) if f.exists() else []:
            log.setdefault(r['id'], []).append(dict(r, by=n))
    want = measured()
    use = {q['id'] for q in want if q['use'].startswith('build')}
    one = {}                             # ids that are one object: what was found out about one counts for all
    for q in want:
        one.setdefault(q.get('build_once') or q['id'], []).append(q['id'])
    import shapely as sh
    H, codes = footprints()
    walls = [(q['id'], sh.LineString([c[:2] for c in q['line']])) for q in want if q['area'] == area and q['id'] in use and q.get('line')]

    def by_what(x, z):
        """what stands where a walk ends"""
        P = sh.Point(x, z)
        near = [f'wall {i}' for i, g in walls if g.distance(P) < .9]
        return near+[f'building {c}' for h, c in zip(H, codes) if h.distance(P) < .45] or ['?']
    rows_ = []
    for q in want:
        if q['area'] != area:
            continue
        L, W = ([r for i in one[q.get('build_once') or q['id']] for r in d.get(i, [])] for d in (log, by))
        r = dict(id=q['id'], place=q['place'], near=q.get('near'), kind=q['kind'], built=any(e.get('built') for e in L))
        if not q['use'].startswith('build'):
            r['why'] = 'hold: '+q['why']
        elif not L:
            r['why'] = 'no row in the logs'
        elif not r['built']:
            r['why'] = '; '.join(str(e.get('why') or e.get('left_out') or '?') for e in L)
        notes = [str(n) for e in L for n in ([e['notes']] if isinstance(e.get('notes'), str) else e.get('notes') or [])]
        if notes:
            r['notes'] = notes
        if r['built'] and q['kind'] == 'steps':
            up = [w for w in W if w['name'].endswith(' up')]
            for k in ('foot', 'top'):
                # The builder's own measure, by rays along the whole edge. The walk counts a low first step as ground, so it only fills in.
                m = [e['meets'][k][0] for e in L if (e.get('meets') or {}).get(k)]
                v = [w[k] for w in up if w.get(k) is not None]
                r[k+'_cm'] = round(100*(m[0 if k == 'foot' else -1] if m else float(np.median(v))), 1) if v or m else None
            r['highest_cm'] = round(100*max((w.get('highest', 0) for w in W), default=0))
            r['walkable'] = bool(W) and all(w['ok'] for w in W)
            r['walks'] = f"{sum(w['ok'] for w in W)} of {len(W)}"
            if not r['walkable']:
                r['stops'] = [dict({k: w[k] for k in ('name', 'why', 'x', 'z', 'by') if k in w}, **({'at': by_what(w['x'], w['z'])} if 'x' in w else {})) for w in W if not w['ok']]
        elif r['built']:
            r['through'] = [w['name'] for w in W if not w['ok'] and w.get('why') != 'cannot stand']
            r['pushed'] = sum(w.get('why') != 'cannot stand' for w in W)
            r['walkable'] = bool(r['through'])
        rows_.append(r)
    S = [r for r in rows_ if r['kind'] == 'steps' and r['id'] in use]
    W = [r for r in rows_ if r['kind'] == 'wall' and r['id'] in use]
    ok = lambda r: r['built'] and r['walkable'] and all(r[k] is not None and abs(r[k]) <= 2 for k in ('foot_cm', 'top_cm'))
    total = dict(area=area, flights=len(S), flights_built=sum(r['built'] for r in S), flights_walkable=sum(r['built'] and r['walkable'] for r in S), flights_within_2cm=sum(ok(r) for r in S),
                 walls=len(W), walls_built=sum(r['built'] for r in W), walls_tight=sum(r['built'] and not r['walkable'] for r in W), hold=len(rows_)-len(S)-len(W),
                 seconds=round(time.time()-float((work/'begin').read_text())))
    (out/'report.json').write_text(json.dumps(dict(total=total, rows=rows_), indent=1, ensure_ascii=False), encoding='utf8')
    print(json.dumps(total))
    for r in S:
        if not ok(r):
            print(' ', r['id'], r['place'], r.get('why') or f"foot {r['foot_cm']} top {r['top_cm']} cm, walks {r['walks']}", *[f"{s['name']}: {s['why']} {s.get('x', '')} {s.get('z', '')} {' '.join(s.get('by', []))} {' '.join(s.get('at', []))}" for s in r.get('stops', [])[:2]], sep=' | ')
    for r in W:
        if not r['built'] or r['walkable']:
            print(' ', r['id'], r['place'], r.get('why') or 'one can walk through: '+', '.join(r['through'][:3]), sep=' | ')


if __name__ == '__main__':
    what, *a = sys.argv[1:]
    dict(begin=begin, next=next_, join=join, finish=finish, report=report)[what](*[Path(v) if len(v) > 1 else v for v in a])
