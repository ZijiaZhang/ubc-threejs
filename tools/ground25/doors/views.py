"""Targets for tests/aim.mjs, which finds a place to stand in front of each door:
  python views.py <out.json> <door> <door> ..."""
import sys
from base import *

if __name__ == '__main__':
    D = {q['door']: q for q in json.loads((OUT/'doors.json').read_text(encoding='utf8'))}
    V = [dict(id=f"{D[d]['building']}-{d.replace('/', '_')}", name=D[d]['building']+' '+d, x=D[d]['x'], z=D[d]['z'], out=[D[d]['out_x'], D[d]['out_z']], far=[4.5, 6, 3.5, 8, 10]) for d in sys.argv[2:] if d in D or print('no row', d)]
    Path(sys.argv[1]).write_text(json.dumps(V))
    print(len(V), 'targets')
