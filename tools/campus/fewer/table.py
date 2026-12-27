"""table.csv: every model with its triangles before and after as they are in the files, the share of leaves never
seen, and how much of its picture changed (compare.py)."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from work import Rules, HERE

VIEWS = ('1.5 day', '1.5 gold', '5.0 day', '5.0 gold')


def rows(work, look):
    work = Path(work)
    names = {int(k): v for k, v in json.loads((work/'names.json').read_text(encoding='utf8')).items()}
    ob = np.load(work/'t.npz')['object']
    k = np.load(work/'packed.npz')
    n = max(names)+1
    before = np.bincount(ob, minlength=n)
    # new triangles know the old one they stand for, in the order of the squares
    row = np.concatenate([np.load(work/'squares'/f'{i}.npz')['row'] for i in range(len(np.load(work/'blocks.npz')['block']))])
    after = before-np.bincount(ob[k['gone']], minlength=n)+np.bincount(ob[row[k['keep']]], minlength=n)
    T = np.zeros((n, 9))
    for f in (work/'squares').glob('*.npz'):
        r = np.load(f)
        T[r['names'].astype(int)] += r['table']
    L = json.loads((Path(look)/'look.json').read_text()) if look else {}
    for i in np.argsort(-before):
        if before[i]:
            v = L.get(str(i), {})
            yield int(i), names[int(i)], int(before[i]), int(after[i]), T[i, 3]/T[i, 2], int(T[i, 5]), int(T[i, 6]), [v.get(x, (None,))[0] for x in VIEWS]


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('work')
    a.add_argument('look')
    a.add_argument('--rules', default=str(HERE/'plants.json'))
    a.add_argument('--to', default=str(HERE/'table.csv'))
    a = a.parse_args()
    rules, total = Rules(a.rules), np.zeros((2, 2), int)
    with open(a.to, 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['model', 'triangles before', 'after', 'after/before', 'never seen %', 'leaves', 'leaves cut anew', *(f'changed at {v.split()[0]} m {dict(day="by day", gold="in the evening")[v.split()[1]]} %' for v in VIEWS), 'own setting'])
        for i, name, b, c, h, n, m, v in rows(a.work, a.look):
            own = rules.of(name)
            own = ' '.join(f'{k}={x}' for k, x in own.items() if k != 'why' and x != rules.all[k])
            w.writerow([name, b, c, round(c/b, 2), round(100*h, 1), n, m, *('' if x is None else round(100*x, 2) for x in v), own])
            total[int(name.startswith('Planters | '))] += b, c
    print('planting %d -> %d, planters %d -> %d' % tuple(total.ravel()))
