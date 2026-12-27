import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from kit1 import Building

b = Building('PARR', sys.argv[sys.argv.index('--')+1])
b.lamps('plaster aca697')
# The yellow rails, their posts and the barriers.
b.twigs(chosen=[i for i in np.flatnonzero(np.isin(b.look, b.looks('ab862f', 'a72229'))) if len(b.of[i]) == 44], wide=1.2)
# The darker stones of the bent wall; the light ones are the wall itself.
b.blocks(b.pick('granite 757470', (.3, .2, 0), (1.3, .4, .5))+b.pick('plaster 74726f', (.3, .2, 0), (1.3, .4, .5)), note='stones')
# The round bus sign on its blue post: the T, its blue field and the ring as faces of eight corners.
b.letters(b.pick('plaster acaaa3', (.3, .5, 0), (.5, .7, .05)), 'T', .12)
n = None
for look, both in ('plaster 2e5d7c', False), ('metal 9ca0a2', True):
    for i in b.pick(look, (.9, .9, 0), (1.1, 1.1, .3)):
        t = b.of[i]
        if n is None:
            v = b.flat[t][np.argsort(-b.area[t])[:20]]
            m = (b.lo[i]+b.hi[i])/2
            n = next(k for k in v if b.free(m+k*.1, k, 30) and abs(k[1]) < .1)
        p = b.P[t].reshape(-1, 3)
        m, r = (b.lo[i]+b.hi[i])/2, np.cross([0, 1, 0], n)
        h = np.ptp(p@r)/2*1.03
        for k in (n, -n) if both else (n,):
            q = m+k*((p-m)@k).max()
            b.face([q+(r*np.cos(a)+np.array([0, 1, 0])*np.sin(a))*h for a in np.pi/4*(np.arange(8)+.5)], b.names[b.look[i]], k)
        b.used[i] = True
        b.out[t] = True
b.done()
