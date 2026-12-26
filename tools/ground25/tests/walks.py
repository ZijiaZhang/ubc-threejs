"""Mapped ways, straight lines and ways to doors, walked in the present state and
in a run; and the open rooms, in and out of every door, and the start places.
    python walks.py present [A..H]    python walks.py A <run folder>"""
import hashlib
import time

import ways
from lib import *

KEEP = TESTS/'present'


def compute(state, jobs, out):
    run = [subprocess.Popen(['node', str(HERE/'walk.mjs'), str(state), str(jobs), f'{out}.{k}.json', str(k), str(JOBS)], stdin=subprocess.DEVNULL) for k in range(JOBS)]
    if any([r.wait() for r in run]):
        raise RuntimeError('walk.mjs failed')
    R = []
    for k in range(JOBS):
        p = Path(f'{out}.{k}.json')
        R += json.loads(p.read_text())
        p.unlink()
    return {(r['i'], r['way']): r for r in R}


def load(p):
    return {(r['i'], r['way']): r for r in json.loads(gzip.decompress(p.read_bytes()))}


def present(area, what):
    """jobs and the walks of the present state, kept as long as the jobs stay the same"""
    if what == 'doors':
        jobs = KEEP/f'doors.{area}.json'
        text = json.dumps(ways.approaches(area))
        if not jobs.exists() or jobs.read_text() != text:
            jobs.write_text(text)
    else:
        jobs = ways.jobs(area, what)
    tag = hashlib.md5(jobs.read_bytes()).hexdigest()[:8]
    kept = KEEP/f'walk.{area}.{what}.{tag}.gz'
    if not kept.exists():
        for old in KEEP.glob(f'walk.{area}.{what}.*.gz'):
            old.unlink()
        R = compute('before', jobs, KEEP/f'walk.{area}.{what}')
        kept.write_bytes(gzip.compress(json.dumps(list(R.values())).encode(), 6))
    return jobs, load(kept)


def near(p, Q, d, key=lambda p, q: True):
    return any(np.hypot(p['x']-q['x'], p['z']-q['z']) < d and key(p, q) for q in Q)


def gather(rows, d=1.5):
    """One entry for each place, with the number of walks that meet it"""
    out = []
    for r in rows:
        for o in out:
            if np.hypot(o['x']-r['x'], o['z']-r['z']) < d:
                o['walks'] += 1
                break
        else:
            out.append({**r, 'walks': 1})
    return sorted(out, key=lambda r: -r['walks'])


def compare(A, B):
    """Differences only. A stop that moved by less than 0.7 m is the same one; one that moved by up to
    2.5 m on the same walk is listed apart, it is mostly the old obstacle met at another point."""
    if A.keys() != B.keys():
        raise RuntimeError('The two states walked other lines')
    r = dict(walks=len(A), km_before=round(sum(q['metres'] for q in A.values())/1000, 1), km_after=round(sum(q['metres'] for q in B.values())/1000, 1))
    new, moved, gone, same, up, down = [], [], [], 0, [], []
    for k, a in A.items():
        b = B[k]
        tag = dict(line=b['name'], type=b['type'], way=k[1])
        for p in b['stops']:
            if near(p, a['stops'], .7):
                same += 1
            elif near(p, a['stops'], 2.5) and len(b['stops']) <= len(a['stops']):
                moved.append({**p, **tag})
            else:
                new.append({**p, **tag})
        gone += [{**p, **tag} for p in a['stops'] if not near(p, b['stops'], 2.5)]
        alike = lambda p, q: abs(p['d']-q['d']) < .08
        up += [{**p, **tag} for p in b['steps'] if not near(p, a['steps'], .7, alike)]
        down += [{**p, **tag} for p in a['steps'] if not near(p, b['steps'], .7, alike)]
    lev = [(x, y) for k in A for x, y in zip(A[k]['level'], B[k]['level'])]
    both = np.array([q for q in lev if None not in q] or [(0, 0)])
    r.update(stops_same=same, new_stops=gather(new), moved_stops=len(moved), gone_stops=len(gone),
             steps_over_18cm=[sum(len(q['steps']) for q in s.values()) for s in (A, B)], new_steps=gather(up)[:40], new_steps_places=len(gather(up)),
             points_lost=sum(x is not None and y is None for x, y in lev), points_won=sum(x is None and y is not None for x, y in lev),
             level_change_cm=[round(100*float(v), 1) for v in np.percentile(np.abs(both[:, 1]-both[:, 0]), (50, 95, 100))])
    return r


def rooms(area, run):
    """Doors of the open ground floors and the start places: node rooms.mjs prints JSON"""
    p = KEEP/f'rooms.{area}.json'
    get = lambda s: json.loads(subprocess.run(['node', str(HERE/'rooms.mjs'), str(s), json.dumps(AREAS[area])], check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout.splitlines()[-1])
    if not p.exists():
        p.write_text(json.dumps(get('before')))
    a = json.loads(p.read_text())
    if run is None:
        return
    b = get(run)
    good = lambda r: r['inward'] is None and r['outward'] is None
    out = dict(doors=len(a['doors']), pass_before=sum(map(good, a['doors'])), pass_after=sum(map(good, b['doors'])),
               lost=[dict(room=q['room'], door=q['name'], inward=q['inward'], outward=q['outward']) for p, q in zip(a['doors'], b['doors']) if good(p) and not good(q)],
               ground_at_door_cm=[dict(room=q['room'], door=q['name'], before=round(100*p['ground']-100*p['z']), after=round(100*q['ground']-100*q['z'])) for p, q in zip(a['doors'], b['doors']) if None not in (p['ground'], q['ground']) and abs(p['ground']-q['ground']) > .02],
               starts=len(a['starts']), starts_moved=[dict(name=q['name'], before=p['moved'], after=q['moved'], level=[p['level'], q['level']]) for p, q in zip(a['starts'], b['starts']) if q['moved'] is None or q['moved'] > (p['moved'] or 0)+.3])
    return out


def check(area, run, work):
    out = {}
    for what in ('ways', 'lines', 'doors'):
        t = time.time()
        jobs, A = present(area, what)
        out[what] = compare(A, compute(run, jobs, Path(work)/f'walk.{what}')) if A else dict(walks=0, new_stops=[])
        out[what]['seconds'] = round(time.time()-t)
    out['rooms'] = rooms(area, run)
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'present':
        for a in sys.argv[2:] or EIGHT:
            t = time.time()
            for what in ('ways', 'lines', 'doors'):
                present(a, what)
            rooms(a, None)
            print(a, 'present walks', round(time.time()-t), 's', flush=True)
    else:
        (TESTS/'w').mkdir(exist_ok=True)
        print(json.dumps(check(sys.argv[1], sys.argv[2], TESTS/'w'), indent=1))
