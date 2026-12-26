"""One area on one page: what is built, what was left out and why, what looks wrong.
    python steps/summary.py <A..H> <OUT> <page.md> [<pictures>]
OUT as area.sh leaves it. <pictures>: folder of tests/pairs.py with places.json (standpoints) and, written by hand after
looking at the sheets, looks.json: {id: [how bad 0 to 3, what looks wrong]}."""
import collections
import time
from lib import *


def middle(q):
    p = np.array([c[:2] for c in q.get('foot') or q.get('line') or next((m['line'] for m in q.get('parts') or []), [[0, 0]])], 'f8')
    return p.mean(0) if q.get('foot') else p[len(p)//2] if len(p) > 2 else p.mean(0)


def main():
    area, out, page = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    pics = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    work, want = out/'steps', {q['id']: q for q in measured() if q['area'] == area}
    rows_ = {r['id']: r for r in json.loads((out/'report.json').read_text(encoding='utf8'))['rows']}
    log = {}
    for n in ('flights', 'walls'):
        for r in json.loads((work/n/'log.json').read_text(encoding='utf8')):
            log.setdefault((n, r['id']), []).append(r)
    read = lambda f: json.loads(f.read_text(encoding='utf8')) if f and f.exists() else {}
    views = {v['id']: v for v in read(pics and pics/'places.json') or []}
    looks = {i: v for i, v in read(pics and pics/'looks.json').items() if i in rows_ and rows_[i].get('built')}      # not those left out since
    at = lambda i: '**x %.0f z %.0f**' % tuple(middle(want[i]))
    name = lambda i: f"{i} ({want[i]['place']}, {want[i].get('near') or '?'})"
    left = [i for i, q in want.items() if q.get('left_out')]
    L = [f'# Area {area}: flights and walls, first result', '', f"State of {time.strftime('%d %B %Y, %H:%M')}, by tools/ground25/area.sh with the entries of steps/left-out.json. Metres, x east, z south.", '']
    S = collections.Counter()
    for i, q in want.items():
        if rows_.get(i, {}).get('built'):
            S[q['kind']] += 1
    all_ = collections.Counter(q['kind'] for i, q in want.items() if q['use'].startswith('build') or q.get('left_out'))
    hold = sum(1 for q in want.values() if not q['use'].startswith('build') and not q.get('left_out'))
    banks = sum(r['built'] for (n, i), e in log.items() for r in e if r.get('kind') == 'bank')
    L += [f"Built: {S['steps']} of {all_['steps']} measured flights and {S['wall']} of {all_['wall']} walls{f', {banks} planted banks' if banks else ''}. Left out: {len(left)}. {hold} records were never to be built (hold)."]
    L += ['', f'## What looks wrong in the pictures ({len(looks)} places looked at)', '']
    for k, (i, (much, text)) in enumerate(sorted(((i, v) for i, v in looks.items() if v[0]), key=lambda e: -e[1][0]), 1):
        v = views[i]
        L.append(f"{k}. {at(i)} {name(i)}, {['', 'small', 'clear', 'bad'][much]}: {text} | view {[round(c, 2) for c in v['view']]}")
    fine = [i for i, v in looks.items() if not v[0]]
    if fine:
        L += ['', 'Right, or nearly so: '+'; '.join(f'{name(i)}{": "+looks[i][1] if looks[i][1] else ""}' for i in fine)+'.']
    L += ['', '## Left out, ground as on the live site', '']
    L += [f"- {at(i)} {name(i)}, {'steps' if want[i]['kind'] == 'steps' else want[i]['is']}: {want[i]['why'].removeprefix('left out: ')}" for i in sorted(left, key=lambda i: want[i]['place'])] or ['nothing']
    L += ['', '## Built, with something to see to', '']
    some = []
    for i, r in rows_.items():
        if not r.get('built'):
            continue
        n = []
        if r['kind'] == 'steps' and r.get('stops'):
            n.append(f"{r['walks']} walks good, stops: "+'; '.join(sorted({f"{s['name'].split(' ', 1)[1] if ' ' in s['name'] else s['name']} at {s.get('x')} {s.get('z')} ({', '.join(s.get('by', []) or [s['why']])})" for s in r['stops']})[:3]))
        for e in log.get(('flights', i), []):
            if e.get('ground_bent') and max(map(abs, e['ground_bent'])) > .3:
                n.append(f"ground bent by {e['ground_bent'][0]:+.2f} m at the foot and {e['ground_bent'][1]:+.2f} m at the top, eased out over {max(e.get('eased_over') or [2.5]):.1f} m")
            much = sum((e.get('in_building') or {}).values())
            if much > 5:
                n.append(f"{much:.0f} m2 of the faces of {', '.join(e['in_building'])} in its space")
        for e in log.get(('walls', i), []):
            n += [t for t in e.get('notes', []) if t.startswith(('ground of the model', 'survey rises', 'wall without opening'))]
            if (e.get('buried') or 0) > .1:
                n.append(f"earth before {e['buried']:.0%} of it")
        n = list(dict.fromkeys(n))
        if n:
            some.append(f'- {at(i)} {name(i)}: '+'; '.join(n))
    L += some or ['nothing']
    L += ['', '## Built', '', ', '.join(f"{i} {want[i]['place']}" for i, r in rows_.items() if r.get('built'))+'.', '']
    page.write_text('\n'.join(L), encoding='utf8', newline='\n')
    print(page, len(left), 'left out,', len(some), 'with notes')


if __name__ == '__main__':
    main()
