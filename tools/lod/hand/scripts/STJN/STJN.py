# St John Hospice: the light bars of its windows are strips before the glass again, and
# the boulders before the front wall are whole.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

light = 'plaster 9f9a8f'
stone = ('plaster 5c5d59', 'plaster 545b5e')


def work(far, near):
    whole = (-60, -10, -60, 60, 20, 60)
    glass = [f for f in near if f.kind == 'glass' and abs(f.flat.y) < .2]
    out = []
    for f in tubes(far, near, whole, light, 1, .05, None, 1)+tubes(far, near, whole, 'metal a2a5a7', 1, .05, None, 1.5):
        # Only the side that looks out of the building, as the pane behind it does.
        g = min(glass, key=lambda g: (g.middle-f.middle).length)
        if f.flat.dot(g.flat) > .5:
            out.append(f)
    print(len(out), 'strips')
    boxes = []
    for p in [p for look in stone for p in pieces([f for f in near if f.look == look]) if len(p) >= 20]:
        lo, hi = Vector([min(f.lo[k] for f in p) for k in range(3)]), Vector([max(f.hi[k] for f in p) for k in range(3)])
        if (hi-lo).length > .75 and lo.x > 0 and lo.z > 20:
            print('boulder', [round(x, 1) for x in (*lo, *hi)])
            boxes.append((lo, hi))
            out += thin(p, 20)
    # What the automatic version made of them.
    keep = [f for f in far if not (f.look in stone and any(all(lo[k]-.1 < f.lo[k] and f.hi[k] < hi[k]+.1 for k in range(3)) for lo, hi in boxes))]
    return keep+out


run('STJN', work)
