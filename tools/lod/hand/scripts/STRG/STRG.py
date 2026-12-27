# Parkade under the offices: behind the rails of its open side one looks into the dark.
# The automatic version made one pale wall of rails and dark. Here it is dark again and
# every rail runs through behind the piers.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

dark, rail = 'plaster 181b1f', 'metal 9ca0a2'
sides = [((.215, 0, .977), (-37.5, .9, 20.8, 5.7, 2.7, 30.6)), ((.469, 0, .883), (5.5, .9, 13.2, 20.5, 2.7, 21.2))]


def work(far, near):
    out = []
    for f in far:
        if f.look in ('plaster 606365', 'plaster 56585a', 'plaster 55585a', 'plaster 4d5052'):
            f.look = dark
        if f.look == rail and any(f.within(b, .1) for _, b in sides):
            continue
        out.append(f)
    for n, b in sides:
        n = Vector(n).normalized()
        some = [f for f in among(near, b, rail) if f.flat.dot(n) > .98]
        for y in sorted({round(sum(span([f], Vector((0, 1, 0))))/2*20) for f in some}):
            row = [f for f in some if round(sum(span([f], Vector((0, 1, 0))))/2*20) == y]
            out.append(plate(row, n, 0, wide=.065))
        print(len(some), 'faces of rails')
    return out


run('STRG', work)
