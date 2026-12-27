# Engineering student centre: the vents under its windows are dark with light slats
# again, the round notices on the doors whole, and the stairs have all their bars.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

note = 'plaster aca697'


def work(far, near):
    out = [f for f in far if not (f.look == note and f.area < .2)]
    for p in pieces([f for f in near if f.look == note]):
        lo, hi = span(p, Vector((0, 1, 0)))
        if hi-lo > .12:
            n = max(p, key=lambda f: f.area).flat
            out += [plate(p, n), plate(p, -n)]
    out = louvres(out, near, 'plaster 242524', 'metal 9ca0a2')
    out = louvres(out, near, 'plaster 242524', 'metal 9ca09f')
    out = louvres(out, near, 'plaster 181b1f', 'metal 636a6d')
    return out+tubes(far, near, (10.5, 0, 10, 17.6, 5.1, 15), 'metal 9ca0a2')+tubes(far, near, (16.9, 3.5, 7.9, 18.9, 5.1, 11.9), 'metal 9ca0a2')


run('ESC', work)
