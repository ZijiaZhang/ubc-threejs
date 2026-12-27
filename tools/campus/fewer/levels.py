"""How freely the leaves of each model may be cut. Every model begins with the freest level; where its picture changes
by more than the limit it goes to the next stricter one, and so on. Gives levels.json, which work.py reads: the names
of the models at each level. What is in no level has the numbers of plants.json, the strictest.

    python levels.py <public;public ...> <ubc-lightmaps/v2> <work>          (after gather, solids and stand)
    python levels.py ... --keep                 only models that are not in levels.json yet
    python levels.py ... --tighten <look>       after a whole run with compare.py: models whose picture still changes by more
                                                than the limit lose fewer of the leaves that one hardly sees"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
LEVELS = [dict(tilt=9, bend=.4), dict(tilt=.25, bend=.2), dict(tilt=.15, bend=.1)]
LESS = .003, .001                                                           # `hidden`, one after the other
VIEWS = ('1.5 day', '1.5 gold', '5.0 day', '5.0 gold')


def step(name, *args):
    subprocess.run([sys.executable, '-X', 'utf8', str(HERE/f'{name}.py'), *map(str, args)], check=True)


def after(folder):
    """triangles that every model has left"""
    n = {}
    for f in Path(folder).glob('*.npz'):
        r = np.load(f)
        for k, row in zip(r['names'], r['table']):
            n[int(k)] = n.get(int(k), 0)+int(row[1])
    return n


def write(to, levels):
    Path(to).write_text(json.dumps(levels, ensure_ascii=False, indent=1)+'\n', encoding='utf8', newline='\n')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('layers')
    a.add_argument('light')
    a.add_argument('work')
    a.add_argument('--limit', type=float, default=.02, help='share of the picture of a model that may change')
    a.add_argument('--keep', action='store_true')
    a.add_argument('--tighten', metavar='LOOK')
    a.add_argument('--to', default=str(HERE/'levels.json'))
    a = a.parse_args()
    work, tmp = Path(a.work), Path(a.work)/'levels'
    tmp.mkdir(exist_ok=True)
    names = {int(k): v for k, v in json.loads((work/'names.json').read_text(encoding='utf8')).items()}
    known = json.loads(Path(a.to).read_text(encoding='utf8')) if Path(a.to).exists() else []
    if a.tighten:
        L = json.loads((Path(a.tighten)/'look.json').read_text())
        bad = {names[int(k)] for k, v in L.items() if max([v[x][0] for x in VIEWS if x in v] or [0]) > a.limit}
        now = {m: q['hidden'] for q in known if 'hidden' in q for m in q['models']}
        for m in bad:
            now[m] = next((x for x in LESS if x < now.get(m, 1)), LESS[-1])
        known = [q for q in known if 'hidden' not in q]+[dict(hidden=x, models=sorted(m for m in now if now[m] == x)) for x in LESS if x in now.values()]
        write(a.to, known)
        ob, first = np.load(work/'t.npz')['object'], np.load(work/'blocks.npz')['first']
        m = np.add.reduceat(np.isin(ob, [k for k, v in names.items() if v in bad]), first[:-1])
        print(len(bad), 'models; --models', ','.join(str(k) for k, v in names.items() if v in bad), '--squares', ','.join(map(str, np.flatnonzero(m))))
        return
    rules = json.loads((HERE/'plants.json').read_text(encoding='utf8'))
    rules.pop('levels', None)
    first, ob = np.load(work/'blocks.npz')['first'], np.load(work/'t.npz')['object']
    in_ = [set(np.unique(ob[x:y]).tolist()) for x, y in zip(first[:-1], first[1:])]

    def cut(k, change, squares):
        f = tmp/f'rules-{k}.json'
        f.write_text(json.dumps(dict(rules, all=dict(rules['all'], **change))), encoding='utf8')
        shutil.rmtree(tmp/f'squares-{k}', ignore_errors=True)
        (tmp/f'squares-{k}').mkdir()
        step('work', work, a.light, '--rules', f, '--folder', tmp/f'squares-{k}', *(['--squares', ','.join(map(str, squares))] if squares else []))

    done = {m for q in known for m in q['models']} if a.keep else set()
    left = {k for k, v in names.items() if v not in done}
    cut('strict', {}, [i for i, s in enumerate(in_) if s & left])
    least = after(tmp/'squares-strict')
    left, out, log = left & set(least), {}, {}
    for k, change in enumerate(LEVELS):
        squares = [i for i, s in enumerate(in_) if s & left]
        cut(k, change, squares)
        n = after(tmp/f'squares-{k}')
        # where a level saves nothing the strict one stays
        worth = {m for m in left if least[m]-n[m] > max(20, .01*least[m])}
        left = worth
        shutil.rmtree(tmp/'out', ignore_errors=True)
        step('pack', a.layers, a.light, work, tmp/'out', '--folder', tmp/f'squares-{k}')
        shutil.rmtree(tmp/'look', ignore_errors=True)
        step('compare', a.layers, f"{tmp/'out'}/public;{a.layers}", work, tmp/'look', '--models', ','.join(map(str, sorted(left))))
        L = json.loads((tmp/'look/look.json').read_text())
        good = set()
        for m in left:
            v = [L[str(m)][x][0] for x in VIEWS if x in L.get(str(m), {})]
            log.setdefault(names[m], []).append(max(v) if v else None)
            if v and max(v) <= a.limit:
                good.add(m)
        out[k] = sorted(names[m] for m in good)
        left = left-good
        print('level', k, change, 'fits', len(good), 'saves', sum(least[m]-n[m] for m in good), 'left', len(left), flush=True)
        if not left:
            break
    if a.keep:
        for q in known:
            k = {k: v for k, v in q.items() if k != 'models'}
            if k in LEVELS:
                out[LEVELS.index(k)] = sorted(out.get(LEVELS.index(k), [])+q['models'])
    write(a.to, [dict(LEVELS[k], models=out[k]) for k in sorted(out)]+[q for q in known if a.keep and 'hidden' in q])
    for f in [*tmp.glob('squares-*'), tmp/'out']:
        shutil.rmtree(f, ignore_errors=True)
    (tmp/'log.json').write_text(json.dumps(log, ensure_ascii=False), encoding='utf8')


if __name__ == '__main__':
    main()
