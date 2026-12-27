# Central: the shops on the ground floor had lost the light frames of their windows and
# doors. Each long bar is a strip before the glass again, and the names over the shops
# are letters on their dark boards.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

light = 'plaster aca697'


def work(far, near):
    boards = [p for p in pieces([f for f in near if f.look == 'roof 323939' and f.lo.y > 2.5 and f.hi.y < 3.6]) if len(p) == 12]
    out = []
    for f in far:
        if f.ink == '424644' or (f.ink not in ('323939',) and f.lo.y > 2.6 and f.hi.y < 3.55 and f.area < 4 and f.kind in ('plaster', 'roof') and any(
                all(min(g.lo[k] for g in p)-.05 < f.lo[k] and f.hi[k] < max(g.hi[k] for g in p)+.05 for k in range(3)) for p in boards)):
            f.look = 'roof 323939'
        if f.look == light and f.area < .1 and f.lo.y > 2.6 and f.hi.y < 3.5 or f.ink == '9ca0a2' and f.within((-11.2, 3.3, 14.2, -10.2, 4.3, 14.6)) and .3 < f.area < .35:
            continue
        out.append(f)
    south = (.215, 0, .977)
    out += letters(near, (-12.88, 2.9, 6.1, 16.28, 3.37, 13.37), light, south, 6)
    out += letters(near, (-22.7, 2.76, 13.97, -19.46, 3.27, 14.7), light, south, 8)
    out += letters(near, (-19.12, 2.88, -5.7, -14.99, 3.26, -4.79), 'plaster a72a2b', (-.215, 0, -.977), 8)
    out += letters(near, (28.1, 3.2, -12.95, 29.12, 3.49, -11.07), 'roof 323939', (.883, 0, -.469), 4)
    out += letters(near, (-34.15, 5.85, 6.52, -33.38, 6.1, 10), light, (-.976, 0, .216), 6)
    out += letters(near, (34.9, 5.6, -1.4, 35.6, 6.7, 1.4), 'plaster 195eaa', (.976, 0, -.216), 14)
    for look in ('metal a2a6a7', 'metal 9ca0a2'):
        out += tubes([f for f in far if abs(f.flat.y) < .9], near, (-45, -1, -25, 42, 7.6, 24), look, 1, .05, (0, 1, 0), .9)
    return out


run('CNTL', work)
