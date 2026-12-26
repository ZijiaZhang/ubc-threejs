"""What did not come out well is left out: its ground stays as it is on the live site, so that no place gets worse.
    python steps/leave.py <A..H> <OUT> [--see]        after area.sh; --see only prints
Reads OUT/report.json and the logs of flights.py and walls.py and writes left-out.json (id: why). lib.measured() turns
these records into "hold", ground.py then keeps their ground and nobody builds them. Entries stay until somebody takes
them out by hand. A flight is left out when it is not built, meets the ground worse than GAP, can be walked in none of
its lanes up and down, runs through a building, or ends more than HUMP above the held ground behind it; a wall when it
is not built, one gets through, earth covers it, the ground behind stays far below its level, or the model has the same
wall already."""
import collections
import time
from lib import *

GAP = 2.                                    # cm at foot and top
HUMP = .7                                   # m the held ground behind the top of a flight may lie below it
FACES = 45.                                 # m2 of building in the free space of a flight
GROUND = 1.                                 # m the ground behind a wall may miss its level
FREE = {'free', 'seat', 'low', 'tiers', 'stones', 'bed', 'bank'}      # may be climbed


def lanes(r):
    """lanes of a flight that go both ways, and all lanes"""
    by = collections.defaultdict(list)
    for w in r:
        by[w['name'].rsplit(' ', 1)[0]].append(w['ok'])
    return sum(all(v) for v in by.values()), len(by)


def flight(id, L, W, seats):
    """why it cannot stay, or nothing. seats: rows to sit on, higher than a step"""
    if not any(e['built'] for e in L):
        return next((str(e.get('why')) for e in L if e.get('why')), 'not built')
    for e in L:
        if not e['built']:
            return f"part {e.get('part')} not built: {e.get('why')}"
        if e.get('no_ground'):
            return 'no ground at the '+' and the '.join(e['no_ground'])
        for k, name in (('foot', 'foot'), ('top', 'top')):
            m = (e.get('meets') or {}).get(k)
            if m is None:
                return f'nothing meets the {name}'
            if abs(100*m[0]) > GAP:
                return f'gap of {100*m[0]:+.0f} cm at the {name}'
        low = -(e.get('ground_off') or (0, 0))[1]
        if low > HUMP:
            return f'the ground behind the top is held {low:.1f} m below it: the paving would climb to it as a mound'
        much = sum((e.get('in_building') or {}).values())
        if much > FACES:
            return f"runs through a building ({', '.join(e['in_building'])}, {much:.0f} m2 of its faces)"
    if seats:
        return None
    parts = collections.defaultdict(list)
    for w in W:
        parts[w['name'].rsplit(' ', 2)[0]].append(w)
    for p, w in parts.items():
        good, n = lanes(w)
        if not good:
            q = next(v for v in w if not v['ok'])
            return f"cannot be walked in any of {n} lanes ({q['why']}{' at %.1f %.1f' % (q['x'], q['z']) if 'x' in q else ''}{', '+' '.join(q['by']) if q.get('by') else ''})"
    return None if parts else 'no walk was made'


def wall(id, L, W):
    main = [e for e in L if e.get('kind') != 'part']
    if not any(e['built'] for e in L):
        return next((str(e.get('why')) for e in L if e.get('why')), 'not built')
    if not main:
        return None
    long = sum(e['length'] for e in main) or 1.
    share = lambda k: sum((e.get(k) or 0)*e['length'] for e in main)/long
    if share('model_has') > .75:
        return f"the model has a wall in the same line ({share('model_has'):.0%})"
    if any(e['kind'] in FREE for e in main):
        return None
    through = sorted({w['name'].split(' ', 1)[1] for w in W if not w['ok'] and w.get('why') != 'cannot stand'})
    if through:
        return 'one gets through: part '+', '.join(through)
    if share('buried') > .35:
        return f"earth stands before {share('buried'):.0%} of it"
    behind = [n for e in main for n in e.get('notes', []) if n.startswith('ground of the model off')]
    worst = max(behind, key=lambda n: abs(float(n.split()[-2])), default='')
    if worst and abs(float(worst.split()[-2])) > GROUND:
        return worst


def main():
    area, out, see = sys.argv[1], Path(sys.argv[2]), '--see' in sys.argv
    work = out/'steps'
    log, walked = {}, collections.defaultdict(list)
    for n in ('flights', 'walls'):
        for r in json.loads((work/n/'log.json').read_text(encoding='utf8')):
            log.setdefault((n, r['id']), []).append(r)
    for f in sorted(work.glob('walk?/walked.json')):
        for r in json.loads(f.read_text()):
            walked[r['name'].split(' ')[0]].append(r)
    seats = {i for q in json.loads((HERE/'places'/f'{area}.json').read_text(encoding='utf8'))['flights'] if 'seat' in q['look'] for i in q['ids']}
    new = {}
    for (n, id), L in log.items():
        if any(e.get('same_as') for e in L) or all(e.get('kind') in ('bank', 'part') for e in L):
            continue
        why = flight(id, L, walked[id], id in seats) if n == 'flights' else wall(id, L, walked[id])
        if why:
            new[id] = why
    want = {q['id']: q for q in measured()}
    for id, q in want.items():                  # parts of a wall go with it
        of = next((e['notes'][0].split()[-1] for e in log.get(('walls', id), []) if e.get('kind') == 'part' and e.get('notes')), None)
        if of in new:
            new[id] = f'part of {of}'
        elif q['area'] == area and q['use'].startswith('build') and not any((n, id) in log for n in ('flights', 'walls')) and not any((q.get('build_once') or id) == (p.get('build_once') or i) for i, p in want.items() if i != id and any((n, i) in log for n in ('flights', 'walls'))):
            new[id] = 'nobody built it'
    for id, why in new.items():
        print(f'  {id} {want[id]["place"] if id in want else ""} | {why}')
    print(area, len(new), 'left out')
    if see or not new:
        return
    f, lock = HERE/'left-out.json', DATA/'build'/'left-out.lock'
    while True:                                 # another area may be writing
        try:
            lock.mkdir()
            break
        except FileExistsError:
            time.sleep(.5)
    try:
        L = json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
        L.update({k: v for k, v in new.items() if k not in L})
        f.write_text(json.dumps(dict(sorted(L.items())), indent=1, ensure_ascii=False)+'\n', encoding='utf8', newline='\n')
    finally:
        lock.rmdir()


if __name__ == '__main__':
    main()
