"""Everything of the change map in its order:  python tools/ground25/map/all.py [first step]
The page must be in its present state (public/ as in the commit the tool starts from) for the first two steps."""
from base import *
import subprocess
import time

node = lambda *a: ['node', *map(str, a)]
STEPS = [('dump', node(HERE/'dump.mjs', W/'live', X0-8, Z0-8, X1+8, Z1+8)), ('outer', node(HERE/'outer.mjs', W/'outer.u8', X0, Z0, X1, Z1, 1)),
         ('grids', None), ('stand', None), ('level', None), ('newer', None), ('build', None), ('hold', None), ('report', None), ('check', None), ('doorlevel', None), ('walls', None), ('verify', None)]


def main():
    names = [n for n, _ in STEPS]
    first = names.index(sys.argv[1]) if len(sys.argv) > 1 else 0
    for name, c in STEPS[first:]:
        t = time.time()
        with open(W/(name+'.log'), 'w') as f:
            r = subprocess.run(c or [sys.executable, str(HERE/(name+'.py'))], stdout=f, stderr=subprocess.STDOUT)
        print(f'{name:7s} {time.time()-t:5.0f} s', 'failed, see '+name+'.log' if r.returncode else '', flush=True)
        if r.returncode:
            sys.exit(1)
        if name == 'grids':
            for e in ('.f32', '.k', '.c'):
                (W/('live'+e)).unlink()


if __name__ == '__main__':
    main()
