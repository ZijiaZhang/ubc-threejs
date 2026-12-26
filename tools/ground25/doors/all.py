"""Every step in order, or only those after a new map:  python all.py [map]"""
import subprocess
import time
from base import *

SHELLS = [['node', str(HERE.parent/'shape.mjs'), str(WORK/'live'), str(PUBLIC), '[-1300,-1100,2100,3400]', '0'],
          ['node', 'rooms.mjs', str(WORK/'rooms.json'), str(WORK/'covered.f32')], 'pieces.py', 'find.py', 'near.py', 'match.py']
AFTER = ['measure.py', 'flood.py', 'rule.py', 'edge.py']

if __name__ == '__main__':
    WORK.mkdir(parents=True, exist_ok=True)
    for s in ([] if 'map' in sys.argv else SHELLS)+AFTER:
        t = time.time()
        subprocess.run([sys.executable, s] if isinstance(s, str) else s, cwd=HERE, check=True)
        print(f'-- {s if isinstance(s, str) else s[1]}: {time.time()-t:.0f} s', flush=True)
